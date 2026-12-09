// Read-only browser check of published comparisons on the local graph API.
import { chromium, expect } from '@playwright/test'
import { mkdirSync, writeFileSync } from 'node:fs'

const app = process.env.APP_URL ?? 'http://127.0.0.1:5191'
const out = process.argv[2] ?? '../docs/evidence/2026-12-03-prs-3-4-review/analogies'
mkdirSync(out, { recursive: true })
const browser = await chromium.launch()
const page = await browser.newPage()
const errors = []
page.on('pageerror', e => errors.push(String(e)))
try {
  await page.goto(`${app}/graph`)
  await page.getByLabel('Find a node').fill('SIGA Technologies')
  await page.locator('.graph-hits button').first().click()
  const panel = page.locator('.graph-panel')
  await expect(panel).toContainText('Analogous litigation · different agreement')
  await expect(panel).toContainText('217,000,000')
  await expect(panel).toContainText('reported paid')
  await expect(panel).toContainText('195,000,000')
  await expect(panel).toContainText('Amounts can overlap and are not additive. An award is not proof of payment.')
  await panel.locator('summary').filter({ hasText: /^Compare / }).first().click()
  await expect(panel).toContainText('Shared mechanism:')
  await expect(panel).toContainText('Material differences:')
  await page.screenshot({ path: `${out}/siga-comparison.png`, fullPage: true })
  await page.setViewportSize({ width: 390, height: 844 })
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  await page.screenshot({ path: `${out}/siga-mobile.png`, fullPage: true })
  expect(errors).toEqual([])
  writeFileSync(`${out}/browser.json`, JSON.stringify({ passed: true, pageErrors: errors, scope: 'Actual local published analogy navigation, separate payment/award display, exact comparison detail and mobile layout' }, null, 2))
} finally {
  await browser.close()
}
