// Review Workbench, happy path: upload, Deal Brief, live SSE stage strip, bidirectional finding <-> evidence jump,
// collapsed clean clauses, keyboard j/k, and the Run Inspector tied to GET /runs/{run_id}.
import { API_URL, FIXTURE_DOCX, FIXTURE_TXT, expect, reviewEvents, startReview, test } from './support'

const STAGE_LABEL: Record<string, string> = {
  parse: 'Parsing',
  key_terms: 'Key terms',
  wording_match: 'Wording match',
  defects: 'Defect verification',
  precedents: 'Precedent reranking',
}

test('uploads the .docx fixture, streams stages, and links findings to evidence', async ({ page, request }) => {
  const parseCalls: string[] = []
  page.on('request', (req) => { if (req.url() === `${API_URL}/parse`) parseCalls.push(req.url()) })

  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Quantify' })).toBeVisible()

  // Upload: .docx goes through the server parser, so /parse is called once.
  await page.getByLabel(/Load \.pdf/).setInputFiles(FIXTURE_DOCX)
  await expect(page.getByText('Loaded: contract.docx')).toBeVisible()
  await expect(page.getByLabel('Contract text')).toHaveValue(/Supplier shall use best efforts/)
  expect(parseCalls).toHaveLength(1)

  // Deal Brief: a realistic one-click scenario fills client side, jurisdiction and the brief.
  await page.getByText('Deal Brief & playbook (optional)').click()
  await page.getByRole('button', { name: 'Vendor-side MSA' }).click()
  await expect(page.getByLabel('Client side')).toHaveValue('vendor')
  await expect(page.getByLabel('Jurisdiction')).toHaveValue('NY')
  await expect(page.getByLabel('Brief / playbook')).toHaveValue(/Cap Vendor's aggregate liability/)

  // Review: the stage strip must end in the same statuses the server streamed.
  const response = await startReview(page)
  const events = await reviewEvents(response)
  expect(response.status()).toBe(200)
  // Only stage progress, the server's advisory warnings, and one final complete event.
  expect(events.map((e) => e.event).filter((e) => e !== 'stage' && e !== 'warning')).toEqual(['complete'])
  expect(events.filter((e) => e.event === 'warning').length).toBeGreaterThan(0)
  const stageEvents = events.filter((e) => e.event === 'stage').map((e) => e.data)
  expect(stageEvents[0]).toMatchObject({ stage: 'parse', status: 'started' })
  const finalStatus = new Map<string, string>()
  for (const s of stageEvents) finalStatus.set(s.stage, s.status)
  expect([...finalStatus.keys()].sort()).toEqual(Object.keys(STAGE_LABEL).sort())
  await expect(page.locator('.stage-strip')).toHaveAttribute('aria-busy', 'false')
  for (const [stage, status] of finalStatus) {
    await expect(page.locator('.stage-chip', { hasText: STAGE_LABEL[stage] })).toHaveClass(new RegExp(`stage-${status}\\b`))
  }

  const review = events.find((e) => e.event === 'complete')!.data
  const runId: string = review.run_id
  expect(runId).toBeTruthy()
  await expect(page.locator('.receipt')).toContainText(`Run #${runId.slice(0, 6)}`)

  // Findings rail: one card per defect (no wording or precedent findings in this fixture).
  const rail = page.getByLabel('Prioritized findings')
  const cards = rail.locator('.finding-card')
  await expect(cards).toHaveCount(review.defects.length)
  const effort = rail.locator('.finding-card', { hasText: 'Defect check: R-effort' })
  const payment = rail.locator('.finding-card', { hasText: 'Defect check: R-payment' })

  // Clicking a finding scrolls the exact evidence span into view and marks it active.
  await payment.click()
  await expect(payment).toHaveAttribute('aria-pressed', 'true')
  const activeMark = page.locator('mark.hl-active')
  await expect(activeMark).toHaveText('Customer shall pay all fees')
  await expect(activeMark).toBeInViewport()

  // Clicking the highlight in the document focuses its finding in the rail.
  await page.locator('mark', { hasText: 'Supplier shall use best efforts' }).click()
  await expect(effort).toHaveAttribute('aria-pressed', 'true')
  await expect(payment).toHaveAttribute('aria-pressed', 'false')

  // Keyboard: j moves to the next finding, wrapping at the end.
  await rail.locator('.wb-rail-summary').click()
  await page.keyboard.press('j')
  await expect(payment).toHaveAttribute('aria-pressed', 'true')
  await page.keyboard.press('j')
  await expect(effort).toHaveAttribute('aria-pressed', 'true')

  // Clean clauses are collapsed in the rail by default, and the toggle reveals them.
  const cleanPill = page.getByRole('button', { name: /1 clean clauses hidden/ })
  await expect(cleanPill).toHaveAttribute('aria-pressed', 'false')
  await expect(rail.locator('.clean-list')).toHaveCount(0)
  await cleanPill.click()
  await expect(rail.locator('.clean-list')).toContainText('no actionable findings')
  await page.getByRole('button', { name: 'Hide clean clauses' }).click()
  await expect(rail.locator('.clean-list')).toHaveCount(0)

  // Run Inspector: the expanded receipt lists the probabilities the server returned.
  await page.locator('.receipt').click()
  await expect(page.getByRole('heading', { name: 'Decision tree' })).toBeVisible()
  await expect(page.getByText('probability 0.91')).toBeVisible()
  await expect(page.getByText('probability 0.67')).toBeVisible()

  // Run history lists this run, and opening it shows the same run id the API reports.
  await page.getByRole('button', { name: 'Run history' }).click()
  await page.getByRole('button', { name: new RegExp(`#${runId.slice(0, 6)} `) }).click()
  await expect(page.locator('.card-subtle')).toContainText(`Run #${runId.slice(0, 6)}`)

  const detail = await request.get(`${API_URL}/runs/${runId}`)
  expect(detail.status()).toBe(200)
  const body = await detail.json()
  expect(body.run_id).toBe(runId)
  expect(body.trace.run_id).toBe(runId)
  // Epistemic rule: the stored trace never carries contract text.
  expect(JSON.stringify(body.trace)).not.toContain('Customer shall pay all fees')
  expect(JSON.stringify(body.trace)).not.toContain('Supplier shall use best efforts')
  const listing = await request.get(`${API_URL}/runs`)
  expect((await listing.json()).runs.map((r: { run_id: string }) => r.run_id)).toContain(runId)
})

test('a plain .txt upload is read in the browser, without a server parse', async ({ page }) => {
  const parseCalls: string[] = []
  page.on('request', (req) => { if (req.url() === `${API_URL}/parse`) parseCalls.push(req.url()) })

  await page.goto('/')
  await page.getByLabel(/Load \.pdf/).setInputFiles(FIXTURE_TXT)
  await expect(page.getByText('Loaded: contract.txt')).toBeVisible()
  await expect(page.getByLabel('Contract text')).toHaveValue(/Customer shall pay all fees/)
  expect(parseCalls).toEqual([])

  const response = await startReview(page)
  const events = await reviewEvents(response)
  expect(events[events.length - 1].event).toBe('complete')
  await expect(page.getByLabel('Annotated document')).toContainText('Cafeteria Hours')
  await expect(page.locator('.receipt')).toBeVisible()

  // Clear resets the document, the findings and the run strip.
  await page.getByRole('button', { name: 'Clear' }).click()
  await expect(page.getByLabel('Contract text')).toHaveValue('')
  await expect(page.getByLabel('Annotated document')).toHaveCount(0)
  await expect(page.locator('.receipt')).toHaveCount(0)
})
