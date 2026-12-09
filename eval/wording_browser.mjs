// Real browser journey; reuses charged, exposed wording queries only.
import { chromium } from '../web/node_modules/@playwright/test/index.mjs'
import { readFile, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const frontend = 'http://127.0.0.1:5175'
const backendPort = '8876'
const evidence = path.join(root, 'docs/evidence/2026-12-04-wording')
const queries = JSON.parse(await readFile(path.join(root, 'eval/new_queries.json'), 'utf8')).queries
const report = { frontend, backend: `http://127.0.0.1:${backendPort}`, requests: [], checks: [], screenshots: [] }
const browser = await chromium.launch({ headless: true })
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
page.setDefaultTimeout(180000)
function check(name, value) {
  report.checks.push({ name, passed: Boolean(value) })
  if (!value) throw new Error(`Failed: ${name}`)
}
try {
  await page.goto(frontend, { waitUntil: 'domcontentloaded' })
  await page.getByRole('heading', { name: 'Draft Analyzer' }).waitFor()
  for (const query of queries) {
    for (const endpoint of ['/score', '/analyze']) {
      await page.getByRole('button', { name: endpoint === '/score' ? 'Single clause' : 'Full contract draft', exact: true }).click()
      await page.locator('textarea#clause').fill(query.text)
      const pending = page.waitForResponse(response => {
        const url = new URL(response.url())
        return url.port === backendPort && url.pathname === endpoint
      })
      const started = performance.now()
      await page.getByRole('button', { name: endpoint === '/score' ? 'Check' : 'Analyze full contract', exact: true }).click()
      const response = await pending
      const body = await response.json()
      report.requests.push({ id: query.id, endpoint, status: response.status(), wall_ms: performance.now() - started, response: body })
      check(`${query.id} ${endpoint} HTTP 200`, response.status() === 200)
      check(`${query.id} ${endpoint} spend complete and zero`, body.spend?.cost_complete === true && body.spend?.cost_usd === 0)
      await page.locator('article.flag').first().waitFor({ state: 'visible' })
      const cards = page.locator('article.flag details.layer-detail > summary')
      for (const card of await cards.all()) {
        if (!await card.evaluate(el => el.parentElement.open)) await card.click()
      }
      const precedents = endpoint === '/score' ? body.precedents : body.clauses.flatMap(c => c.flag.precedents)
      check(`${query.id} ${endpoint} precedent arrays present`, Array.isArray(precedents))
      for (const precedent of precedents) {
        check(`${query.id} ${endpoint} reference scope`, precedent.draft_analysis === false && precedent.comparison_scope === 'reviewed_reference_clause')
        await page.getByText(precedent.case_name, { exact: true }).first().waitFor({ state: 'visible' })
        check(`${query.id} ${endpoint} rendered ${precedent.case_key}`, await page.getByText(precedent.case_name, { exact: true }).count() > 0)
        if (precedent.retrieval_basis === 'reviewed_mechanism_embedding') {
          check(`${query.id} ${endpoint} mechanism score labeled`, await page.getByText('reviewed-mechanism similarity', { exact: false }).count() > 0)
        }
        await page.getByText(`Reviewed reference clause (${precedent.reference_clause.clause_id})`, { exact: true }).first().click()
        check(`${query.id} ${endpoint} reference text visible`, await page.getByText(precedent.reference_clause.text, { exact: true }).first().isVisible())
        check(`${query.id} ${endpoint} notes are not draft analysis`, await page.getByText('The submitted draft was not separately reviewed;', { exact: false }).first().isVisible())
        const sourceLinks = await page.locator('a[href]').evaluateAll(links => links.map(link => link.href))
        check(`${query.id} ${endpoint} source links preserved`, precedent.sources.every(source => sourceLinks.includes(source.url)))
      }
      if (precedents.length) {
        check(`${query.id} ${endpoint} retrieval limitation visible`, await page.getByText('Retrieval similarity helps find reviewed material;', { exact: false }).count() > 0)
      }
      if (query.id === 'nw_004' && endpoint === '/score') {
        for (const width of [1440, 375]) {
          await page.setViewportSize({ width, height: 1000 })
          check(`layout ${width}px fits`, await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1))
          const filename = `browser-wording-${width}.png`
          await page.screenshot({ path: path.join(evidence, filename), fullPage: true })
          report.screenshots.push(filename)
        }
        await page.setViewportSize({ width: 1440, height: 1000 })
      }
    }
  }
} catch (error) {
  report.error = String(error)
  process.exitCode = 1
} finally {
  await browser.close()
  await writeFile(path.join(evidence, 'browser-wording.json'), JSON.stringify(report, null, 2))
}
