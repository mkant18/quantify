// Read-only check of the hosted demo, end to end: Supabase -> Vercel function -> each page. Assert, then capture.
// Usage: APP_URL=https://quantify-demo-one.vercel.app node scripts/verify-live.mjs <out-dir>   (never clicks Approve/Reject/Edit)
import { chromium, expect } from '@playwright/test'
import { mkdirSync } from 'node:fs'

const APP = process.env.APP_URL ?? 'https://quantify-demo-one.vercel.app'
const out = process.argv[2] ?? 'live-shots'
mkdirSync(out, { recursive: true })
let n = 0
const shot = (page, name) => page.screenshot({ path: `${out}/${String(++n).padStart(2, '0')}-${name}.png`, fullPage: true })
const COC = `In the event of any direct or indirect Change of Control of Company, Counterparty may immediately terminate this Agreement in its sole discretion upon written notice, without refund of any prepaid fees. 'Change of Control' means any transfer of beneficial ownership of twenty percent (20%) or more of the voting equity of Company or any parent entity, or any change in the composition of the board of directors.`
const CONTRACT = [
  '1. Term. This Agreement starts on January 1, 2027 between Acme Corp. and Beta LLC.',
  `2. Change of Control. ${COC}`,
  "3. Liability. In no event shall either party's aggregate liability exceed the fees paid in the twelve (12) months preceding the claim, being no more than $250,000.",
  '4. Cafeteria. The cafeteria serves lunch on weekdays.',
].join('\n')

const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1100, height: 800 } })
const errors = []
page.on('pageerror', e => errors.push(String(e)))
try {
  const health = await (await page.request.get(`${APP}/api/health`)).json()
  expect(health.repo).toBe('postgres')
  expect(health.type_model.canary_ok).toBe(true)

  // Full contract: four clauses segmented; change of control and cap flagged and cross-checked; the Term line and the
  // cafeteria line abstain; key terms are shown only when verbatim.
  await page.goto(APP)
  await page.getByRole('button', { name: 'Full contract draft' }).click()
  await page.getByLabel('Contract draft text').fill(CONTRACT)
  await page.getByRole('button', { name: 'Analyze full contract' }).click()
  const status = page.getByRole('status')
  await expect(status).toContainText('Key terms', { timeout: 90000 })
  await expect(status).toContainText('Flag: Change Of Control: wording family')
  await expect(status).toContainText('Flag: Cap On Liability: wording family')
  await expect(status).not.toContainText('Flag: Exclusivity')
  await expect(status).toContainText('$250,000')
  await expect(status).toContainText('only terms that appear word for word in the contract are shown')
  await expect(page.locator('.stat-card .num').nth(1)).toHaveText('2')
  await shot(page, 'full-contract-flags-and-key-terms')

  await page.goto(`${APP}/patterns`)
  await page.getByLabel('Filter by clause type').selectOption('Change Of Control')
  await expect(page.locator('main')).toContainText('Change Of Control: wording family 13', { timeout: 30000 })
  await shot(page, 'wording-explorer-change-of-control')

  await page.goto(`${APP}/review`)
  await expect(page.locator('h2')).toContainText('Review queue (18 pending)', { timeout: 30000 })
  await shot(page, 'review-queue-read-only')

  await page.goto(`${APP}/pilot`)
  await expect(page.locator('h2')).toContainText('Firm Beta')
  await shot(page, 'firm-beta')

  await page.setViewportSize({ width: 390, height: 800 })
  await page.goto(APP)
  await page.getByLabel('Clause text').fill(COC)
  await page.getByRole('button', { name: 'Check', exact: true }).click()
  await expect(status.locator('h3')).toContainText('Flag: Change Of Control', { timeout: 90000 })
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
  await shot(page, 'narrow-screen-change-of-control')

  expect(errors).toEqual([])
  console.log(`ok: ${n} screenshots in ${out}`)
} catch (e) {
  await page.screenshot({ path: `${out}/zz-failure.png`, fullPage: true })
  throw e
} finally {
  await browser.close()
}
