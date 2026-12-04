// PAID live check of the plain layer: exactly ONE /analyze on the deployed site. Run only with Michael's yes.
// Usage: copy into web/scripts/ (it needs web/node_modules), then from web/: APP_URL=https://quantify-demo-one.vercel.app node scripts/verify-plain-live.mjs <out-dir>
// Saves the response's trace, spend and plain texts (no clause text) first, then asserts the page, then takes the
// screenshot; the one-request count is asserted after the screenshot.
import { chromium, expect } from '@playwright/test'
import { mkdirSync, writeFileSync } from 'node:fs'

const APP = process.env.APP_URL
if (!APP) throw new Error('set APP_URL')
const out = process.argv[2] ?? 'plain-live'
mkdirSync(out, { recursive: true })

const COC = `In the event of any direct or indirect Change of Control of Company, Counterparty may immediately terminate this Agreement in its sole discretion upon written notice, without refund of any prepaid fees. 'Change of Control' means any transfer of beneficial ownership of twenty percent (20%) or more of the voting equity of Company or any parent entity, or any change in the composition of the board of directors.`
const CONTRACT = [
  '1. Term. This Agreement starts on January 1, 2027 between Acme Corp. and Beta LLC.',
  `2. Change of Control. ${COC}`,
  "3. Liability. In no event shall either party's aggregate liability exceed the fees paid in the twelve (12) months preceding the claim, being no more than $250,000.",
  '4. Cafeteria. The cafeteria serves lunch on weekdays.',
].join('\n')

const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1100, height: 900 } })
let sent = 0
await page.route('**/analyze', (route) => (++sent === 1 ? route.continue() : route.abort())) // never a second paid request
try {
  await page.goto(APP)
  await page.getByRole('button', { name: 'Full contract draft' }).click()
  await page.getByLabel('Contract draft text').fill(CONTRACT)
  const [resp] = await Promise.all([
    page.waitForResponse((r) => r.url().endsWith('/analyze') && r.request().method() === 'POST', { timeout: 120000 }),
    page.getByRole('button', { name: 'Analyze full contract' }).click(),
  ])
  const body = await resp.json()
  const kept = {
    status: resp.status(), run_id: body.trace?.run_id ?? body.run_id, spend: body.spend, plain_run: body.plain_run ?? null,
    total_clauses: body.total_clauses, flagged_count: body.flagged_count, abstained_count: body.abstained_count,
    key_terms_ok: body.key_terms?.ok ?? null, plain: (body.clauses ?? []).map((c) => c.plain ?? c.flag?.plain ?? null), trace: body.trace,
  }
  writeFileSync(`${out}/live-check.json`, JSON.stringify(kept, null, 1))
  console.log(JSON.stringify({ status: kept.status, run_id: kept.run_id, path: body.trace?.path, fallback: body.trace?.fallback_reason, spend: body.spend?.cost_usd, calls: body.spend?.calls, confidence: kept.plain.map((p) => p?.confidence ?? null) }))

  expect(resp.status()).toBe(200)
  const status = page.getByRole('status')
  const cards = status.locator('article.flag')
  await expect(cards).toHaveCount(body.total_clauses, { timeout: 15000 })
  for (let i = 0; i < body.total_clauses; i++) {
    const p = kept.plain[i]
    await expect(cards.nth(i).locator('.plain-headline')).toHaveText(p.headline)
    await expect(cards.nth(i).locator('.plain-text')).toHaveText(p.text)
    if (p.confidence) await expect(cards.nth(i).locator('.conf-chip')).toHaveText(`Confidence: ${p.confidence}`)
    if (p.notice) await expect(cards.nth(i).locator('.notice-fake')).toContainText('made up')
  }
  expect(await status.locator('details.layer-detail[open]').count()).toBe(0)
  await page.screenshot({ path: `${out}/09-live-contract.png`, fullPage: true })
  expect(sent).toBe(1)
  console.log('ok: one live /analyze, plain layer equals the response')
} finally {
  await browser.close()
}
