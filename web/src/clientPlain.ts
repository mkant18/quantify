// Wording only the browser can own: progress, a failed call or part, and the labels of the "how we got here" list.
// The per-clause wording comes from the server (api/plain.py) and is never composed here. Pure, no DOM.
import type { AccountingStatus, AccountingSummary, PlainRun, RetrievalStatus, TraceStep } from './api'

export class PartError extends Error {
  part: number
  parts: number
  cause: unknown
  constructor(part: number, parts: number, cause: unknown) {
    super(cause instanceof Error ? cause.message : String(cause)) // keeps "401 Unauthorized" in String(e)
    this.name = 'PartError'
    this.part = part
    this.parts = parts
    this.cause = cause
  }
}

export function progressText(done: number, total: number): string {
  return total <= 1
    ? 'Checking your text. This usually takes a few seconds.'
    : `Checking your contract: ${done} of ${total} sections done. Long contracts take about a minute.`
}

export type Failure = { headline: string; text: string; next: string; reference: string | null }

type ErrLike = { status?: unknown; statusText?: unknown; runId?: unknown; detail?: unknown; plain?: Partial<PlainRun> }

// 'check' = the analyzer (text is checked); 'page' = Wording Explorer, Review queue, Firm Beta.
export function failureText(err: unknown, context: 'check' | 'page' = 'check'): Failure {
  let e = err as ErrLike | null
  let part: PartError | null = null
  if (err instanceof PartError) {
    if (err.parts > 1) part = err
    e = err.cause as ErrLike | null
  }
  const status = e && typeof e.status === 'number' ? e.status : null
  const statusLine = status != null ? `${status} ${typeof e?.statusText === 'string' ? e.statusText : ''}`.trim() : null
  const reference = (typeof e?.runId === 'string' && e.runId) || statusLine || null
  const sp = e?.plain && typeof e.plain === 'object' ? e.plain : null
  const statusNext =
    status === 401 || status === 403 ? 'Check your review token and try again.'
    : status === 413 || status === 422 ? 'Shorten the text or split it, then try again.'
    : status === 429 ? 'Wait a minute and try again.'
    : e instanceof TypeError ? 'Check your connection and try again.'
    : null
  const next = sp?.next || statusNext || 'Please try again.'

  if (part) {
    return {
      headline: 'We could not finish checking this contract',
      text: `We check a long contract in sections, and section ${part.part} of ${part.parts} could not be checked, so we stopped and show no results, because a partly checked contract could be mistaken for a full one.${sp?.text ? ` ${sp.text}` : ''}`,
      next,
      reference,
    }
  }
  if (sp?.headline && sp.text) return { headline: sp.headline, text: sp.text, next, reference }
  if (status === 401 || status === 403) {
    return { headline: 'You are not signed in for this action', text: 'The server refused the request.', next: 'Check your review token and try again.', reference }
  }
  if (context === 'page') {
    const d = typeof e?.detail === 'string' && e.detail ? e.detail : 'The request did not go through.'
    return { headline: 'Something went wrong', text: d, next: 'Please try again.', reference }
  }
  if (status === 413 || status === 422) {
    return { headline: 'This text could not be sent', text: 'It is empty or too long for one check.', next: 'Shorten the text or split it, then try again.', reference }
  }
  if (status === 429) return { headline: 'Too many requests', text: 'The service is busy.', next: 'Wait a minute and try again.', reference }
  if (e instanceof TypeError) {
    return { headline: 'We could not reach the service', text: 'Your text was not checked.', next: 'Check your connection and try again.', reference }
  }
  return {
    headline: 'Something went wrong',
    text: 'Your text was not checked.',
    next: reference ? 'Please try again. If it keeps happening, send us the reference below.' : 'Please try again.',
    reference,
  }
}

const num = (x: unknown): x is number => typeof x === 'number' && Number.isFinite(x)
const r2 = (x: number) => String(Number(x.toFixed(2)))

export function readRetrievalStatus(value: unknown): RetrievalStatus | undefined {
  if (!value || typeof value !== 'object' || !('result' in value) || !('coverage' in value)) return
  const { result, coverage } = value
  if (result !== 'found' && result !== 'none') return
  if (coverage !== 'complete' && coverage !== 'partial' && coverage !== 'not_checked' && coverage !== 'unavailable') return
  const reasons = 'reasons' in value && Array.isArray(value.reasons)
    ? value.reasons.filter((reason): reason is string => typeof reason === 'string') : []
  return { result, coverage, reasons }
}

const REFERENCE_REASON: Record<string, string> = {
  too_short: 'The text is too short.',
  spend_cap: 'The budget for paid checks was reached.',
  reference_store_unavailable: 'The reference collection was unavailable.',
  no_published_references: 'No published reference collection was available.',
  no_embedder: 'The wording comparison service was unavailable.',
  credit_out_402: 'The wording comparison service could not be used.',
  clause_type_unavailable: 'The clause type was unavailable.',
  local_qwen3_embedder_required: 'A required local wording model was unavailable.',
  reference_budget_exhausted: 'The reference search reached its request limit.',
  reference_embeddings_missing: 'Some stored references could not be compared.',
}

export function referenceSearchText(status?: RetrievalStatus, hasReferences = false, hasNote = false): string {
  const found = status?.result === 'found' || hasReferences
  const presence = found && !hasNote ? 'Reviewed references are available in the details. ' : ''
  const reason = status?.reasons.find((code) => Object.hasOwn(REFERENCE_REASON, code))
  const detail = reason ? ` ${REFERENCE_REASON[reason]}` : ''
  switch (status?.coverage) {
    case 'complete': return found ? presence.trim() : 'No reviewed reference met the acceptance rules for this collection.'
    case 'partial': return `${presence}Only part of the configured reference search ran.${detail}`
    case 'not_checked': return `${presence}The reference search did not run.${detail}`
    case 'unavailable': return `${presence}The reference search was unavailable.${detail}`
    default: return `${presence}Reference search coverage is unknown.`
  }
}

export const ACCOUNTING_ORDER: readonly AccountingStatus[] = ['complete', 'pending', 'unknown', 'unavailable']

export function readAccounting(spend: unknown): AccountingSummary {
  if (!spend || typeof spend !== 'object') return { status: 'unknown', knownCost: null }
  const knownCost = 'cost_usd' in spend && num(spend.cost_usd) && spend.cost_usd >= 0 ? spend.cost_usd : null
  const reported = 'accounting_status' in spend ? spend.accounting_status : undefined
  if (reported === 'pending' || reported === 'unavailable') return { status: reported, knownCost }
  const complete = reported === 'complete' && knownCost !== null && 'cost_complete' in spend && spend.cost_complete === true
  return { status: complete ? 'complete' : 'unknown', knownCost }
}

export function failureAccounting(err: unknown): AccountingSummary {
  const cause = err instanceof PartError ? err.cause : err
  if (!cause || typeof cause !== 'object' || !('spend' in cause) || cause.spend == null) {
    return { status: 'unavailable', knownCost: null }
  }
  const summary = readAccounting(cause.spend)
  if (err instanceof PartError && err.parts > 1) {
    return { status: 'unknown', knownCost: summary.knownCost }
  }
  return summary
}

export function accountingText({ status, knownCost }: AccountingSummary): string {
  const charge = knownCost === null ? null : knownCost.toLocaleString('en-US', {
    style: 'currency', currency: 'USD', minimumFractionDigits: 2, maximumFractionDigits: 20,
    roundingMode: status === 'complete' ? 'halfExpand' : 'floor',
  })
  if (status === 'complete' && charge !== null) return `Known provider cost at response time was ${charge}.`
  const lowerBound = charge !== null && knownCost !== null && knownCost > 0
    ? `Known provider cost at response time was at least ${charge}. ` : ''
  if (status === 'unavailable') return `${lowerBound}Provider cost accounting was unavailable at response time.`
  if (status === 'pending') return `${lowerBound}Provider cost accounting was still pending at response time.`
  return `${lowerBound}Provider cost accounting was incomplete or unknown at response time.`
}

const WHY: Record<string, string> = {
  too_short: 'fewer than 6 words (a heading or number)',
  below_floor_any_type: 'too unlike every clause type we track',
  no_family_of_type_at_floor: 'no wording family of this type was close enough',
  no_family_above_cut: 'no wording family was similar enough',
  no_estimate: 'no risk estimate exists for this wording family',
  force_majeure_guard: 'reads as a force majeure clause, which we do not flag',
  crosscheck_rejected: 'the second check disagreed and the wording evidence was weak or missing',
  no_keyword: 'no key words matched',
  no_family_of_type: 'we hold no wording family of this type',
}
const REASON: Record<string, string> = {
  spend_cap: 'monthly budget used up',
  rate_limit: 'service busy',
  no_answer: 'no answer',
  over_limit: 'over the per-run limit',
}
const word = (m: Record<string, string>, k: unknown) => (typeof k === 'string' ? (m[k] ?? k) : '')

// Detail-layer label: technical names and numbers are allowed here. Built only from the step's codes.
export function stepLabel(step: TraceStep): string {
  const s = (step ?? {}) as TraceStep & Record<string, unknown>
  const name = typeof s.step === 'string' && s.step ? s.step : 'unknown step'
  if (name === 'retrieval_status') {
    const status = readRetrievalStatus(s)
    if (status?.coverage === 'complete' && status.result === 'found') return 'Reviewed references found in the configured collection'
    return referenceSearchText(status)
  }
  const bits: string[] = []
  if (num(s.similarity)) bits.push(`similarity ${r2(s.similarity)}`)
  if (num(s.score)) bits.push(`score ${r2(s.score)}`)
  if (num(s.margin)) bits.push(`margin ${r2(s.margin)}`)
  if (name === 'crosscheck' && num(s.held_out_accuracy)) {
    const pct = Math.round(s.held_out_accuracy * 100)
    bits.push(s.status === 'divergent' ? `first check right ${pct}% when they disagreed` : s.status === 'verified' ? `first check right ${pct}% of the time in tests when they agreed` : `right ${pct}% of the time in tests`)
  }
  if (num(s.ms)) bits.push(`${Math.round(s.ms)} ms`)
  const tail = bits.length ? ` (${bits.join(', ')})` : ''

  if (typeof s.why === 'string' && s.why) return `Stopped: ${word(WHY, s.why)}${tail}`

  const lbl = typeof s.label === 'string' ? s.label : typeof s.clause_type === 'string' ? s.clause_type : ''
  let head: string
  switch (name) {
    case 'segment': head = 'Split out as a clause'; break
    case 'prefilter_floor': head = 'Quick screen: close enough to a known clause type'; break
    case 'type_model': head = `Clause type model${lbl ? `: ${lbl}` : ''}`; break
    case 'family_match': head = 'Wording comparison: closest known family'; break
    case 'family_pick': head = `Largest family of this type used (wording not compared)${s.pattern_id != null ? ` (${String(s.pattern_id)})` : ''}`; break
    case 'keyword_match': head = `Key-word match${lbl ? `: ${lbl}` : ''}`; break
    case 'gate_estimate': head = 'Risk estimate found'; break
    case 'gate_force_majeure': head = 'Force majeure check: passed'; break
    case 'gate_typical': head = s.unusual_wording ? 'Wording check: unusual wording' : 'Wording check: typical wording'; break
    case 'gate_weak_and_rejected': head = 'Final check: kept'; break
    case 'crosscheck': {
      const why = s.reason ? `, ${word(REASON, s.reason)}` : ''
      head =
        s.status === 'verified' ? 'Second check: agreed'
        : s.status === 'divergent' ? 'Second check: disagreed'
        : s.status === 'single_model' ? `Second check: not completed${why}`
        : `Second check${typeof s.status === 'string' ? `: ${s.status}` : ''}`
      break
    }
    default: head = name
  }
  return `${head}${tail}`
}
