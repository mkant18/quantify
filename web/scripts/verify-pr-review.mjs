// Real local API/browser journey; only the failed rerun is intercepted.
import { chromium, expect } from '@playwright/test'
import { mkdirSync, writeFileSync } from 'node:fs'

const app = process.env.APP_URL ?? 'http://127.0.0.1:5191'
const out = process.argv[2] ?? '../docs/evidence/2026-12-03-prs-3-4-review'
mkdirSync(out, { recursive: true })
const browser = await chromium.launch({ headless: true })
const page = await browser.newPage()
const errors = []
page.on('pageerror', e => errors.push(String(e)))
try {
  await page.goto(app)
  await page.locator('#clause').fill('Supplier shall use best efforts to deliver the services.')
  await page.getByRole('button', { name: 'Check', exact: true }).click()
  await expect(page.locator('.flag')).toHaveCount(1)
  await expect(page.locator('.run-banner')).toContainText('key words only')
  await expect(page.locator('.conf-chip')).toHaveText('Confidence: Very low')
  await page.getByText('Show the detail and how we got here', { exact: true }).click()
  await expect(page.locator('.trace-steps')).toContainText('Key-word match')
  await page.screenshot({ path: `${out}/single.png`, fullPage: true })

  let release
  const pending = new Promise(resolve => { release = resolve })
  let intercepted
  const requestStarted = new Promise(resolve => { intercepted = resolve })
  await page.route('**/score', async route => {
    intercepted()
    await pending
    await route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'Service unavailable' }) })
  })
  await page.getByRole('button', { name: 'Check', exact: true }).click()
  await requestStarted
  await expect(page.locator('.flag')).toHaveCount(0)
  await expect(page.locator('.run-banner')).toHaveCount(0)
  release()
  await expect(page.getByRole('alert')).toBeVisible()
  await expect(page.locator('.flag')).toHaveCount(0)
  await page.screenshot({ path: `${out}/failed-rerun.png`, fullPage: true })
  await page.unroute('**/score')

  await page.getByRole('button', { name: 'Full contract draft', exact: true }).click()
  await page.locator('#clause').fill('1. Efforts. Supplier shall use best efforts to deliver the services.\n2. Lunch. The cafeteria serves lunch at noon on weekdays.')
  await page.getByRole('button', { name: 'Analyze full contract', exact: true }).click()
  await expect(page.locator('.flag')).toHaveCount(2)
  await expect(page.locator('.contract-notice')).toBeVisible()
  await page.setViewportSize({ width: 390, height: 844 })
  await page.screenshot({ path: `${out}/contract-mobile.png`, fullPage: true })
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  expect(errors).toEqual([])
  writeFileSync(`${out}/browser.json`, JSON.stringify({ app, passed: ['real single score and fallback banner', 'trace details', 'stale result removed during rerun', 'failed rerun shows no stale flag', 'real contract analysis', '390px layout'], pageErrors: errors }, null, 2))
} finally {
  await browser.close()
}
