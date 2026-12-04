// Full-demo verification for the American law firm demo: tests all 4 views against live Postgres + Qwen3-Embedding-0.6B.
import { chromium, expect } from '@playwright/test'
import fs from 'node:fs'

const out = process.argv[2] ?? 'evidence-lawfirm'
fs.mkdirSync(out, { recursive: true })
const APP = process.env.APP_URL ?? 'http://localhost:5173'
let n = 0
const shot = (page, name, fullPage = false) =>
  page.screenshot({ path: `${out}/${String(++n).padStart(2, '0')}-${name}.png`, fullPage })

const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1280, height: 860 } })
try {
  // 1. Draft Analyzer: Single clause + provenance drill-down
  await page.goto(APP)
  await page.getByRole('button', { name: 'Cap on Liability' }).click()
  await page.getByRole('button', { name: 'Check' }).click()
  const status = page.getByRole('status')
  await expect(status).toContainText('Cap On Liability: wording family', { timeout: 60000 })
  await page.locator('details.layer-detail > summary').first().click()
  await page.getByRole('button', { name: /Inspect underlying CUAD contracts/ }).click()
  await expect(status).toContainText('Source clauses in this wording family', { timeout: 15000 })
  await shot(page, 'draft-single-clause-provenance', true)

  // 1b. Live Specialist Panel (Jev + ScaleDown Classify & Extract + Legal-BERT + Laya + GLiNER2)
  await page.getByLabel('Clause text').fill(
    "Each party's total liability under this Agreement entered into on January 15, 2025 between Acme Corp and Beta LLC shall not exceed $500,000.",
  )
  await page.getByRole('button', { name: 'Run Live Specialist Panel' }).click()
  await expect(status).toContainText('Live Multi-Model Consensus', { timeout: 90000 })
  await expect(status).toContainText('jev:jev-1.14.0')
  await expect(status).toContainText('scaledown-classify:scaledown/classify-1')
  await expect(status).toContainText('encoder:legal-bert-base-cuad')
  await expect(status).toContainText('scaledown-extract')
  await expect(status).toContainText('Acme Corp')
  await expect(status).toContainText('$500,000')
  await shot(page, 'live-specialist-panel', true)

  // 2. Draft Analyzer: Full contract draft (5 clauses)
  await page.getByRole('button', { name: 'Full contract draft' }).click()
  await page.getByRole('button', { name: /US Master Services Agreement/ }).click()
  await page.getByRole('button', { name: 'Analyze full contract' }).click()
  await expect(status).toContainText('Clauses segmented', { timeout: 30000 })
  await expect(status).toContainText('5', { timeout: 5000 })
  await expect(status).toContainText('No known clause pattern matched this text closely enough.')
  await shot(page, 'draft-full-contract', true)

  // 3. Wording Explorer: Filter + side-by-side comparison
  await page.getByRole('link', { name: 'Wording Explorer' }).click()
  await expect(page.getByRole('heading', { name: /Wording Explorer/ })).toBeVisible()
  await page.locator('#ctype-filter').selectOption('Cap On Liability')
  const cmpButtons = page.getByRole('button', { name: 'Compare' })
  await expect(cmpButtons.first()).toBeVisible({ timeout: 10000 })
  await cmpButtons.nth(0).click()
  await cmpButtons.nth(1).click()
  await expect(page.getByRole('heading', { name: 'Side-by-Side Wording Comparison' })).toBeVisible()
  await shot(page, 'wording-explorer-compare', false)

  // 4. Review queue: ASBCA decision context
  await page.getByRole('link', { name: 'Review queue' }).click()
  await expect(page.getByRole('heading', { name: /Review queue \(\d+ pending\)/ })).toBeVisible({ timeout: 10000 })
  await page.getByText('Read ASBCA decision context').first().click()
  await shot(page, 'review-queue-context', false)

  // 5. Firm Beta & Graph: live Postgres telemetry
  await page.getByRole('link', { name: 'Firm Beta & Graph' }).click()
  await expect(page.getByRole('heading', { name: /Firm Beta & Graph Architecture/ })).toBeVisible()
  await expect(page.locator('body')).toContainText('515', { timeout: 10000 })
  await expect(page.locator('body')).toContainText('71,251')
  await expect(page.locator('body')).toContainText('166')
  await expect(page.locator('body')).toContainText('1,222,005')
  await expect(page.locator('body')).toContainText('postgres')
  await shot(page, 'firm-beta-telemetry', true)

  console.log(`ok: ${n} screenshots captured in ${out}`)
} catch (e) {
  await page.screenshot({ path: `${out}/zz-failure.png`, fullPage: true })
  console.error('FAIL', e.message)
  process.exitCode = 1
} finally {
  await browser.close()
}
