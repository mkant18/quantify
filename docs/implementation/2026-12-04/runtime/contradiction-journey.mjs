// Exposed wd_009 only; the associated runtime-frozen-01 manifest predates this request.
import { readFile, mkdir, writeFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import path from 'node:path'
import { pathToFileURL } from 'node:url'
const root = process.cwd()
const { chromium } = await import(pathToFileURL(path.join(root, 'web/node_modules/@playwright/test/index.mjs')))
const sha = b => createHash('sha256').update(b).digest('hex')
const source = await readFile(path.join(root, 'eval/wording_dev.json'))
const input = JSON.parse(source).queries.find(x => x.id === 'wd_009').text
const manifest = await readFile(path.join(root, 'docs/implementation/2026-12-04/runs/runtime-frozen-01/manifest.json'))
const out = path.join(root, 'docs/implementation/2026-12-04/runtime/browser-contradiction-01')
await mkdir(out)
await writeFile(path.join(out, 'plan.json'), JSON.stringify({ input: 'wd_009', input_sha256: sha(input), source_sha256: sha(source), manifest_sha256: sha(manifest), endpoints: ['/score'], purpose: 'exposed family/reference trust presentation' }, null, 2), { flag: 'wx' })
const report = { real_services_only: true, input: 'wd_009', checks: [] }
const browser = await chromium.launch({ headless: true })
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
  await page.goto('http://127.0.0.1:5176')
  await page.locator('#clause').fill(input)
  const responsePromise = page.waitForResponse(r => new URL(r.url()).origin === 'http://127.0.0.1:8877' && new URL(r.url()).pathname === '/score', { timeout: 180000 })
  const start = performance.now()
  await page.getByRole('button', { name: 'Check', exact: true }).click()
  const response = await responsePromise
  report.status = response.status()
  report.body = await response.json()
  await page.locator('[role="status"][aria-busy="false"]').waitFor({ timeout: 180000 })
  report.wall_ms = Math.round(performance.now() - start)
  report.visible = await page.locator('body').innerText()
  for (const summary of await page.locator('details.layer-detail > summary').all()) await summary.click()
  for (const summary of await page.locator('.precedents-block details > summary').all()) await summary.click()
  report.references = await page.locator('.precedents-block').allInnerTexts()
  const check = (name, value) => report.checks.push({ name, passed: Boolean(value) })
  check('unmatched_family', report.body.matched === false)
  check('reviewed_reference_returned', report.body.precedents?.length > 0)
  check('reference_found_status', report.body.retrieval_status?.result === 'found')
  check('draft_not_reviewed_disclosure', report.references.some(t => t.includes('The submitted draft was not separately reviewed')))
  check('stored_material_differences', report.references.some(t => t.includes('Material differences recorded')))
  check('summary_avoids_no_reference_contradiction', !/no (reviewed )?references? (were )?(found|available)/i.test(report.visible))
  for (const width of [1440,375]) {
    await page.setViewportSize({ width, height: width === 375 ? 812 : 1000 })
    check(`viewport_${width}_fits`, await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1))
    await page.screenshot({ path: path.join(out, `${width}.png`), fullPage: true })
  }
} catch (e) { report.error = String(e) }
finally { await browser.close(); await writeFile(path.join(out, 'report.json'), JSON.stringify(report, null, 2), { flag: 'wx' }) }
console.log(JSON.stringify({ output: out, status: report.status, checks: report.checks, error: report.error }))
if (report.error || report.checks.some(x => !x.passed)) process.exitCode = 1
