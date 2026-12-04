// Wording only the browser can own: progress, a failed call or part, and the labels of the "how we got here" list.
// The per-clause wording comes from the server (api/plain.py) and is never composed here. Pure, no DOM.
import type { PlainRun, TraceStep } from './api'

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
