// Real error responses through the real review path. The API is armed per test (POST /__e2e__/fault, see eval/e2e_server.py),
// so every fault is produced by the production stream, spend admission and error mapping, with zero network.
import { API_URL, FIXTURE_TEXT, armFault, expect, reviewEvents, startReview, test } from './support'

test.describe.configure({ mode: 'serial' })

test.afterEach(async ({ request }) => {
  await armFault(request, null)
})

test('provider down (503) ends in a calm error with a reference, and no results are shown', async ({ page, request }) => {
  await armFault(request, 'provider-503')
  await page.goto('/')
  await page.getByLabel('Contract text').fill(FIXTURE_TEXT)
  const events = await reviewEvents(await startReview(page))

  const error = events.find((e) => e.event === 'error')!.data
  expect(events.some((e) => e.event === 'complete')).toBe(false)
  expect(error.reason).toBe('backend_error')
  expect(error.run_id).toBeTruthy()

  const alert = page.getByRole('alert')
  await expect(alert).toContainText(error.plain.headline)
  await expect(alert).toContainText(`Reference: ${error.run_id}`)
  await expect(page.getByLabel('Annotated document')).toHaveCount(0)
  await expect(page.getByLabel('Prioritized findings')).toHaveCount(0)

  // The failed run is still findable, and its spend is reported as unknown rather than free.
  const run = await request.get(`${API_URL}/runs/${error.run_id}`)
  expect(run.status()).toBe(200)
  expect((await run.json()).spend.accounting_status).toBe('unknown')
})

test('monthly spend cap reached ends in a plain budget message with a reference', async ({ page, request }) => {
  await armFault(request, 'spend-cap')
  await page.goto('/')
  await page.getByLabel('Contract text').fill(FIXTURE_TEXT)
  const events = await reviewEvents(await startReview(page))

  const error = events.find((e) => e.event === 'error')!.data
  expect(error.reason).toBe('spend_cap')
  const alert = page.getByRole('alert')
  await expect(alert).toContainText(error.plain.headline)
  await expect(alert).toContainText(error.plain.text)
  await expect(alert).toContainText(`Reference: ${error.run_id}`)
  await expect(page.getByLabel('Annotated document')).toHaveCount(0)
  // Admission refused before any request left the server: nothing was sent, nothing is owed.
  expect(error.spend.calls).toBe(0)
  expect(error.spend.accounting_status).toBe('complete')
})

test('credit out (402) degrades the wording check and still completes the review', async ({ page, request }) => {
  await armFault(request, 'credit-402')
  await page.goto('/')
  await page.getByLabel('Contract text').fill(FIXTURE_TEXT)
  const events = await reviewEvents(await startReview(page))

  // Product policy: a 402 is a labelled type-only fallback, never a 503 or an error banner.
  const complete = events.find((e) => e.event === 'complete')!.data
  expect(complete.trace.fallback_reason).toBe('credit_out_402')
  await expect(page.getByLabel('Annotated document')).toBeVisible()
  await expect(page.getByRole('alert')).toHaveCount(0)

  await page.locator('.receipt').click()
  await expect(page.getByText('Fallback reason: credit_out_402')).toBeVisible()
  await expect(page.getByText(`Run #${complete.run_id.slice(0, 6)}`)).toBeVisible()
})

test('an oversized upload (413) is refused with a plain message before anything is parsed', async ({ page }) => {
  await page.goto('/')
  const oversized = Buffer.alloc(10 * 1024 * 1024 + 1024, 0x20)
  await page.getByLabel(/Load \.pdf/).setInputFiles({ name: 'too-large.docx', mimeType: 'application/octet-stream', buffer: oversized })

  const alert = page.getByRole('alert')
  await expect(alert).toContainText('This text could not be sent')
  await expect(alert).toContainText(/Reference: 413\b/) // the reason phrase is the HTTP stack's, so only the code is asserted
  await expect(page.getByLabel('Contract text')).toHaveValue('')
  await expect(page.getByText(/Loaded: too-large/)).toHaveCount(0)
})
