// Read-only verification against the live corpus, not fixture cases.
import { chromium, expect } from '@playwright/test'
import fs from 'node:fs'

const out = process.argv[2] ?? '../docs/evidence/2026-12-03-litigation-research'
const app = process.env.APP_URL ?? 'http://127.0.0.1:5183'
const api = process.env.API_URL ?? 'http://127.0.0.1:8012'
fs.mkdirSync(out, { recursive: true })
const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
const errors = []
page.on('pageerror', error => errors.push(error.message))
try {
  const response = await page.request.get(`${api}/graph`)
  expect(response.ok()).toBe(true)
  const graph = await response.json()
  const ids = new Set(graph.nodes.map(node => node.id))
  expect(ids.size).toBe(graph.nodes.length)
  expect(graph.edges.every(edge => ids.has(edge.source) && ids.has(edge.target))).toBe(true)
  const actual = graph.edges.find(edge => edge.kind === 'litigation' && edge.source === 'c:383')
  expect(actual).toBeTruthy()
  const flotek = graph.nodes.find(node => node.id === actual.target)
  expect(flotek.label).toContain('Florida Chemical')
  const record = flotek.litigation.find(item => item.contract_id === 383)
  expect(record.amounts.find(amount => amount.kind === 'paid').value).toBe('1750000')
  expect(record.docket).toBe('C.A. No. 2021-0288-JTL')
  fs.writeFileSync(`${out}/graph.json`, JSON.stringify(graph, null, 2))

  await page.goto(`${app}/graph`)
  await page.getByLabel('Find a node').fill('FLOTEKINDUSTRIES')
  await page.locator('.graph-hits button').first().click()
  const panel = page.locator('.graph-panel')
  await expect(panel).toContainText('Litigation search')
  await expect(panel).toContainText('Actual agreement identified in primary sources')
  await page.screenshot({ path: `${out}/01-contract-to-actual-litigation.png`, fullPage: true })
  await panel.locator('.graph-links button').filter({ hasText: 'Florida Chemical' }).click()
  await expect(panel).toContainText('C.A. No. 2021-0288-JTL')
  await expect(panel).toContainText('USD 1,750,000 — paid')
  await expect(panel).toContainText('The Terpene Agreement did not contain a forum selection provision.')
  expect(await panel.getByRole('link', { name: 'Amount source' }).first().getAttribute('href')).toContain('sec.gov')
  await page.screenshot({ path: `${out}/02-judicial-language-and-paid-settlement.png`, fullPage: true })
  await page.setViewportSize({ width: 390, height: 844 })
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  await page.screenshot({ path: `${out}/03-mobile-litigation-evidence.png`, fullPage: true })

  await page.getByLabel('Find a node').fill('LIMEENERGY')
  await page.locator('.graph-hits button').first().click()
  await expect(panel).toContainText('no public match found')
  await panel.getByText('Searches and case leads', { exact: true }).click()
  await expect(panel).toContainText('A public search cannot establish that no dispute occurred.')
  expect(errors).toEqual([])
  await page.screenshot({ path: `${out}/04-no-hit-search-audit.png`, fullPage: true })
  fs.writeFileSync(`${out}/browser-verification.json`, JSON.stringify({ ok: true, app, api,
    researched: Object.values(graph.meta.litigation_research).reduce((sum, n) => sum + n, 0),
    actual_contract_links: graph.meta.actual_contract_links, page_errors: errors }, null, 2))
  console.log('Live contract → litigation → primary sources / judicial language / paid amount journey passed')
} catch (error) {
  await page.screenshot({ path: `${out}/failure.png`, fullPage: true })
  throw error
} finally {
  await browser.close()
}
