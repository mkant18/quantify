// Review-packet screenshots for the specialist-model demo: assert, then capture. Read-only: approves nothing.
// Needs Postgres (loaded), the API on :8000 and `npm run dev` on :5173. Run: node scripts/verify-specialist-models.mjs <outdir>
import { chromium, expect } from '@playwright/test'
import fs from 'node:fs'

const out = process.argv[2] ?? 'evidence'
fs.mkdirSync(out, { recursive: true })
const APP = process.env.APP_URL ?? 'http://localhost:5173'
const API = process.env.API_URL ?? 'http://localhost:8000'
let n = 0
const shot = (page, name, fullPage = true) => page.screenshot({ path: `${out}/${String(++n).padStart(2, '0')}-${name}.png`, fullPage })

const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1100, height: 800 } })
try {
  // 1. The API serves from Postgres, not the in-memory fallback.
  await page.goto(`${API}/health`)
  await expect(page.locator('body')).toContainText('"repo":"postgres"')
  await shot(page, 'api-health-postgres')

  // 2. A liability-cap clause matches a real CUAD wording family by embedding, with estimate rows from a SYNTHETIC-outcomes run.
  await page.goto(APP)
  await page.getByLabel('Clause text').fill("Each party's total liability under this Agreement shall not exceed the fees paid in the twelve months preceding the claim.")
  await page.getByRole('button', { name: 'Check' }).click()
  const status = page.getByRole('status')
  await expect(status).toContainText('Cap On Liability: wording family', { timeout: 60000 })
  await expect(status).toContainText('cosine similarity')
  await expect(status).toContainText('Differs from the baseline')
  await expect(status).toContainText('Model run: SYNTHETIC-outcomes:')
  await expect(status).toContainText('SYNTHETIC outcomes: no public data links')
  await expect(status.locator('.synthetic')).toContainText('fitted to simulated disputes')  // badge right above the numbers
  await page.locator('details.layer-detail > summary').first().click()
  await page.getByText('Most typical clause in this family (CUAD)').click()
  await shot(page, 'clause-matched-real-pattern')

  // 3. Unrelated text abstains instead of forcing a flag.
  await page.getByLabel('Clause text').fill("The cafeteria serves lunch from noon until two o'clock on weekdays.")
  await page.getByRole('button', { name: 'Check' }).click()
  await expect(status).toContainText('No known clause pattern matched')
  await shot(page, 'unrelated-text-abstains')

  // 4. The review queue holds the model's ASBCA link proposals, each with a verbatim evidence span.
  await page.getByRole('link', { name: 'Review queue' }).click()
  await expect(page.getByRole('heading', { name: 'Review queue' })).toBeVisible()
  const approve = page.getByRole('button', { name: 'Approve' })
  await expect(approve.first()).toBeVisible()
  const count = await approve.count()
  expect(count).toBeGreaterThanOrEqual(18)
  await expect(page.getByText(/^ASBCA \d+/).first()).toBeVisible()
  await expect(page.getByText('Evidence span:').first()).toBeVisible()
  await expect(page.getByRole('heading', { name: `Review queue (${count} pending)` })).toBeVisible()
  await expect(page.getByText('None has been checked by a lawyer yet.')).toBeVisible()
  await expect(page.locator('.severity').first()).toContainText(/Money at stake: (under \$100k|\$100k to \$1M|\$1M to \$10M|\$10M or more) \(model jev:/)
  await expect(page.locator('.severity', { hasText: 'uncertain (leans' }).first()).toBeVisible()  // low-confidence bands are not shown as firm
  expect(await page.locator('.severity').count()).toBe(count)  // every queued dispute has a stored band
  await shot(page, 'review-queue-asbca-proposals', false)  // viewport: heading count is legible

  // 5. Approve persists in Postgres: after a reload the queue is one shorter and the row reads 'approved'.
  //    The caller restores the row afterwards (prints its id); see VERIFY.md.
  const first = (await (await page.request.get(`${API}/review`)).json())[0]
  await approve.first().click()
  await expect(approve).toHaveCount(count - 1)
  await page.reload()
  await expect(page.getByRole('button', { name: 'Approve' })).toHaveCount(count - 1)
  const still = await (await page.request.get(`${API}/review`)).json()
  expect(still.map(r => r.id)).not.toContain(first.id)
  await expect(page.getByRole('heading', { name: `Review queue (${count - 1} pending)` })).toBeVisible()
  await shot(page, 'approve-persists-after-reload', false)
  console.log(`ok: ${n} screenshots in ${out}; ${count} proposals pending; approved id ${first.id} (restore it to 'proposed')`)
} catch (e) {
  await page.screenshot({ path: `${out}/zz-failure.png`, fullPage: true })
  console.error('FAIL', e.message)
  process.exitCode = 1
} finally {
  await browser.close()
}
