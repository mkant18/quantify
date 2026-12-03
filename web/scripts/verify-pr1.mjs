// Built-app regression check. Reads the real local database; review mutations use a separate synthetic API.
// Start the built app on :5179 and a MemoryRepo API with REVIEW_WRITE_TOKEN=pr1-isolated-test on :8013.
import { chromium, expect } from '@playwright/test'
import { preview } from 'vite'
import fs from 'node:fs'

const out = process.argv[2] ?? '../docs/evidence/2026-12-03-pr1-review'
fs.mkdirSync(out, { recursive: true })
const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1280, height: 900 } })
const errors = []
page.on('pageerror', e => errors.push(e.message))
const checks = []
let reviewServer
try {
  await page.goto('http://127.0.0.1:5179/')
  await page.getByRole('button', { name: 'Cap on Liability', exact: true }).click()
  await page.getByRole('button', { name: 'Check', exact: true }).click()
  await expect(page.locator('.flag')).toContainText('Cap On Liability', { timeout: 120000 })
  await expect(page.locator('.flag')).toContainText('SYNTHETIC OUTCOMES')
  await expect(page.locator('.flag')).not.toContainText('Cross-Model Verified')
  checks.push('Real local model score renders with synthetic outcome and classifier-guided labels')

  await page.getByRole('link', { name: 'Wording Explorer', exact: true }).click()
  const filter = page.locator('select').first()
  await expect(filter.locator('option')).toHaveCount(8)
  await filter.selectOption('Cap On Liability')
  await expect(page.locator('.pattern-list')).toBeVisible()
  await expect(filter.locator('option')).toHaveCount(8)
  await filter.selectOption('Change Of Control')
  await expect(page.locator('.pattern-item').first()).toContainText('Change Of Control')
  await expect(page).toHaveURL(/clause_type=Change/)
  checks.push('URL-synced type filters retain all options after filtering')

  await page.getByRole('link', { name: 'How to use this' }).click()
  await expect(page.getByRole('heading', { name: 'How to Use Quantify & What We Are Building' })).toBeVisible()
  await expect(page.getByRole('table').last()).toContainText('roberta-large-cuad')
  await page.screenshot({ path: `${out}/guide-desktop.png`, fullPage: true })
  for (const path of ['/', '/patterns', '/graph', '/review', '/guide', '/pilot']) {
    await page.setViewportSize({ width: 375, height: 812 })
    await page.goto(`http://127.0.0.1:5179${path}`)
    await expect(page.locator('main h2').first()).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  }
  checks.push('All six routes render at 375px without document overflow')

  reviewServer = await preview({ root: '.', preview: { host: '127.0.0.1', port: 5180, strictPort: true,
    proxy: { '/api': { target: 'http://127.0.0.1:8013', rewrite: path => path.slice(4) } } } })
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto('http://127.0.0.1:5180/review')
  await expect(page.locator('.queue > li')).toHaveCount(2)
  await expect(page.getByLabel('Reviewer token')).toBeVisible()
  await page.getByRole('button', { name: 'Approve', exact: true }).first().click()
  await expect(page.getByRole('alert')).toContainText('401')
  await expect(page.locator('.queue > li')).toHaveCount(2)
  await page.getByLabel('Reviewer token').fill('pr1-isolated-test')
  await page.getByRole('button', { name: 'Approve', exact: true }).first().click()
  await expect(page.locator('.queue > li')).toHaveCount(1)
  await expect(page.getByRole('alert')).toHaveCount(0)
  await page.getByRole('button', { name: 'Return to pending', exact: true }).click()
  await expect(page.locator('.queue > li')).toHaveCount(2)
  await page.getByRole('button', { name: 'Reject', exact: true }).first().click()
  await expect(page.locator('.queue > li')).toHaveCount(1)
  await page.getByRole('tab', { name: /Rejected/ }).click()
  await expect(page.locator('.queue > li')).toHaveCount(1)
  await page.getByRole('button', { name: 'Reopen to pending', exact: true }).click()
  await expect(page.locator('.queue > li')).toHaveCount(0)
  await page.getByRole('tab', { name: /Proposed/ }).click()
  await expect(page.locator('.queue > li')).toHaveCount(2)
  await page.getByRole('button', { name: 'Edit', exact: true }).first().click()
  await page.getByLabel('Edited evidence span').fill('')
  await page.getByRole('button', { name: 'Save edit', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('Please provide an evidence span')
  await page.getByLabel('Attribution role').selectOption('none')
  await page.getByRole('button', { name: 'Save edit', exact: true }).click()
  await expect(page.locator('.queue > li')).toHaveCount(1)
  await page.getByRole('tab', { name: /Edited/ }).click()
  await expect(page.locator('.queue > li')).toContainText('none')
  await page.screenshot({ path: `${out}/review-edited-isolated.png`, fullPage: true })
  checks.push('Isolated review: 401 denial, token, approve, return pending, reject, reopen, blank validation, edit and status filtering')
  expect(errors).toEqual([])
  fs.writeFileSync(`${out}/browser-checks.json`, JSON.stringify({ checks, pageErrors: errors, reviewScope: 'Synthetic MemoryRepo on :8013; no live review mutations' }, null, 2))
  console.log(`Passed ${checks.length} browser checks; no page errors`)
} finally {
  await browser.close()
  await reviewServer?.httpServer.close()
}
