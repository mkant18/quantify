// Real local journeys only. Input identities are limited to already-exposed development data.
import { chromium } from '../web/node_modules/@playwright/test/index.mjs'
import { readFile, mkdir, writeFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import { execFileSync } from 'node:child_process'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const args = Object.fromEntries(process.argv.slice(2).reduce((a, x, i, all) => {
  if (i % 2 === 0) { if (!x.startsWith('--') || !all[i + 1]) throw Error('Arguments must be --name value pairs'); a.push([x.slice(2), all[i + 1]]) }
  return a
}, []))
for (const k of ['url', 'backend', 'output', 'mode', 'input', 'commit', 'manifest']) if (!args[k]) throw Error(`Missing --${k}`)
if (!['single', 'contract'].includes(args.mode)) throw Error('mode must be single or contract')
for (const k of ['url', 'backend']) {
  const u = new URL(args[k])
  if (u.protocol !== 'http:' || !['localhost', '127.0.0.1'].includes(u.hostname)) throw Error(`${k} must be loopback HTTP`)
}
const commit = execFileSync('git', ['rev-parse', 'HEAD'], { cwd: root, encoding: 'utf8' }).trim()
if (commit !== args.commit) throw Error('HEAD differs from explicitly supplied source commit')
const manifestBytes = await readFile(path.resolve(args.manifest))
const manifest = JSON.parse(manifestBytes)
if (manifest.candidate?.commit !== commit) throw Error('Manifest candidate commit differs from HEAD')
const output = path.resolve(args.output)
await mkdir(output, { recursive: false }) // exclusive; never overwrite historical evidence
const sha256 = value => createHash('sha256').update(value).digest('hex')
const report = { started_at: new Date().toISOString(), mode: args.mode, input: args.input, frontend: args.url,
  backend: args.backend, source_commit: commit, manifest_sha256: sha256(manifestBytes),
  manifest_path: path.resolve(args.manifest), real_services_only: true, requests: [], assertions: [], screenshots: [] }
let browser, page
const check = (name, passed, details) => { report.assertions.push({ name, passed: Boolean(passed), details }) }
try {
  const devIds = ['ex_101', 'ex_148', 'ex_153', 'ex_113']
  const manifestExamples = JSON.parse(await readFile(path.join(root, 'eval/manifest.json'), 'utf8')).examples
  const dev = Object.fromEntries(manifestExamples.filter(x => x.split === 'dev' && devIds.includes(x.id)).map(x => [x.id, x.input.text]))
  let input
  if (args.mode === 'single' && dev[args.input]) input = dev[args.input]
  else if (args.mode === 'contract') {
    const spec = JSON.parse(await readFile(path.join(root, 'eval/full_contracts.json'), 'utf8'))
    const composition = spec.compositions.find(x => x.id === args.input)
    if (composition && composition.sections.every(x => dev[x.id])) input = composition.sections.map(x => x.heading + dev[x.id]).join(spec.separator)
  }
  if (!input) throw Error('Input is not an allowed existing exposed example or defined contract')
  report.input_sha256 = sha256(input)
  report.manifest_identity = { candidate: manifest.candidate ?? null, policy: manifest.policy ?? null }
  browser = await chromium.launch({ headless: args.visible !== 'true' })
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } })
  page = await context.newPage()
  page.setDefaultTimeout(180000)
  const backend = new URL(args.backend)
  const route = args.mode === 'single' ? '/score' : '/analyze'
  const pendingResponses = []
  page.on('response', response => {
    const u = new URL(response.url())
    if (u.origin !== backend.origin || u.pathname !== route) return
    pendingResponses.push((async () => {
      const request = response.request()
      let metadata = {}
      try { const body = request.postDataJSON(); metadata = { part: body.part ?? null, parts: body.parts ?? null, contract_id: body.contract_id ?? null, text_sha256: sha256(body.text ?? '') } } catch {}
      let body
      try { body = await response.json() } catch { body = { parse_error: true } }
      report.requests.push({ route, status: response.status(), metadata, response: body })
    })())
  })
  await page.goto(args.url, { waitUntil: 'domcontentloaded', timeout: 30000 })
  await page.getByRole('heading', { name: 'Draft Analyzer' }).waitFor()
  await page.getByRole('button', { name: args.mode === 'single' ? 'Single clause' : 'Full contract draft', exact: true }).click()
  await page.locator('textarea#clause').fill(input)
  const button = page.getByRole('button', { name: args.mode === 'single' ? 'Check' : 'Analyze full contract', exact: true })
  const firstResponse = page.waitForResponse(r => new URL(r.url()).origin === backend.origin && new URL(r.url()).pathname === route, { timeout: 180000 })
  const start = performance.now()
  await button.click()
  await firstResponse
  await button.waitFor({ state: 'visible', timeout: 180000 })
  await page.locator('[role="status"][aria-busy="false"]').waitFor({ timeout: 180000 })
  await Promise.all(pendingResponses)
  report.wall_ms = Math.round(performance.now() - start)
  const text = await page.locator('body').innerText()
  report.visible_text = text
  check('real_backend_request_observed', report.requests.length > 0, report.requests.map(x => x.status))
  check('accounting_presentation_visible', /provider cost|cost accounting/i.test(text), null)
  const failed = report.requests.some(x => x.status >= 400)
  check('response_or_error_visible', failed ? await page.getByRole('alert').count() > 0 : await page.locator('article.flag').count() > 0, { failed })
  if (!failed && args.mode === 'contract') check('checked_count_visible', text.includes('Clauses checked for flags'), null)
  for (const summary of await page.locator('details.layer-detail > summary').all()) if (!await summary.evaluate(e => e.parentElement.open)) await summary.click()
  for (const summary of await page.locator('.precedents-block details > summary').all()) if (!await summary.evaluate(e => e.parentElement.open)) await summary.click()
  report.reference_text = await page.locator('.precedents-block').allInnerTexts()
  report.source_links = await page.locator('.precedents-block a[href^="http"]').evaluateAll(a => a.map(x => x.href))
  if (report.source_links.length) {
    const link = page.locator('.precedents-block a[href^="http"]').first()
    const requested = await link.getAttribute('href')
    const navigations = []
    const onResponse = r => { if (r.request().isNavigationRequest()) navigations.push(r) }
    context.on('response', onResponse)
    try {
      const popupPromise = page.waitForEvent('popup', { timeout: 12000 })
      await link.click()
      const popup = await popupPromise
      await popup.waitForLoadState('domcontentloaded', { timeout: 20000 }).catch(() => {})
      const navigation = navigations.filter(r => r.frame().page() === popup).at(-1)
      const finalUrl = popup.url()
      const title = await popup.title().catch(() => '')
      const gated = /just a moment|verify|captcha|access denied|blocked/i.test(title)
      report.source_navigation = { requested, final_url: finalUrl, status: navigation?.status() ?? null, title,
        outcome: gated ? 'gated' : !navigation ? 'no_navigation_response' : navigation.status() >= 400 ? 'http_error' : finalUrl !== requested ? 'redirected' : 'loaded' }
      await popup.close()
    } catch (error) { report.source_navigation = { requested, outcome: 'failed', error: String(error) } }
    finally { context.off('response', onResponse) }
    check('source_navigation_recorded', ['loaded', 'redirected'].includes(report.source_navigation.outcome), report.source_navigation)
  } else report.source_navigation = { outcome: 'no_displayed_source_link' }
  for (const width of [1440, 375]) {
    await page.setViewportSize({ width, height: width === 375 ? 812 : 1000 })
    const fits = await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)
    check(`viewport_${width}_fits`, fits, null)
    const filename = `viewport-${width}.png`
    await page.screenshot({ path: path.join(output, filename), fullPage: true })
    report.screenshots.push(filename)
  }
} catch (error) {
  report.error = { message: String(error?.message ?? error), stack: error?.stack ?? null }
  if (page) await page.screenshot({ path: path.join(output, 'failure.png'), fullPage: true }).catch(() => {})
} finally {
  await browser?.close()
  report.finished_at = new Date().toISOString()
  report.complete = !report.error && report.assertions.every(x => x.passed)
  await writeFile(path.join(output, 'browser.json'), JSON.stringify(report, null, 2) + '\n', { flag: 'wx' })
}
process.stdout.write(JSON.stringify({ output, complete: report.complete, error: report.error?.message ?? null }) + '\n')
if (!report.complete) process.exitCode = 1
