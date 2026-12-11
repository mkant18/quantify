// Corpus & Evidence: Wording Explorer filtering and comparison, Graph focus by click and keyboard, and the Review Queue's
// reviewer-token gate with approve / reopen / edit, all persisting across a reload.
import { API_URL, E2E_REVIEW_TOKEN, expect, test } from './support'

test('Wording Explorer filters families, compares two wordings and opens provenance', async ({ page }) => {
  await page.goto('/corpus')
  await expect(page.getByRole('tab', { name: 'Wording Explorer' })).toHaveAttribute('aria-selected', 'true')
  const families = page.locator('.pattern-item')
  await expect(families.first()).toBeVisible()
  const total = await families.count()
  expect(total).toBeGreaterThan(1)

  // Filtering by clause type narrows the list and is reflected in the URL.
  const filter = page.getByLabel('Filter by clause type')
  const clauseType = await filter.locator('option').nth(1).getAttribute('value')
  expect(clauseType).toBeTruthy()
  await filter.selectOption(clauseType!)
  await expect(page).toHaveURL(/clause_type=/)
  await expect(families.first().locator('.badge-real').first()).toHaveText(clauseType!)
  await filter.selectOption('')
  await expect(families).toHaveCount(total)

  // Two families compare side by side, with the synthetic-outcome disclosure shown.
  await page.getByRole('button', { name: 'Compare' }).nth(0).click()
  await page.getByRole('button', { name: 'Compare' }).nth(1).click()
  await expect(page.getByRole('heading', { name: 'Side-by-Side Wording Comparison' })).toBeVisible()
  await expect(page.getByText('SYNTHETIC outcomes.')).toBeVisible()

  // Provenance lists the contracts behind a family, and closes again.
  await families.first().getByRole('button', { name: /Inspect provenance/ }).click()
  await expect(page.getByRole('heading', { name: /^Provenance:/ })).toBeVisible()
  await page.getByRole('button', { name: 'Close' }).click()
  await expect(page.getByRole('heading', { name: /^Provenance:/ })).toHaveCount(0)
})

test('Graph: a node opens its neighbourhood by click and by keyboard, and Whole map returns', async ({ page }) => {
  await page.goto('/corpus?view=graph')
  const whole = page.getByRole('group', { name: 'Map of clause types and wording families' })
  await expect(whole).toBeVisible()

  const typeNode = page.getByRole('button', { name: /^Clause type:/ }).first()
  await typeNode.focus()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('group', { name: /^Neighbours of / })).toBeVisible()
  await expect(page.locator('.graph-trail')).toBeVisible()

  await page.getByRole('button', { name: 'Whole map' }).click()
  await expect(whole).toBeVisible()

  // A mouse click on a node follows the same path.
  await page.getByRole('button', { name: /^Clause type:/ }).nth(1).click()
  await expect(page.getByRole('group', { name: /^Neighbours of / })).toBeVisible()
})

test('Review Queue is read-only without the reviewer token', async ({ page }) => {
  await page.goto('/corpus?view=queue')
  await expect(page.getByRole('heading', { name: 'Review queue (2 pending)' })).toBeVisible()
  await expect(page.getByLabel('Reviewer token')).toBeVisible()
  await expect(page.getByText(/Read-only preview/)).toBeVisible()

  // Without the token the server refuses the write, and the page says so; the item stays pending.
  await page.locator('ul.queue li').first().getByRole('button', { name: 'Approve' }).click()
  await expect(page.getByRole('alert')).toContainText('You are not signed in for this action')
  await expect(page.getByRole('heading', { name: 'Review queue (2 pending)' })).toBeVisible()
})

test('Review Queue: approve, reopen, and edit persist across a reload', async ({ page, request }) => {
  await page.goto('/corpus?view=queue')
  await page.getByLabel('Reviewer token').fill(E2E_REVIEW_TOKEN)
  await expect(page.getByText('Token entered')).toBeVisible()

  // Approve the first pending link: it leaves the queue and is listed under Approved.
  const first = page.locator('ul.queue li').first()
  const firstDispute = (await first.locator('.decision-prompt').textContent())?.match(/SYNTHETIC-\d{4}/)?.[0] ?? ''
  expect(firstDispute).toMatch(/^SYNTHETIC-\d{4}$/)
  await first.getByRole('button', { name: 'Approve' }).click()
  // The confirmation names the item and offers the undo; its wording is the page's own (not asserted verbatim).
  const confirmation = page.getByRole('status').filter({ hasText: `Marked ${firstDispute}` })
  await expect(confirmation).toBeVisible()
  await expect(confirmation.getByRole('button', { name: 'Return to pending' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Review queue (1 pending)' })).toBeVisible()

  await page.getByRole('tab', { name: /^Approved/ }).click()
  await expect(page.locator('ul.queue li', { hasText: firstDispute })).toHaveCount(1)
  await page.locator('ul.queue li', { hasText: firstDispute }).getByRole('button', { name: 'Reopen to pending' }).click()
  await page.getByRole('tab', { name: /^Proposed/ }).click()
  await expect(page.getByRole('heading', { name: 'Review queue (2 pending)' })).toBeVisible()

  // Edit the second link: an empty evidence span is refused; a corrected edit moves it to Edited.
  const second = page.locator('ul.queue li', { hasText: 'SYNTHETIC-0002' })
  await second.getByRole('button', { name: 'Edit' }).click()
  const evidence = second.getByLabel('Edited evidence span')
  await expect(evidence).toHaveValue('indemnify the other')
  await evidence.fill('')
  await second.getByRole('button', { name: 'Save edit' }).click()
  await expect(second.getByRole('alert')).toContainText('Please provide an evidence span')
  await evidence.fill('indemnify the other parties')
  await second.getByLabel('Attribution role').selectOption('primary')
  await second.getByRole('button', { name: 'Save edit' }).click()
  await expect(page.getByRole('heading', { name: 'Review queue (1 pending)' })).toBeVisible()

  // A full reload keeps the decisions (the reviewer token survives in this tab's session storage).
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Review queue (1 pending)' })).toBeVisible()
  await expect(page.getByLabel('Reviewer token')).toHaveValue(E2E_REVIEW_TOKEN)
  await page.getByRole('tab', { name: /^Edited/ }).click()
  const edited = page.locator('ul.queue li', { hasText: 'SYNTHETIC-0002' })
  await expect(edited).toHaveCount(1)
  await expect(edited).toContainText('indemnify the other parties')
  await expect(edited.getByRole('button', { name: 'Reopen to pending' })).toBeVisible()

  // The server agrees with what the page shows.
  const summary = await (await request.get(`${API_URL}/review/summary`)).json()
  expect(summary).toMatchObject({ proposed: 1, approved: 0, edited: 1 })
})
