// Self-check for web/src/clientPlain.ts and the trace/plain carry-through in chunk.ts. Run: node web/scripts/check-plain.ts
import assert from 'node:assert/strict'
import { accountingText, failureAccounting, failureText as rawFailureText, PartError, progressText, readAccounting, referenceSearchText, stepLabel } from '../src/clientPlain.ts'
import { mergeAnalyses, summarizeChecks } from '../src/chunk.ts'
import type { AnalyzedClause, AnalyzeResponse, RetrievalStatus, SpendSnapshot } from '../src/api.ts'

const sentences = (s: string) => (s.match(/[.!?](?=\s|$)/g) ?? []).length
// every failureText result in this file: text <= 2 sentences, next <= 2, no digit outside "k of n"
const failureText = (...a: Parameters<typeof rawFailureText>) => {
  const r = rawFailureText(...a)
  assert.ok(sentences(r.text) <= 2, `text too long: ${r.text}`)
  assert.ok(sentences(r.next) <= 2, `next too long: ${r.next}`)
  assert.ok(!/\d/.test(r.text.replace(/\d+ of \d+/, '')), `digit in text: ${r.text}`)
  return r
}

// progress
assert.equal(progressText(0, 1), 'Checking your text. This usually takes a few seconds.')
assert.equal(progressText(0, 0), 'Checking your text. This usually takes a few seconds.')
assert.equal(progressText(2, 5), 'Checking your contract: 2 of 5 sections done. Long contracts take about a minute.')

// failures (plain objects stand in for ApiError, which lives in api.ts and needs Vite)
const api = (status: number, statusText: string, extra: object = {}) => Object.assign(new Error(`${status} ${statusText}`), { status, statusText }, extra)
const sp = { headline: 'We could not check this text', text: 'A service we rely on to read the text is not available right now, so nothing was guessed.', next: 'Please try again in a few minutes.' }
const f503 = failureText(new PartError(3, 9, api(503, 'Service Unavailable', { runId: 'run-abc', plain: sp })))
assert.equal(f503.headline, 'We could not finish checking this contract')
assert.equal(f503.text, `We check a long contract in sections, and section 3 of 9 could not be checked, so we stopped and show no results, because a partly checked contract could be mistaken for a full one. ${sp.text}`)
assert.equal(sentences(f503.text), 2)
const c2 = 'Something went wrong on our side before the check finished, so nothing was guessed.'
const fC2 = failureText(new PartError(3, 9, api(500, 'x', { plain: { headline: 'We could not check this text', text: c2, next: 'Please try again. If it keeps happening, send us the reference below.' } })))
assert.equal(sentences(fC2.text), 2)
assert.ok(fC2.text.includes(c2))
assert.equal(f503.next, sp.next)
assert.equal(f503.reference, 'run-abc')
const fPart = failureText(new PartError(2, 4, api(500, 'Internal Server Error')))
assert.equal(fPart.text, 'We check a long contract in sections, and section 2 of 4 could not be checked, so we stopped and show no results, because a partly checked contract could be mistaken for a full one.')
assert.equal(sentences(fPart.text), 1)
assert.equal(fPart.next, 'Please try again.')
assert.equal(fPart.reference, '500 Internal Server Error')
const one = failureText(new PartError(1, 1, api(503, 'Service Unavailable', { runId: 'r1', plain: sp })))
assert.deepEqual(one, { ...sp, reference: 'r1' }) // single part: server wording as given
assert.deepEqual(failureText(api(503, 'x', { plain: { headline: 'H', text: 'T' } })), { headline: 'H', text: 'T', next: 'Please try again.', reference: '503 x' })
const f401 = failureText(api(401, 'Unauthorized'))
assert.equal(f401.headline, 'You are not signed in for this action')
assert.equal(f401.text, 'The server refused the request.')
assert.equal(f401.next, 'Check your review token and try again.')
assert.ok(f401.reference?.includes('401'))
assert.equal(failureText(api(403, 'Forbidden')).headline, 'You are not signed in for this action')
for (const s of [413, 422]) {
  const f = failureText(api(s, 'x'))
  assert.deepEqual([f.headline, f.text, f.next], ['This text could not be sent', 'It is empty or too long for one check.', 'Shorten the text or split it, then try again.'])
}
const f429 = failureText(api(429, 'Too Many Requests'))
assert.deepEqual([f429.headline, f429.text, f429.next], ['Too many requests', 'The service is busy.', 'Wait a minute and try again.'])
const fNet = failureText(new TypeError('Failed to fetch'))
assert.deepEqual(fNet, { headline: 'We could not reach the service', text: 'Your text was not checked.', next: 'Check your connection and try again.', reference: null })
assert.equal(failureText(new PartError(1, 1, new TypeError('x'))).headline, 'We could not reach the service')
const fOther = failureText(new Error('weird'))
assert.deepEqual(fOther, { headline: 'Something went wrong', text: 'Your text was not checked.', next: 'Please try again.', reference: null })
assert.equal(failureText(api(500, 'Internal Server Error')).reference, '500 Internal Server Error')
assert.equal(String(new PartError(2, 3, api(401, 'Unauthorized'))), 'Error: 401 Unauthorized'.replace('Error', 'PartError'))

// fix 1: page context keeps the real reason
const p503 = failureText(api(503, 'Service Unavailable', { detail: 'Review writes are disabled on this deployment.' }), 'page')
assert.deepEqual(p503, { headline: 'Something went wrong', text: 'Review writes are disabled on this deployment.', next: 'Please try again.', reference: '503 Service Unavailable' })
const p422 = failureText(api(422, 'Unprocessable'), 'page')
assert.deepEqual([p422.headline, p422.text, p422.next], ['Something went wrong', 'The request did not go through.', 'Please try again.'])
assert.equal(failureText(api(401, 'Unauthorized'), 'page').headline, 'You are not signed in for this action')
assert.equal(failureText(new TypeError('x'), 'page').text, 'The request did not go through.')
// fix 2: a failed part keeps the status advice
assert.equal(failureText(new PartError(2, 4, api(429, 'Too Many Requests'))).next, 'Wait a minute and try again.')
assert.equal(failureText(new PartError(2, 4, api(401, 'Unauthorized'))).next, 'Check your review token and try again.')
// fix 5: no dangling "reference below"
assert.equal(failureText(new Error('weird')).next, 'Please try again.')
assert.equal(failureText(api(500, 'Internal Server Error')).next, 'Please try again. If it keeps happening, send us the reference below.')

// stepLabel
assert.equal(stepLabel({ step: 'crosscheck', status: 'divergent', held_out_accuracy: 0.49 }), 'Second check: disagreed (first check right 49% when they disagreed)') // fix 3
assert.equal(stepLabel({ step: 'crosscheck', status: 'verified', held_out_accuracy: 0.9 }), 'Second check: agreed (first check right 90% of the time in tests when they agreed)')
assert.equal(stepLabel({ step: 'family_pick', pattern_id: 7 }), 'Largest family of this type used (wording not compared) (7)') // fix 4
assert.equal(stepLabel({ step: 'family_match', why: 'crosscheck_rejected' }), 'Stopped: the second check disagreed and the wording evidence was weak or missing')
assert.equal(stepLabel({ step: 'type_model', label: 'Cap On Liability', score: 0.9, ms: 41 }), 'Clause type model: Cap On Liability (score 0.9, 41 ms)')
assert.equal(stepLabel({ step: 'crosscheck', status: 'verified', held_out_accuracy: 0.894, ms: 812 }), 'Second check: agreed (first check right 89% of the time in tests when they agreed, 812 ms)')
assert.equal(stepLabel({ step: 'segment', result: 'abstain', why: 'too_short' }), 'Stopped: fewer than 6 words (a heading or number)')
const steps = [
  'segment', 'prefilter_floor', 'type_model', 'family_match', 'family_pick', 'keyword_match', 'gate_estimate',
  'gate_force_majeure', 'gate_typical', 'crosscheck', 'gate_weak_and_rejected',
].map((step) => ({ step, result: 'pass' }))
const whys = ['too_short', 'below_floor_any_type', 'no_family_of_type_at_floor', 'no_family_above_cut', 'no_estimate', 'force_majeure_guard', 'crosscheck_rejected', 'no_keyword', 'no_family_of_type']
  .map((why) => ({ step: 'family_match', result: 'abstain', why }))
const checks = ['verified', 'divergent', 'single_model'].flatMap((status) =>
  [undefined, 'spend_cap', 'rate_limit', 'no_answer', 'over_limit'].map((reason) => ({ step: 'crosscheck', status, reason })))
const seen = new Set<string>()
for (const s of [...steps, ...whys, ...checks, { step: 'gate_typical', unusual_wording: true }, { step: 'mystery_step' }, {} as never]) {
  const l = stepLabel(s)
  assert.ok(l.length > 0 && !/undefined|null|NaN/.test(l), `bad label: ${l}`)
  if (s.why) seen.add(l)
}
assert.equal(seen.size, whys.length) // every abstain reason reads differently
assert.equal(stepLabel({ step: 'mystery_step' }), 'mystery_step') // unknown step falls back to its raw name
assert.ok(stepLabel({ step: 'crosscheck', status: 'single_model', reason: 'spend_cap' }).includes('budget'))

// mergeAnalyses carries plain, trace and run ids
const pl = (t: string) => ({ headline: t, confidence: null, text: t, notice: null })
const cl = (position: number, t: string) => ({ position, heading: null, text: 't', matched: false, flag: { matched: false, plain: pl(t) }, plain: pl(t) })
const tr = (run_id: string, positions: number[]) => ({ run_id, clauses: positions.map((p) => ({ position: p, sha256: `h${run_id}${p}`, steps: [{ step: 'segment', n: p }], outcome: { flagged: false, abstain_reason: `a${p}` } })) })
const A = { total_clauses: 2, flagged_count: 0, abstained_count: 2, clauses: [cl(0, 'a0'), cl(1, 'a1')], trace: tr('runA', [0, 1]), plain_run: null }
const B = { total_clauses: 1, flagged_count: 1, abstained_count: 0, clauses: [cl(0, 'b0')], trace: tr('runB', [0]), plain_run: { headline: 'H', text: 'T', next: 'N' } }
const C = { total_clauses: 1, flagged_count: 0, abstained_count: 1, clauses: [cl(0, 'c0')], trace: tr('runC', [0]), plain_run: { headline: 'H2', text: 'T2', next: 'N2' } }
const m = mergeAnalyses([A, B, C] as never)
assert.deepEqual(m.clauses.map((c) => c.position), [0, 1, 2, 3])
assert.deepEqual(m.clauses.map((c) => c.plain?.text), ['a0', 'a1', 'b0', 'c0'])
assert.deepEqual(m.clauses.map((c) => c.flag.plain?.text), ['a0', 'a1', 'b0', 'c0'])
assert.deepEqual(m.clauses[1].trace, { run_id: 'runA', part: 1, sha256: 'hrunA1', steps: [{ step: 'segment', n: 1 }], outcome: { flagged: false, abstain_reason: 'a1' } })
assert.deepEqual(m.clauses[2].trace, { run_id: 'runB', part: 2, sha256: 'hrunB0', steps: [{ step: 'segment', n: 0 }], outcome: { flagged: false, abstain_reason: 'a0' } })
assert.equal(m.clauses[3].trace?.run_id, 'runC')
assert.deepEqual(m.run_ids, ['runA', 'runB', 'runC'])
assert.deepEqual(m.plain_run, { headline: 'H', text: 'T', next: 'N' }) // first non-null wins
// fix 6: the key-words banner wins over an earlier "fewer checks" one
const kw = (path: string, t: string) => ({ ...C, trace: { ...C.trace, path }, plain_run: { headline: t, text: t, next: t } })
assert.equal(mergeAnalyses([kw('embedding', 'fewer'), A, kw('keyword', 'kw')] as never).plain_run?.headline, 'kw')
assert.equal(mergeAnalyses([kw('embedding', 'fewer'), kw('memory_keyword', 'kw2')] as never).plain_run?.headline, 'kw2')
assert.equal(mergeAnalyses([kw('embedding', 'fewer'), kw('embedding', 'other')] as never).plain_run?.headline, 'fewer')
assert.equal(m.total_clauses, 4)
assert.equal(m.flagged_count, 1)
assert.equal(m.abstained_count, 3)
assert.equal(m.key_terms, undefined)
// without a trace (older API) a clause comes through exactly as before
const old = mergeAnalyses([{ total_clauses: 1, flagged_count: 0, abstained_count: 1, clauses: [cl(0, 'x')] }] as never)
assert.deepEqual(old.clauses[0], { ...cl(0, 'x') })
assert.deepEqual(old.run_ids, [])
assert.equal(old.plain_run, null)

// Reference coverage and the wording flag are separate, including fallback short-text checks.
const search = (coverage: RetrievalStatus['coverage'], result: RetrievalStatus['result'] = 'none', reasons: string[] = []): RetrievalStatus => ({ coverage, result, reasons })
const noHit = search('complete')
const partialHit = search('partial', 'found', ['reference_embeddings_missing'])
const skipped = search('not_checked', 'none', ['too_short'])
const unavailable = search('unavailable', 'none', ['reference_store_unavailable'])
const checked = (position: number, status: RetrievalStatus, flagged = false, reason?: string): AnalyzedClause => ({
  ...cl(position, 'fixture'), matched: flagged, retrieval_status: status,
  flag: { matched: flagged, retrieval_status: status },
  trace: { run_id: 'fixture', part: 1, steps: [], outcome: { flagged, abstain_reason: reason } },
})
const response = (clauses: AnalyzedClause[], spend?: SpendSnapshot): AnalyzeResponse => ({
  clauses, spend, total_clauses: clauses.length, flagged_count: clauses.filter((c) => c.matched).length,
  abstained_count: clauses.filter((c) => !c.matched).length,
})
const coverageFixture = mergeAnalyses([
  response([checked(0, noHit), checked(1, partialHit, true), checked(2, skipped, false, 'too_short')]),
  response([checked(0, unavailable), checked(1, skipped, false, 'no_keyword'), cl(2, 'legacy')]),
])
assert.deepEqual(summarizeChecks(coverageFixture.clauses), {
  checked: 4, flagged: 1, notChecked: 1, unknown: 1, worst: 'unavailable',
  references: { complete: 1, partial: 1, not_checked: 2, unavailable: 1, unknown: 1 },
})
assert.match(referenceSearchText(noHit), /No reviewed reference met/)
assert.match(referenceSearchText(partialHit), /Reviewed references are available.*Only part/)
assert.match(referenceSearchText(skipped), /did not run.*too short/)
assert.match(referenceSearchText(unavailable), /was unavailable/)
assert.match(referenceSearchText(undefined, true), /Reviewed references are available.*coverage is unknown/)
assert.doesNotMatch(referenceSearchText(), /No reviewed reference met/)
assert.match(stepLabel({ step: 'retrieval_status', ...partialHit }), /Only part/)

// One receipt per run, conservative completeness and no result with a failed part.
const receipt = (run_id: string, cost_usd: number, accounting_status: SpendSnapshot['accounting_status']): SpendSnapshot => ({
  run_id, cost_usd, calls: 0, by_model: [], accounting_status, cost_complete: accounting_status === 'complete',
})
const complete = receipt('a', 0.01, 'complete')
const pending = receipt('b', 0.02, 'pending')
const zero = receipt('zero', 0, 'complete')
const rejected = api(413, 'Payload Too Large', { spend: zero })
assert.equal(accountingText(failureAccounting(rejected)), 'Known provider cost at response time was $0.00.')
assert.deepEqual(failureAccounting(new PartError(1, 1, rejected)), { status: 'complete', knownCost: 0 })
assert.deepEqual(failureAccounting(new PartError(1, 1, api(413, 'Payload Too Large'))),
  { status: 'unavailable', knownCost: null })
assert.deepEqual(failureAccounting(new PartError(1, 1, api(413, 'Payload Too Large', {
  spend: receipt('unknown', 0, 'unknown'),
}))), { status: 'unknown', knownCost: 0 })
assert.equal(accountingText(failureAccounting(new PartError(1, 2, rejected))),
  'Provider cost accounting was incomplete or unknown at response time.')
assert.equal(accountingText(failureAccounting(new PartError(2, 2, api(503, 'Service Unavailable', { spend: complete })))),
  'Known provider cost at response time was at least $0.01. Provider cost accounting was incomplete or unknown at response time.')
const combined = mergeAnalyses([response([], complete), response([], pending), response([], complete)])
assert.deepEqual(combined.spend_runs, [complete, pending])
assert.deepEqual(combined.accounting, { status: 'pending', knownCost: 0.03 })
assert.match(accountingText(readAccounting(pending)), /at least \$0\.02.*still pending/)
assert.match(accountingText(readAccounting(receipt('zero', 0, 'complete'))), /response time was \$0\.00/)
assert.doesNotMatch(accountingText(readAccounting(receipt('pending-zero', 0, 'pending'))), /\$0\.00/)
assert.deepEqual(mergeAnalyses([response([], complete), response([])]).accounting, { status: 'unknown', knownCost: 0.01 })
assert.deepEqual(readAccounting({ ...complete, accounting_status: undefined }), { status: 'unknown', knownCost: 0.01 })
assert.deepEqual(readAccounting({ ...complete, cost_usd: NaN }), { status: 'unknown', knownCost: null })
assert.deepEqual(mergeAnalyses([response([], complete), response([], receipt('a', 0.02, 'unknown'))]).accounting,
  { status: 'unknown', knownCost: 0.02 })
const modelUnavailable = {
  ...response([], pending), trace: { run_id: 'b', outcome: 'model_unavailable', clauses: [] },
}
assert.throws(() => mergeAnalyses([modelUnavailable]), (error) => {
  assert.ok(error instanceof PartError)
  assert.deepEqual(failureAccounting(error), { status: 'pending', knownCost: 0.02 })
  return true
})
assert.throws(() => mergeAnalyses([response([], complete), modelUnavailable]), (error) => {
  assert.ok(error instanceof PartError)
  assert.deepEqual(failureAccounting(error), { status: 'unknown', knownCost: 0.02 })
  return true
})
console.log('plain self-check ok')
