// Review-packet screenshots for the Change Of Control scope fix and the unindexed-type guard: assert, then capture. Read-only.
// Needs Postgres (loaded), `npm run dev` on :5173 and an API running the code under test.
// The web app calls :8000; set API_URL to another port (e.g. http://localhost:8001) to test a second API without stopping the demo.
// Run: node scripts/verify-change-of-control.mjs <outdir>
import { chromium, expect } from '@playwright/test'
import fs from 'node:fs'

const out = process.argv[2] ?? 'evidence'
fs.mkdirSync(out, { recursive: true })
const APP = process.env.APP_URL ?? 'http://localhost:5173'
const API = process.env.API_URL ?? 'http://localhost:8000'
let n = 0
const shot = (page, name) => page.screenshot({ path: `${out}/${String(++n).padStart(2, '0')}-${name}.png`, fullPage: true })

const COC = `In the event of any direct or indirect Change of Control of Company, Counterparty may immediately terminate this Agreement in its sole discretion upon written notice, without refund of any prepaid fees. 'Change of Control' means any transfer of beneficial ownership of twenty percent (20%) or more of the voting equity of Company or any parent entity, or any change in the composition of the board of directors.`
const ASSIGN = 'Neither party may assign this Agreement or any of its rights or obligations hereunder without the prior written consent of the other party, which consent shall not be unreasonably withheld.'
const CAP = "Each party's total liability under this Agreement shall not exceed the fees paid in the twelve months preceding the claim."

const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1100, height: 800 } })
if (API !== 'http://localhost:8000') await page.route('http://localhost:8000/**', r => r.continue({ url: r.request().url().replace('http://localhost:8000', API) }))
const check = async text => {
  await page.getByLabel('Clause text').fill(text)
  await page.getByRole('button', { name: 'Check' }).click()
}
try {
  await page.goto(`${API}/health`)
  await expect(page.locator('body')).toContainText('"repo":"postgres"')
  const health = await (await page.request.get(`${API}/health`)).json()
  const hosted = health.embeddings === 'hosted' || API.startsWith('http://localhost')  // without hosted embeddings: type only, no cosine
  await shot(page, 'api-health-postgres')

  // The test clause is flagged as Change Of Control, not Non-Compete, and the encoder badge agrees.
  await page.goto(APP)
  const status = page.getByRole('status')
  await check(COC)
  await expect(status.locator('h3')).toContainText('Flag: Change Of Control: wording family', { timeout: 90000 })
  await expect(status).not.toContainText('Non-Compete')
  await expect(status).toContainText('legal-bert-base-cuad: Change Of Control')
  await expect(status).toContainText('Model run: SYNTHETIC-outcomes:')
  if (!API.startsWith('http://localhost')) await expect(status).toContainText('Legal-BERT and Jev agree')
  await expect(status).toContainText(hosted ? 'cosine similarity' : 'TYPE ONLY, WORDING NOT COMPARED')
  await shot(page, 'test-clause-flagged-change-of-control')

  // A clause of a type with no wording families (Anti-Assignment) abstains, although its nearest family is above the 0.6 cut.
  const raw = await (await page.request.post(`${API}/score`, { data: { text: ASSIGN } })).json()
  expect(raw.matched).toBe(false)
  await check(ASSIGN)
  await expect(status).toContainText('No known clause pattern matched', { timeout: 90000 })
  await shot(page, 'unindexed-type-abstains')

  // An indexed type still flags.
  await check(CAP)
  await expect(status.locator('h3')).toContainText('Flag: Cap On Liability: wording family', { timeout: 90000 })
  await shot(page, 'cap-clause-still-flags')

  // Classifier-first (decision 39): the right type with no close family is flagged and marked, not dropped.
  if (hosted) {
    await check('Should a third party take over the Vendor, the Client is free to bring this contract to an end.')
    await expect(status.locator('h3')).toContainText('Flag: Change Of Control: wording family', { timeout: 90000 })
    await expect(status).toContainText('UNUSUAL WORDING')
    await expect(status).toContainText('unlike any known family of its type')
    await shot(page, 'unusual-wording-marked')
  }

  // Text that is not a contract clause still abstains.
  await check("The cafeteria serves lunch from noon until two o'clock on weekdays.")
  await expect(status).toContainText('No known clause pattern matched', { timeout: 90000 })
  await shot(page, 'unrelated-text-abstains')
  console.log(`ok: ${n} screenshots in ${out}`)
} catch (e) {
  await page.screenshot({ path: `${out}/zz-failure.png`, fullPage: true })
  console.error('FAIL', e.message)
  process.exitCode = 1
} finally {
  await browser.close()
}
