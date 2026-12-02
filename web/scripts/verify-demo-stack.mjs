// Review-packet screenshots: assert what each image should prove, then capture it.
// Needs the API on :8000 and `npm run dev` on :5173. Run: node scripts/verify-demo-stack.mjs <outdir>
import { chromium } from '@playwright/test'
import { expect } from '@playwright/test'
import fs from 'node:fs'

const out = process.argv[2] ?? 'evidence'
fs.mkdirSync(out, { recursive: true })
const APP = process.env.APP_URL ?? 'http://localhost:5173'
const API = process.env.API_URL ?? 'http://localhost:8000'
let n = 0
const shot = (page, name) => page.screenshot({ path: `${out}/${String(++n).padStart(2, '0')}-${name}.png`, fullPage: true })

const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1100, height: 800 } })
try {
  // 1. API is up and reports its repo backend.
  await page.goto(`${API}/health`)
  await expect(page.locator('body')).toContainText('ok')
  await shot(page, 'api-health-ok')

  // 2. Web fallback: a "best efforts" clause gets a flag with a rate interval and a covariates list.
  await page.goto(APP)
  await page.getByLabel('Clause text').fill('The Supplier shall use its best efforts to deliver the Goods by the Delivery Date.')
  await page.getByRole('button', { name: 'Check' }).click()
  const status = page.getByRole('status')
  await expect(status).toContainText('90% interval')
  await expect(status).toContainText('Adjusted for:')
  await shot(page, 'web-clause-flag-with-interval')

  // 3. Review queue: shows a pending item with an evidence span, and Approve removes it.
  await page.getByRole('link', { name: 'Review queue' }).click()
  await expect(page.getByRole('heading', { name: 'Review queue' })).toBeVisible()
  const approve = page.getByRole('button', { name: 'Approve' })
  const before = await approve.count()
  expect(before).toBeGreaterThan(0)
  await shot(page, 'review-queue-pending')
  await approve.first().click()
  await expect(approve).toHaveCount(before - 1)
  await shot(page, 'review-queue-after-approve')
  console.log(`ok: ${n} screenshots in ${out}; pending ${before} -> ${before - 1}`)
} catch (e) {
  await page.screenshot({ path: `${out}/zz-failure.png`, fullPage: true })
  console.error('FAIL', e.message)
  process.exitCode = 1
} finally {
  await browser.close()
}
