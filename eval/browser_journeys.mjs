import { chromium } from '../web/node_modules/@playwright/test/index.mjs'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const FRONTEND = 'http://127.0.0.1:5174'
const BACKEND = 'http://127.0.0.1:8875'
const EVIDENCE = path.join(ROOT, 'docs/evidence/2026-12-04-continuation')
const MODES = new Set(['embedding', 'type_only', 'keyword', 'failure', 'credit_out', 'spend_cap'])
const modeArg = process.argv.indexOf('--mode')
const mode = modeArg >= 0 ? process.argv[modeArg + 1] : null

if (!MODES.has(mode)) throw new Error(`Use --mode ${[...MODES].join('|')}`)

async function inputSpecs() {
  const manifest = JSON.parse(await readFile(path.join(ROOT, 'eval/manifest.json'), 'utf8'))
  const dev = Object.fromEntries(manifest.examples.filter((x) => x.split === 'dev').map((x) => [x.id, x]))
  const full = JSON.parse(await readFile(path.join(ROOT, 'eval/full_contracts.json'), 'utf8'))
  const inputs = Object.fromEntries(['ex_101', 'ex_153', 'ex_148'].map((id) => [id, dev[id].input.text]))
  for (const composition of full.compositions) {
    inputs[composition.id] = composition.sections
      .map((section) => section.heading + dev[section.id].input.text)
      .join(full.separator)
  }
  return { inputs, examples: dev, compositions: full.compositions }
}

function backendResponse(response, route) {
  const url = new URL(response.url())
  return ['127.0.0.1', 'localhost'].includes(url.hostname) && url.port === '8875' && url.pathname === route
}

function check(report, name, passed, details = null) {
  const result = { name, passed: Boolean(passed), ...(details == null ? {} : { details }) }
  report.assertions.push(result)
  if (!passed) throw new Error(`Journey assertion failed: ${name}${details ? ` (${JSON.stringify(details)})` : ''}`)
}

async function main() {
  const report = {
    mode,
    frontend: FRONTEND,
    backend: BACKEND,
    real_services_only: true,
    inputs_used: [],
    assertions: [],
    requests: [],
    screenshots: [],
    source_navigation: null,
    started_at: new Date().toISOString(),
  }
  const output = path.join(EVIDENCE, `browser-${mode}.json`)
  await mkdir(EVIDENCE, { recursive: true })
  let browser
  let page
  try {
    const { inputs, examples, compositions } = await inputSpecs()
    browser = await chromium.launch({ headless: true })
    const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } })
    page = await context.newPage()
    page.setDefaultTimeout(180_000)
    await page.goto(FRONTEND, { waitUntil: 'domcontentloaded', timeout: 30_000 })
    await page.getByRole('heading', { name: 'Draft Analyzer' }).waitFor()
    check(report, 'frontend_loaded', new URL(page.url()).port === '5174', page.url())

    const screenshot = async (name) => {
      const filename = `browser-${mode}-${name}.png`
      await page.screenshot({ path: path.join(EVIDENCE, filename), fullPage: true })
      report.screenshots.push(filename)
    }

    const runSingle = async (id) => {
      report.inputs_used.push(id)
      await page.getByRole('button', { name: 'Single clause' }).click()
      await page.locator('textarea#clause').fill(inputs[id])
      const pending = page.waitForResponse((r) => backendResponse(r, '/score'), { timeout: 180_000 })
      await page.getByRole('button', { name: 'Check', exact: true }).click()
      const response = await pending
      const payload = await response.json()
      report.requests.push({ id, route: '/score', status: response.status(), response: payload })
      if (response.status() === 200) {
        await page.locator('article.flag').first().waitFor({ state: 'visible' })
        await page.locator('article.flag details.layer-detail > summary').first().click()
      }
      else await page.getByRole('alert').waitFor({ state: 'visible' })
      return { status: response.status(), payload }
    }

    const runContract = async (id) => {
      report.inputs_used.push(id)
      await page.getByRole('button', { name: 'Full contract draft' }).click()
      await page.locator('textarea#clause').fill(inputs[id])
      const pending = page.waitForResponse((r) => backendResponse(r, '/analyze'), { timeout: 180_000 })
      await page.getByRole('button', { name: 'Analyze full contract', exact: true }).click()
      const response = await pending
      const payload = await response.json()
      report.requests.push({ id, route: '/analyze', status: response.status(), response: payload })
      if (response.status() === 200) {
        await page.locator('p.plain-text').filter({ hasText: 'We checked' }).waitFor({ state: 'visible' })
      } else {
        await page.getByRole('alert').waitFor({ state: 'visible' })
      }
      return { status: response.status(), payload }
    }

    if (mode === 'embedding') {
      const result = await runSingle('ex_101')
      check(report, 'ex_101_retrieved_expected_case', result.status === 200 && result.payload.precedents?.some((p) =>
        examples.ex_101.expected.expected_case_keys.includes(p.case_key)), result.payload.precedents?.map((p) => p.case_key) ?? [])
      const expectedCase = result.payload.precedents.find((p) => examples.ex_101.expected.expected_case_keys.includes(p.case_key))
      await page.locator('.precedents-block details > summary').first().click()
      const body = (await page.locator('body').innerText()).toLowerCase()
      check(report, 'ex_101_shows_reference_and_review_scope',
        body.includes('retrieved reference comparisons') && body.includes('reviewed reference clause') &&
        body.includes('the submitted draft was not separately reviewed'))
      check(report, 'ex_101_shows_source_links', Boolean(expectedCase?.sources?.some((s) => /^https?:\/\//i.test(s.url))))
      await screenshot('ex_101-desktop')

      await page.setViewportSize({ width: 375, height: 812 })
      const mobile = await page.evaluate(() => {
        const block = document.querySelector('.precedents-block')
        const source = block?.querySelector('a[href^="http"]')
        const rect = (element) => {
          if (!element) return null
          const { left, right, width } = element.getBoundingClientRect()
          return { left, right, width }
        }
        return {
          viewport: innerWidth,
          document: document.documentElement.scrollWidth,
          body: document.body.scrollWidth,
          precedent: block && { ...rect(block), clientWidth: block.clientWidth, scrollWidth: block.scrollWidth },
          source: rect(source),
        }
      })
      const fits = (rect) => Boolean(rect && rect.left >= 0 && rect.right <= mobile.viewport)
      check(report, 'mobile_375_has_no_horizontal_overflow', mobile.document <= mobile.viewport && mobile.body <= mobile.viewport &&
        fits(mobile.precedent) && fits(mobile.source) && mobile.precedent.scrollWidth <= mobile.precedent.clientWidth + 1, mobile)
      await screenshot('ex_101-mobile-375')
      await page.setViewportSize({ width: 1440, height: 1000 })

      const source = expectedCase.sources.find((s) => /^https?:\/\//i.test(s.url))
      const precedentLinks = await page.locator('.precedents-block a[target="_blank"]').all()
      let link = null
      for (const candidate of precedentLinks) {
        if (await candidate.getAttribute('href') === source.url) {
          link = candidate
          break
        }
      }
      check(report, 'source_authority_link_is_visible', Boolean(link), source.url)
      let navResponse = null
      const navigationResponses = []
      const captureNavigation = (response) => {
        if (response.request().isNavigationRequest()) navigationResponses.push(response)
      }
      context.on('response', captureNavigation)
      const popupTask = page.waitForEvent('popup', { timeout: 12_000 }).then(async (popup) => {
        try {
          await popup.waitForLoadState('domcontentloaded', { timeout: 20_000 })
          navResponse = navigationResponses.filter((response) => response.frame().page() === popup).at(-1) ?? null
          return { opened: true, url: popup.url(), status: navResponse?.status() ?? null, title: await popup.title().catch(() => '') }
        } catch (error) {
          return { opened: true, url: popup.url(), status: null, error: String(error) }
        } finally {
          await popup.close().catch(() => {})
        }
      }).catch((error) => ({ opened: false, error: String(error) }))
      await link.click()
      const navigation = await popupTask
      const accessBlocked = /just a moment|verify|captcha|access denied/i.test(navigation.title ?? '')
      report.source_navigation = { href: source.url, ...navigation, access_blocked: accessBlocked,
        loaded_primary_source: Boolean(navResponse && navResponse.status() === 200 && !accessBlocked) }
      context.off('response', captureNavigation)
      check(report, 'source_navigation_result_recorded', report.source_navigation.opened, report.source_navigation)

      const flagged = await runSingle('ex_153')
      check(report, 'ex_153_supported_flag', flagged.status === 200 && flagged.payload.matched === true &&
        flagged.payload.clause_type === 'Cap On Liability' && flagged.payload.matching_method === 'embedding',
        { status: flagged.status, matched: flagged.payload.matched, type: flagged.payload.clause_type, method: flagged.payload.matching_method })
      check(report, 'ex_153_embedding_badge_visible', (await page.locator('body').innerText()).includes('REAL WORDING FAMILY (CUAD)'))
      await screenshot('ex_153')

      const abstained = await runSingle('ex_148')
      check(report, 'ex_148_abstains', abstained.status === 200 && abstained.payload.matched === false &&
        abstained.payload.trace?.clauses?.[0]?.outcome?.abstain_reason === 'force_majeure_guard',
        { status: abstained.status, matched: abstained.payload.matched, reason: abstained.payload.trace?.clauses?.[0]?.outcome?.abstain_reason })
      check(report, 'ex_148_abstention_wording_visible', (await page.locator('body').innerText()).includes('Nothing flagged here'))
      await screenshot('ex_148')
    } else {
      const single = await runSingle('ex_153')
      if (mode === 'failure') {
        const text = await page.locator('[role="alert"]').innerText()
        check(report, 'failure_is_visible_and_not_a_flag', single.status === 503 &&
          text.includes(single.payload.plain.headline) && text.includes('nothing was guessed') &&
          text.includes('Please try again') && await page.locator('article.flag').count() === 0, { status: single.status, text })
      } else {
        const expectedMethod = mode === 'keyword' ? 'keyword' : 'type_only'
        check(report, `${mode}_flag_path`, single.status === 200 && single.payload.matched === true &&
          single.payload.matching_method === expectedMethod, { status: single.status, method: single.payload.matching_method })
        const trace = single.payload.trace ?? {}
        if (mode === 'credit_out') check(report, 'credit_out_reason_recorded', trace.fallback_reason === 'credit_out_402', trace.fallback_reason)
        if (mode === 'spend_cap') check(report, 'spend_cap_reason_recorded', trace.fallback_reason === 'spend_cap', trace.fallback_reason)
        const visible = await page.locator('body').innerText()
        const label = expectedMethod === 'keyword' ? 'KEYWORD MATCH (LAST RESORT)' : 'TYPE ONLY, WORDING NOT COMPARED'
        check(report, `${mode}_fallback_label_visible`, visible.includes(label))
        if (mode === 'credit_out') check(report, 'credit_out_notice_visible', visible.includes('not available right now'))
        if (mode === 'spend_cap') check(report, 'spend_cap_notice_visible', visible.includes("budget for paid checks is used up"))
      }
      await screenshot(`ex_153-${mode}`)
    }

    const contractIds = mode === 'embedding' ? ['fc_001', 'fc_002'] : ['fc_001']
    for (const id of contractIds) {
      const result = await runContract(id)
      if (mode === 'failure') {
        const text = await page.locator('[role="alert"]').innerText()
        check(report, `${id}_full_contract_failure_visible`, result.status === 503 && text.includes('nothing was guessed') &&
          await page.locator('article.flag').count() === 0,
          { status: result.status, text })
      } else {
        check(report, `${id}_full_contract_ui_completed`, result.status === 200 && result.payload.total_clauses >= 3 &&
          (await page.locator('body').innerText()).includes('Show the detail for the whole contract'),
          { status: result.status, total_clauses: result.payload.total_clauses })
        if (mode === 'embedding') {
          const byInput = (id) => result.payload.clauses.find((c) => c.text.includes(inputs[id].slice(0, 45)))
          const ref = byInput('ex_101')
          const cap = byInput('ex_153')
          const fm = byInput('ex_148')
          const key = examples.ex_101.expected.expected_case_keys[0]
          check(report, `${id}_contains_reference`, Boolean(ref?.flag?.precedents?.some((p) => p.case_key === key)))
          check(report, `${id}_contains_supported_flag`, Boolean(cap?.matched && cap.flag.clause_type === 'Cap On Liability'))
          check(report, `${id}_contains_abstention`, Boolean(fm && !fm.matched))
          const referenceIndex = result.payload.clauses.findIndex((c) => c.flag?.precedents?.some((p) => p.case_key === key))
          const card = page.locator('article.flag').nth(referenceIndex)
          await card.locator('details.layer-detail > summary').click()
          await card.locator('.precedents-block details > summary').first().click()
          const referenceText = await card.innerText()
          check(report, `${id}_reference_notes_visible_in_contract_ui`, referenceText.includes('The submitted draft was not separately reviewed'))
          check(report, `${id}_source_link_visible_in_contract_ui`, await card.locator('.precedents-block a[href^="http"]').count() > 0)
        }
      }
      await screenshot(id)
    }
  } catch (error) {
    report.error = { name: error?.name ?? 'Error', message: String(error?.message ?? error), stack: error?.stack ?? null }
    if (page) {
      const filename = `browser-${mode}-failure.png`
      await page.screenshot({ path: path.join(EVIDENCE, filename), fullPage: true }).catch(() => {})
      report.screenshots.push(filename)
    }
  } finally {
    report.finished_at = new Date().toISOString()
    report.complete = !report.error && report.assertions.every((x) => x.passed)
    await writeFile(output, `${JSON.stringify(report, null, 2)}\n`, 'utf8')
    await browser?.close()
  }
  process.stdout.write(`${JSON.stringify({ output, complete: report.complete, assertions: report.assertions.length, error: report.error?.message ?? null })}\n`)
  if (!report.complete) process.exitCode = 1
}

await main()
