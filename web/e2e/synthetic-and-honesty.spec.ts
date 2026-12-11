// Epistemic guards in the UI: synthetic figures are off by default, the opt-in preview is fail-closed, the header shows the
// hosted runtime and roadmap notices, and degraded backends say so explicitly.
import { FIXTURE_TXT, expect, reviewEvents, startReview, test } from './support'

test('synthetic risk figures stay out of the workbench by default', async ({ page }) => {
  await page.goto('/')
  const preview = page.getByRole('checkbox', { name: 'Simulated Risk Preview (Synthetic)' })
  await expect(preview).not.toBeChecked()

  await page.getByLabel(/Load \.pdf/).setInputFiles(FIXTURE_TXT)
  const events = await reviewEvents(await startReview(page))
  const review = events.find((e) => e.event === 'complete')!.data
  expect(review.synthetic_risk_notice ?? null).toBeNull()

  await expect(page.getByLabel('Annotated document')).toBeVisible()
  await expect(page.locator('.synthetic-banner')).toHaveCount(0)
  await expect(page.locator('.finding-card .badge', { hasText: 'synthetic risk preview' })).toHaveCount(0)
})

test('the Simulated Risk Preview toggle shows the fail-closed synthetic notice', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('checkbox', { name: 'Simulated Risk Preview (Synthetic)' }).check()
  await expect(page.getByRole('checkbox', { name: 'Simulated Risk Preview (Synthetic)' })).toBeChecked()

  await page.getByLabel(/Load \.pdf/).setInputFiles(FIXTURE_TXT)
  const events = await reviewEvents(await startReview(page))
  const notice: string = events.find((e) => e.event === 'complete')!.data.synthetic_risk_notice
  expect(notice).toBeTruthy()

  const banner = page.locator('.synthetic-banner')
  await expect(banner).toBeVisible()
  await expect(banner).toContainText(notice)
  await expect(banner).toContainText('not that this clause causes disputes or losses')
  await expect(banner).toHaveAttribute('role', 'note')
})

test('the System & Roadmap Status popover states the hosted runtime and roadmap honestly', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'System & Roadmap Status' }).click()
  const dialog = page.getByRole('dialog', { name: 'System and roadmap status' })
  await expect(dialog).toBeVisible()
  await expect(dialog.getByRole('heading', { name: 'Hosted runtime' })).toBeVisible()
  await expect(dialog).toContainText('Hosted API (Decision 48)')
  await expect(dialog.locator('.status-table')).toContainText('key missing')
  await expect(dialog.getByRole('listitem').filter({ hasText: 'Zero-Egress Local-Only Edition: On Roadmap' })).toBeVisible()
  await expect(dialog.getByRole('listitem').filter({ hasText: 'Word Add-in: On Roadmap' })).toBeVisible()
  await expect(dialog).toContainText('dispute rates and dollar figures are synthetic')
  // the e2e server has no database: its corpus counts must never be labelled real
  await expect(dialog.getByRole('heading', { name: 'Corpus (SYNTHETIC demo seed, no database)' })).toBeVisible()
  await expect(dialog.getByRole('heading', { name: 'Corpus (real data)' })).toHaveCount(0)
})

test('a backend without keys or a database says so in an explicit degraded pill', async ({ page }) => {
  await page.goto('/')
  const pill = page.locator('header .degraded-pill')
  await expect(pill).toContainText('Degraded mode')
  await expect(pill).toContainText('OpenRouter key and TypeSafe (Jev) key missing')

  // The workbench itself names the fallback when the wording library is the in-memory demo set.
  await page.getByLabel(/Load \.pdf/).setInputFiles(FIXTURE_TXT)
  await startReview(page)
  await expect(page.getByRole('note').filter({ hasText: 'synthetic in-memory demo set' })).toBeVisible()
})
