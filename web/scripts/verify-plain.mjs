// Local, keyless check of the plain-language layer, end to end in a real browser. Assert first, then screenshot.
// Usage: APP_URL=http://localhost:5183 BROKEN_API=http://127.0.0.1:8012 node scripts/verify-plain.mjs <out-dir>
// APP_URL is a Vite dev server whose VITE_API_URL points at the HEALTHY local API. Never clicks Approve/Reject/Edit/Reopen.
//
// Scenario F (failed part) is a REAL 503, not a stub: BROKEN_API is a second local copy of the API whose EMBED_API_URL is a
// closed local port, so its embedding call fails and the real API code answers 503 with run_id and plain text. The page's
// /analyze request for part 3 only is routed to that API; every other part goes to the healthy API untouched.
// Scenario H replaces only the key_terms field of the real local /analyze response (the extractor needs a paid key, so locally
// ok is always false); nothing else is stubbed.
// Nothing leaves the machine. Scenario G reads the local Postgres through python (psycopg).
import { chromium, expect } from '@playwright/test'
import { execFileSync } from 'node:child_process'
import { mkdirSync, writeFileSync } from 'node:fs'

const APP = process.env.APP_URL ?? 'http://localhost:5183'
const BROKEN = process.env.BROKEN_API ?? 'http://127.0.0.1:8012'
const PY = process.env.PYTHON ?? 'M:/Coding_Projects/quantify/.venv/Scripts/python.exe'
const out = process.argv[2] ?? 'plain-shots'
mkdirSync(out, { recursive: true })
const shot = (page, name) => page.screenshot({ path: `${out}/${name}.png`, fullPage: true })

const COC = `In the event of any direct or indirect Change of Control of Company, Counterparty may immediately terminate this Agreement in its sole discretion upon written notice, without refund of any prepaid fees. 'Change of Control' means any transfer of beneficial ownership of twenty percent (20%) or more of the voting equity of Company or any parent entity, or any change in the composition of the board of directors.`
const CAFE = "The cafeteria serves lunch from noon until two o'clock on weekdays."
const CLAUSES = [
  '1. Term. This Agreement starts on January 1, 2027 between Acme Corp. and Beta LLC.',
  `2. Change of Control. ${COC}`,
  "3. Liability. In no event shall either party's aggregate liability exceed the fees paid in the twelve (12) months preceding the claim, being no more than $250,000.",
  '4. Cafeteria. The cafeteria serves lunch on weekdays.',
]
const CONTRACT = CLAUSES.join('\n')
const LONG_TEMPLATES = [
  'Liability. In no event shall either party aggregate liability to the other exceed the fees paid in the twelve months preceding the claim, whether in contract, tort or otherwise, and neither party is liable for indirect loss.',
  'Termination. Either party may terminate this Agreement for convenience at any time on thirty days written notice to the other party, without penalty and without any obligation to give reasons for doing so.',
  'Change of Control. If a party undergoes a change of control, the other party may terminate this Agreement on written notice given within sixty days after learning of that change of control.',
  'Governing Law. This Agreement is governed by the laws of the State of New York, and the parties submit to the exclusive jurisdiction of the courts located in New York County for any dispute.',
  'Confidentiality. Each party shall keep the other party confidential information secret and shall use it only to perform this Agreement, for a period of five years after termination.',
  'Notices. All notices must be in writing and delivered by hand or by registered mail to the address stated on the first page, and are effective on receipt by the addressee.',
]
function longContract(chars = 46000) {
  const lines = []
  let len = 0
  for (let i = 1; len < chars; i++) {
    const l = `${i}. ${LONG_TEMPLATES[i % LONG_TEMPLATES.length]}`
    lines.push(l)
    len += l.length + 1
  }
  return lines.join('\n')
}
const LONG = longContract()
const NOFLAG_CONTRACT = '1. Cafeteria. The cafeteria serves lunch on weekdays.'
const sentTexts = [COC, CAFE, ...CLAUSES, NOFLAG_CONTRACT, ...LONG_TEMPLATES]
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

const results = []
const info = { sampleIds: {} }
const errors = []
const runIds = new Set() // every run_id any response carried, for the stored-trace check
const watch = (page) => {
  page.on('pageerror', (e) => errors.push(String(e)))
  page.on('response', async (r) => {
    if (r.request().method() !== 'POST' || !/\/(score|analyze)$/.test(r.url())) return
    try {
      const b = await r.json()
      const id = b?.trace?.run_id ?? b?.run_id
      if (id) runIds.add(id)
    } catch { /* body unreadable: nothing to record */ }
  })
}
const scenario = async (name, page, fn) => {
  try {
    const values = await fn()
    results.push({ scenario: name, pass: true, values })
    console.log(`PASS ${name}`)
  } catch (e) {
    results.push({ scenario: name, pass: false, error: String(e).slice(0, 1500) })
    console.log(`FAIL ${name}: ${String(e).split('\n')[0]}`)
    await page.screenshot({ path: `${out}/zz-failure-${name.slice(0, 1)}.png`, fullPage: true }).catch(() => {})
  }
}

const isScore = (r) => r.url().endsWith('/score') && r.request().method() === 'POST'
const isAnalyze = (r) => r.url().endsWith('/analyze') && r.request().method() === 'POST'
async function checkSingle(page, text) {
  await page.goto(APP)
  await page.getByLabel('Clause text').fill(text)
  const [resp] = await Promise.all([page.waitForResponse(isScore, { timeout: 90000 }), page.getByRole('button', { name: 'Check', exact: true }).click()])
  expect(resp.status()).toBe(200)
  const body = await resp.json()
  await expect(page.locator('[role=status] article.flag')).toHaveCount(1, { timeout: 15000 })
  return body
}
const txt = async (loc) => (await loc.textContent())?.trim() ?? ''
const FORBIDDEN = ['Legal-BERT', 'Jev', 'ScaleDown', 'Qwen', 'cosine', 'embedding', 'margin', 'SYNTHETIC', '90% interval']
const OUTSIDE_DETAILS = /\$\s?\d|per contract[- ]year|\/ contract-yr|dispute rate|Flag:/i
const PATTERN_NOTE = 'The figures show a pattern across contracts, not that this clause causes disputes or losses.'
const CONTRACT_GUIDE = 'Each flagged clause below shows a confidence level and the reason for it.'
const CONTRACT_NOTICE = 'The dispute and loss figures for flagged clauses are made up: we invented them to show how the tool will work, and they are not based on real disputes. Do not rely on them for any decision.'
const DETAIL_ONLY_WORDS = ['segmented', 'abstained', 'ScaleDown', 'verbatim', 'extraction'] // must not be visible in the default contract view
const OLD_TILE_LABELS = ['Clauses segmented', 'Clauses flagged', 'Unflagged / abstained']

// What a reader sees of the plain layer, as one object.
async function plainLayer(card) {
  const chip = card.locator('.conf-chip')
  const notice = card.locator('.notice-fake')
  return {
    headline: await txt(card.locator('.plain-headline')),
    confidence: (await chip.count()) ? await txt(chip) : null,
    text: await txt(card.locator('.plain-text')),
    notice: (await notice.count()) ? await txt(notice) : null,
  }
}

const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1100, height: 800 } })
watch(page)
const card = page.locator('[role=status] article.flag').first()
let cBody = null
let samples = { reading: {} }

await scenario('A plain view, single flagged clause', page, async () => {
  const body = await checkSingle(page, COC)
  const crosscheck = body.trace.clauses[0].steps.find((s) => s.step === 'crosscheck')
  const pctAllowed = typeof crosscheck?.held_out_accuracy === 'number'
  await expect(card.locator('.plain-headline')).toBeVisible()
  expect((await txt(card.locator('.plain-headline'))).length).toBeGreaterThan(0)
  const l = await plainLayer(card)
  const note = card.locator('.pattern-note')
  await expect(note).toBeVisible()
  await expect(note).toHaveText(PATTERN_NOTE)
  const noteText = await txt(note)
  expect(noteText).not.toMatch(/[0-9%]/)
  expect(await note.evaluate((n) => n.closest('.notice-fake') === null && n.closest('details') === null)).toBe(true)
  expect(await card.locator('.notice-fake').evaluate((n, cls) => {
    for (let s = n.nextElementSibling; s; s = s.nextElementSibling) if (s.classList.contains(cls)) return true
    return false
  }, 'pattern-note')).toBe(true) // the note comes after the made-up-figures notice
  expect(l.confidence).toMatch(/^Confidence: (High|Fairly high|Moderate|Low|Very low)$/)
  expect(l.text.length).toBeGreaterThan(0)
  await expect(card.locator('.notice-fake')).toBeVisible()
  expect(l.notice).toContain('made up')
  expect(await card.locator('details.layer-detail').evaluate((d) => d.open)).toBe(false)
  await expect(card.locator('h3')).toBeHidden()
  await expect(card.locator('.synthetic')).toBeHidden()
  expect(await card.locator('h3').count()).toBeGreaterThan(0) // still in the DOM
  expect(await card.locator('.synthetic').count()).toBeGreaterThan(0)
  const visible = [l.headline, l.confidence, l.text, l.notice, noteText].filter(Boolean).join('\n')
  for (const w of FORBIDDEN) expect(visible.toLowerCase(), `plain layer mentions "${w}"`).not.toContain(w.toLowerCase())
  if (!pctAllowed) expect(visible, 'plain layer shows a % with no held_out_accuracy').not.toContain('%')
  const region = await page.locator('[role=status]').innerText() // innerText leaves out the closed details
  samples.reading.flagged = region
  expect(region).not.toMatch(OUTSIDE_DETAILS)
  expect(region).not.toContain('SYNTHETIC')
  expect(l).toEqual({ headline: body.plain.headline, confidence: `Confidence: ${body.plain.confidence}`, text: body.plain.text, notice: body.plain.notice })
  await shot(page, '01-plain-single-flagged')
  samples.flagged = l
  return { headline: l.headline, confidence: l.confidence, path: body.trace.path, fallback_reason: body.trace.fallback_reason, held_out_accuracy: crosscheck?.held_out_accuracy ?? null, run_id: body.trace.run_id }
})

await scenario('B plain view, single clause not flagged', page, async () => {
  const body = await checkSingle(page, CAFE)
  expect(body.matched).toBe(false)
  await expect(card.locator('.plain-headline')).toBeVisible()
  await expect(card.locator('.plain-text')).toBeVisible()
  const l = await plainLayer(card)
  expect(l.headline.length).toBeGreaterThan(0)
  expect(l.text.length).toBeGreaterThan(0)
  expect(l.headline).toBe(body.plain.headline)
  expect(l.text).toBe(body.plain.text)
  expect(l.confidence).toBe(body.plain.confidence ? `Confidence: ${body.plain.confidence}` : null)
  expect(l.notice).toBe(body.plain.notice ?? null)
  if (body.plain.notice == null) await expect(card.locator('.notice-fake')).toHaveCount(0)
  expect(await card.locator('details.layer-detail').evaluate((d) => d.open)).toBe(false)
  await expect(card.locator('.pattern-note')).toHaveCount(0)
  samples.reading.notFlagged = await page.locator('[role=status]').innerText()
  await shot(page, '02-plain-single-not-flagged')
  samples.notFlagged = l
  return { headline: l.headline, confidence: l.confidence, notice: l.notice, run_id: body.trace.run_id }
})

await scenario('C detail view, single flagged clause', page, async () => {
  cBody = await checkSingle(page, COC)
  const t = cBody.trace
  const clause = t.clauses[0]
  await card.locator('details.layer-detail > summary').click()
  expect(await card.locator('details.layer-detail').evaluate((d) => d.open)).toBe(true)
  await expect(card.locator('h3')).toContainText('Flag:')
  await expect(card.locator('.badge').first()).toBeVisible()
  await expect(card.locator('.synthetic')).toBeVisible()
  await expect(card.locator('.synthetic')).toContainText('fitted to simulated disputes')
  const lis = await card.locator('ol.trace-steps li').count()
  expect(lis).toBe(clause.steps.length)
  expect(lis).toBeGreaterThanOrEqual(3)
  const ref = card.locator('details.layer-detail p.muted').last()
  await expect(ref).toContainText(`Run reference: ${t.run_id}`)
  await expect(ref).toContainText(`Clause fingerprint: ${clause.sha256.slice(0, 12)}`)
  await shot(page, '03-detail-single-open')
  const stepLabels = await card.locator('ol.trace-steps li').allTextContents()
  return { run_id: t.run_id, steps: lis, fingerprint: clause.sha256.slice(0, 12), stepLabels }
})

await scenario('D full contract, plain view', page, async () => {
  await page.goto(APP)
  await page.getByRole('button', { name: 'Full contract draft' }).click()
  await page.getByLabel('Contract draft text').fill(CONTRACT)
  const [req, resp] = await Promise.all([
    page.waitForRequest((r) => r.url().endsWith("/analyze") && r.method() === "POST"),
    page.waitForResponse(isAnalyze, { timeout: 120000 }),
    page.getByRole('button', { name: 'Analyze full contract' }).click(),
  ])
  const sent = JSON.parse(req.postData())
  expect(sent.contract_id).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/)
  expect(sent.part).toBe(1)
  expect(sent.parts).toBe(1)
  expect(resp.status()).toBe(200)
  const body = await resp.json()
  const status = page.getByRole('status')
  await expect(status.locator('article.flag')).toHaveCount(body.total_clauses, { timeout: 15000 })
  const plural = (n, one, many) => (n === 1 ? one : many)
  await expect(status.locator('p.plain-text').first()).toHaveText(
    `We checked ${body.total_clauses} ${plural(body.total_clauses, 'clause', 'clauses')}. ${body.flagged_count} ${plural(body.flagged_count, 'is', 'are')} flagged for a closer look and ${body.abstained_count} ${plural(body.abstained_count, 'is', 'are')} not.`,
  )
  expect(body.total_clauses).toBe(4)
  const cards = status.locator('article.flag')
  const layers = []
  for (let i = 0; i < body.total_clauses; i++) {
    const c = cards.nth(i)
    const l = await plainLayer(c)
    expect(l.headline.length).toBeGreaterThan(0)
    expect(l.text.length).toBeGreaterThan(0)
    expect(l.headline).toBe(body.clauses[i].plain.headline)
    expect(l.text).toBe(body.clauses[i].plain.text)
    if (body.clauses[i].flag.matched) {
      await expect(c.locator('.notice-fake')).toBeVisible()
      expect(l.notice).toBe(body.clauses[i].plain.notice)
    }
    if (body.clauses[i].flag.matched) {
      await expect(c.locator('.pattern-note')).toBeVisible()
      await expect(c.locator('.pattern-note')).toHaveText(PATTERN_NOTE)
    } else {
      await expect(c.locator('.pattern-note')).toHaveCount(0)
    }
    layers.push(l)
  }
  expect(await status.locator('details.layer-detail[open]').count()).toBe(0)
  if (body.plain_run) {
    const b = status.locator('.run-banner')
    await expect(b.locator('.failure-head')).toHaveText(body.plain_run.headline)
    await expect(b.locator('p').nth(1)).toHaveText(body.plain_run.text)
    if (body.plain_run.next) await expect(b.locator('p').nth(2)).toHaveText(body.plain_run.next)
  }
  const strip = status.locator('.summary-strip')
  await expect(strip).toHaveCount(1)
  await expect(strip).toBeVisible()
  await expect(strip.locator('.lbl')).toHaveText(['Clauses checked', 'Flagged for a closer look', 'Not flagged'])
  await expect(strip.locator('.num')).toHaveText([String(body.total_clauses), String(body.flagged_count), String(body.abstained_count)])
  const cdet = status.locator('details.contract-detail')
  await expect(cdet).toHaveCount(1)
  expect(await cdet.evaluate((d) => d.open)).toBe(false)
  await expect(cdet.locator('> summary')).toHaveText('Show the detail for the whole contract')
  for (const lbl of OLD_TILE_LABELS) {
    await expect(cdet.getByText(lbl, { exact: true })).toHaveCount(1) // in the DOM, inside the detail layer
    await expect(cdet.getByText(lbl, { exact: true })).toBeHidden()
  }
  const contractVisible = await status.innerText() // innerText leaves out the closed details
  for (const w of DETAIL_ONLY_WORDS) expect(contractVisible.toLowerCase(), `default contract view shows "${w}"`).not.toContain(w.toLowerCase())
  if (body.key_terms) {
    await expect(status.getByRole('heading', { name: 'Names, dates and amounts', exact: true })).toBeVisible()
    if (!body.key_terms.ok) {
      expect(contractVisible).toContain('We could not pick out the names, dates and amounts for this contract.')
      await expect(cdet.getByText('Key-term extraction was unavailable for this contract.', { exact: true })).toHaveCount(1)
      await expect(cdet.getByText('Key-term extraction was unavailable for this contract.', { exact: true })).toBeHidden()
    }
  }
  // Contract-level guide and notice: between the summary sentence and the tiles, outside every card and detail layer.
  expect(body.flagged_count).toBeGreaterThan(0)
  const guide = status.locator('p.contract-guide')
  await expect(guide).toHaveCount(1)
  await expect(guide).toBeVisible()
  await expect(guide).toHaveText(CONTRACT_GUIDE)
  const cnotice = status.locator('.contract-notice')
  await expect(cnotice).toHaveCount(1)
  await expect(cnotice).toBeVisible()
  await expect(cnotice).toHaveText(CONTRACT_NOTICE)
  await expect(cnotice).toHaveAttribute('role', 'note')
  const withNotice = body.clauses.filter((c) => c.plain?.notice)
  const perCard = withNotice[0].plain.notice
  expect(perCard.split('for this clause').length - 1).toBe(1)
  expect(perCard.replace('for this clause', 'for flagged clauses')).toBe(await txt(cnotice))
  const summary = status.locator('p.plain-text').first()
  expect(await summary.evaluate((n) => n.classList.contains('contract-guide'))).toBe(false) // still the summary sentence
  expect(await status.evaluate((root) => {
    const q = (s) => root.querySelector(s)
    const nodes = [q('p.plain-text'), q('p.contract-guide'), q('.contract-notice'), q('.summary-strip')]
    const before = (a, b) => !!(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING)
    return nodes.every(Boolean) && before(nodes[0], nodes[1]) && before(nodes[1], nodes[2]) && before(nodes[2], nodes[3])
  })).toBe(true)
  expect(await status.locator('p.contract-guide, .contract-notice').evaluateAll((ns) => ns.length > 0 && ns.every((n) => n.closest('article.flag') === null && n.closest('details') === null))).toBe(true)
  await expect(status.locator('.notice-fake')).toHaveCount(withNotice.length + 1)
  await expect(status.locator('article.flag .notice-fake')).toHaveCount(withNotice.length)
  for (const s of [CONTRACT_GUIDE, CONTRACT_NOTICE]) expect(contractVisible.split(s).length - 1, `"${s.slice(0, 30)}" visible once`).toBe(1)
  samples.reading.contract = contractVisible
  await shot(page, '04-plain-contract')
  await cdet.locator('> summary').click()
  expect(await cdet.evaluate((d) => d.open)).toBe(true)
  for (const lbl of OLD_TILE_LABELS) await expect(cdet.getByText(lbl, { exact: true })).toBeVisible()
  if (body.key_terms) {
    await expect(cdet.getByRole('heading', { name: 'Key terms', exact: true })).toBeVisible()
    await expect(cdet.getByText('Extracted by ScaleDown; only terms that appear word for word in the contract are shown.', { exact: true })).toBeVisible()
  }
  await shot(page, '07-contract-detail-open')
  info.sampleIds.contractD = sent.contract_id
  return { contract_id: sent.contract_id, total: body.total_clauses, flagged: body.flagged_count, abstained: body.abstained_count, plain_run: body.plain_run, headlines: layers.map((l) => l.headline), run_id: body.trace.run_id, key_terms_ok: body.key_terms?.ok ?? null, strip_labels: await strip.locator('.lbl').allTextContents() }
})

await scenario('N full contract, nothing flagged', page, async () => {
  const p = await browser.newPage({ viewport: { width: 1100, height: 800 } })
  watch(p)
  try {
    await p.goto(APP)
    await p.getByRole('button', { name: 'Full contract draft' }).click()
    await p.getByLabel('Contract draft text').fill(NOFLAG_CONTRACT)
    const [resp] = await Promise.all([p.waitForResponse(isAnalyze, { timeout: 120000 }), p.getByRole('button', { name: 'Analyze full contract' }).click()])
    expect(resp.status()).toBe(200)
    const body = await resp.json()
    expect(body.flagged_count).toBe(0) // if the real API ever flags this clause, fail loudly rather than patch it
    expect(body.total_clauses).toBeGreaterThan(0)
    expect(body.clauses.filter((c) => c.plain?.notice)).toEqual([])
    const status = p.getByRole('status')
    await expect(status.locator('article.flag')).toHaveCount(body.total_clauses, { timeout: 15000 })
    await expect(status.locator('p.plain-text').first()).toBeVisible()
    expect(await txt(status.locator('p.plain-text').first())).toMatch(/^We checked /)
    await expect(status.locator('.contract-guide')).toHaveCount(0)
    await expect(status.locator('.contract-notice')).toHaveCount(0)
    await expect(status.locator('.notice-fake')).toHaveCount(0)
    const region = await status.innerText()
    expect(region).not.toContain(CONTRACT_GUIDE)
    expect(region).not.toContain('made up')
    samples.contractNothingFlagged = region
    return { total: body.total_clauses, flagged: body.flagged_count, run_id: body.trace?.run_id ?? null, source: 'real local /analyze response, nothing patched' }
  } finally {
    await p.close()
  }
})

// E and F use fresh pages so earlier state cannot leak in.
await scenario('E progress wording, long contract', page, async () => {
  const p = await browser.newPage({ viewport: { width: 1100, height: 800 } })
  watch(p)
  try {
    expect(LONG.length).toBeGreaterThan(40000)
    await p.route('**/analyze', async (route) => {
      if (route.request().method() !== 'POST') return route.continue()
      await sleep(2500)
      await route.continue()
    })
    await p.goto(APP)
    await p.getByRole('button', { name: 'Full contract draft' }).click()
    await p.getByLabel('Contract draft text').fill(LONG)
    await p.getByRole('button', { name: 'Analyze full contract' }).click()
    const status = p.getByRole('status')
    await expect(status).toContainText(/Checking your contract: \d+ of \d+ sections done\. Long contracts take about a minute\./, { timeout: 10000 })
    const line = (await status.locator('p.muted').first().textContent()) ?? ''
    expect(line).toMatch(/Checking your contract: \d+ of \d+ sections done\. Long contracts take about a minute\./)
    const parts = Number(line.match(/of (\d+) sections/)[1])
    expect(parts).toBeGreaterThanOrEqual(4)
    await shot(p, '05-progress-long-contract')
    await expect(status.locator('.summary-strip')).toBeVisible({ timeout: 240000 }) // let every part finish
    return { chars: LONG.length, parts, progress_line: line }
  } finally {
    await p.close()
  }
})

await scenario('F failed part 3 of a long contract', page, async () => {
  const p = await browser.newPage({ viewport: { width: 1100, height: 800 } })
  watch(p)
  try {
    let broken = null
    let sent3 = null
    await p.route('**/analyze', async (route) => {
      const req = route.request()
      if (req.method() !== 'POST') return route.continue()
      const b = JSON.parse(req.postData() ?? '{}')
      if (b.part !== 3) return route.continue()
      sent3 = b
      const real = await route.fetch({ url: `${BROKEN}/analyze` }) // the real 503 from the second local API
      broken = { status: real.status(), body: await real.json() }
      await route.fulfill({ response: real, headers: { ...real.headers(), 'access-control-allow-origin': new URL(APP).origin } })
    })
    await p.goto(APP)
    await p.getByRole('button', { name: 'Full contract draft' }).click()
    await p.getByLabel('Contract draft text').fill(LONG)
    await p.getByRole('button', { name: 'Analyze full contract' }).click()
    const alert = p.locator('[role=alert]')
    await expect(alert).toBeVisible({ timeout: 180000 })
    expect(broken?.status).toBe(503)
    const b = broken.body
    expect(b.detail).toBe('A clause-type model is unavailable, so no type was guessed. Please try again later.') // no exception text
    expect(b.plain.text.length).toBeGreaterThan(0)
    const n = sent3.parts
    expect(n).toBeGreaterThanOrEqual(4)
    await expect(alert).toContainText('We could not finish checking this contract')
    await expect(alert).toContainText(`We check a long contract in sections, and section 3 of ${n} could not be checked, so we stopped and show no results, because a partly checked contract could be mistaken for a full one.`)
    await expect(alert).toContainText(b.plain.text)
    await expect(alert).toContainText(b.plain.next)
    await expect(alert).toContainText(`Reference: ${b.run_id}`)
    expect(await p.locator('article.flag').count()).toBe(0)
    expect(await p.locator('.summary-strip').count()).toBe(0)
    expect(await p.locator('.run-banner').count()).toBe(0)
    await expect(alert).toHaveCount(1)
    expect(await alert.evaluate((a) => a.closest('[role=status]') === null)).toBe(true)
    expect(await p.locator('[role=status] [role=alert]').count()).toBe(0)
    await shot(p, '06-failed-part-3')
    info.sampleIds.contractF = sent3.contract_id
    info.sampleIds.brokenRunId = b.run_id
    const visible = (await alert.innerText()).split('\n').map((s) => s.trim()).filter(Boolean)
    samples.failedPart = { alertLines: visible, headline: await txt(alert.locator('.failure-head')), paragraphs: await alert.locator('p').allTextContents() }
    return { contract_id: sent3.contract_id, parts: n, run_id_503: b.run_id, detail: b.detail, plain: b.plain }
  } finally {
    await p.close()
  }
})

await scenario('H key terms shown in plain words (key_terms patched in the response)', page, async () => {
  const p = await browser.newPage({ viewport: { width: 1100, height: 800 } })
  watch(p)
  try {
    const PATCH = {
      ok: true, backend: 'scaledown-extract',
      parties: ['Acme Corp.', 'Beta LLC'],
      dates: [{ value: 'January 1, 2027', kind: null, verbatim: true }],
      amounts: [{ value: '$250,000', context: '', in_source: true }],
    } // every value appears word for word in CONTRACT
    let realKeyTerms = null
    await p.route('**/analyze', async (route) => {
      if (route.request().method() !== 'POST') return route.continue()
      const real = await route.fetch() // the real local API answers; only key_terms is replaced below
      const json = await real.json()
      realKeyTerms = json.key_terms ?? null
      await route.fulfill({ response: real, json: { ...json, key_terms: PATCH } })
    })
    await p.goto(APP)
    await p.getByRole('button', { name: 'Full contract draft' }).click()
    await p.getByLabel('Contract draft text').fill(CONTRACT)
    const [resp] = await Promise.all([p.waitForResponse(isAnalyze, { timeout: 120000 }), p.getByRole('button', { name: 'Analyze full contract' }).click()])
    const body = await resp.json()
    const status = p.getByRole('status')
    await expect(status.locator('article.flag')).toHaveCount(body.total_clauses, { timeout: 15000 })
    await expect(status.getByRole('heading', { name: 'Names, dates and amounts', exact: true })).toBeVisible()
    const vis = await status.innerText()
    const count = (s) => vis.split(s).length - 1
    for (const v of ['Acme Corp.', 'Beta LLC', 'January 1, 2027', '$250,000']) expect(count(v), `"${v}" visible once`).toBe(1)
    await expect(status.getByText('We only show words that appear exactly as written in your contract.', { exact: true })).toBeVisible()
    expect(vis).not.toContain('ScaleDown')
    expect(vis.toLowerCase()).not.toContain('verbatim')
    const cdet = status.locator('details.contract-detail')
    expect(await cdet.evaluate((d) => d.open)).toBe(false)
    await expect(cdet.getByRole('heading', { name: 'Key terms', exact: true, includeHidden: true })).toHaveCount(1)
    await expect(cdet.getByText('Extracted by ScaleDown; only terms that appear word for word in the contract are shown.', { exact: true })).toHaveCount(1)
    await shot(p, '08-key-terms-patched')
    return { patched: 'key_terms only; every other field is the real local /analyze response', real_key_terms_ok: realKeyTerms?.ok ?? null, total: body.total_clauses, flagged: body.flagged_count, run_id: body.trace?.run_id ?? null }
  } finally {
    await p.close()
  }
})

await scenario('Z no page errors', page, async () => {
  expect(errors).toEqual([])
  return { page_errors: 0 }
})
await browser.close()

// G: stored traces, local Postgres only. Query text comes from this script, values are bound parameters.
const PYCODE = `
import json, sys, psycopg
a = json.loads(sys.argv[1])
url = "postgresql://quantify:quantify@localhost:5432/quantify"
with psycopg.connect(url) as c, c.cursor() as cur:
    cur.execute("SELECT run_id::text, route, outcome, clauses, flagged, part, parts FROM run_trace WHERE run_id = %s::uuid", (a["run_id"],))
    q1 = [dict(zip([d.name for d in cur.description], r)) for r in cur.fetchall()]
    cur.execute("SELECT part, parts, outcome, clauses, flagged FROM run_trace WHERE contract_id = %s::uuid ORDER BY part", (a["contract_id"],))
    q2 = [dict(zip([d.name for d in cur.description], r)) for r in cur.fetchall()]
    cur.execute("SELECT run_id::text, trace::text FROM run_trace WHERE run_id::text = ANY(%s)", (a["run_ids"],))
    rows = cur.fetchall()
leaks = [{"run_id": rid, "prefix": p} for rid, t in rows for p in a["prefixes"] if p in t]
print(json.dumps({"q1": q1, "q2": q2, "rows_checked": len(rows), "leaks": leaks}, default=str))
`
let g
try {
  const cId = results.find((r) => r.scenario.startsWith('C'))?.values?.run_id
  const fId = info.sampleIds.contractF
  if (!cId || !fId) throw new Error('scenario C or F produced no run id / contract id')
  const prefixes = [...new Set(sentTexts.flatMap((t) => [t.slice(0, 60), t.replace(/^\d+\.\s*/, '').slice(0, 60)]))]
  const raw = execFileSync(PY, ['-I', '-c', PYCODE, JSON.stringify({ run_id: cId, contract_id: fId, run_ids: [...runIds], prefixes })], { encoding: 'utf8', timeout: 60000 })
  g = JSON.parse(raw.trim().split('\n').pop())
  expect(g.q1.length).toBe(1)
  expect(g.q1[0].route).toBe('/score')
  const failedRow = g.q2.find((r) => r.part === 3)
  expect(failedRow?.outcome).toBe('model_unavailable')
  expect(g.rows_checked).toBeGreaterThan(0)
  expect(g.leaks).toEqual([])
  results.push({ scenario: 'G stored trace', pass: true, values: { query_by_run_id: g.q1, query_by_contract_id: g.q2, rows_checked_for_clause_text: g.rows_checked, run_ids_seen: runIds.size, prefixes_tested: prefixes.length } })
  console.log('PASS G stored trace')
} catch (e) {
  results.push({ scenario: 'G stored trace', pass: false, error: String(e).slice(0, 1500), partial: g ?? null })
  console.log(`FAIL G stored trace: ${String(e).split('\n')[0]}`)
}

const failed = results.filter((r) => !r.pass)
writeFileSync(`${out}/scenario-results.json`, JSON.stringify({ app: APP, broken_api: BROKEN, results, samples, page_errors: errors, ids: info.sampleIds }, null, 2))
console.log(failed.length ? `FAILED ${failed.length} of ${results.length} scenarios; see ${out}/scenario-results.json` : `ok: ${results.length} scenarios passed, screenshots in ${out}`)
process.exit(failed.length ? 1 : 0)
