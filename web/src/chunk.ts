import type { AccountingSummary, AnalyzedClause, AnalyzeResponse, RetrievalStatus, SpendSnapshot } from './api'
import { ACCOUNTING_ORDER, PartError, readAccounting, readRetrievalStatus } from './clientPlain.ts'

// The hosted API has about one CPU per call, so a long contract is sent in parts that run on separate instances at once.
// Parts break only at a line that starts a numbered section, so a clause is never cut, unless one section alone is too long.
const HEADING = /^\s*(?:\d+(?:\.\d+)*[.)]|section\s+\d|article\s+[\dIVX])/i

export function chunkContract(text: string, size = 12000): string[] {
  const parts: string[] = []
  let cur: string[] = []
  let len = 0
  for (const line of text.split('\n')) {
    const startsSection = HEADING.test(line)
    if (len > 0 && ((startsSection && len + line.length > size) || len + line.length > size * 2)) {
      parts.push(cur.join('\n'))
      cur = []
      len = 0
    }
    cur.push(line)
    len += line.length + 1
  }
  if (cur.join('').trim()) parts.push(cur.join('\n'))
  return parts
}

export type ReferenceCoverage = RetrievalStatus['coverage'] | 'unknown'
const WORST_FIRST: readonly ReferenceCoverage[] = ['unavailable', 'not_checked', 'unknown', 'partial', 'complete']

export function summarizeChecks(clauses: AnalyzedClause[]) {
  const references: Record<ReferenceCoverage, number> = { complete: 0, partial: 0, not_checked: 0, unavailable: 0, unknown: 0 }
  let checked = 0
  let flagged = 0
  let notChecked = 0
  let unknown = 0
  for (const clause of clauses) {
    const status = readRetrievalStatus(clause.retrieval_status ?? clause.flag.retrieval_status ?? clause.flag.plain?.retrieval_status)
    references[status?.coverage ?? 'unknown'] += 1
    const outcome = clause.trace?.outcome
    if (outcome?.abstain_reason === 'too_short' || (clause.plain ?? clause.flag.plain)?.headline === 'Not checked') {
      notChecked += 1
    } else if (clause.matched || typeof outcome?.flagged === 'boolean') {
      checked += 1
      if (clause.matched) flagged += 1
    } else {
      unknown += 1
    }
  }
  const worst = WORST_FIRST.find((coverage) => references[coverage] > 0)
  return { checked, flagged, notChecked, unknown, references, worst }
}

function mergeAccounting(parts: AnalyzeResponse[]): { spend_runs: SpendSnapshot[]; accounting: AccountingSummary } {
  const runs = new Map<string, SpendSnapshot>()
  let status: AccountingSummary['status'] = parts.length ? 'complete' : 'unknown'
  for (const part of parts) {
    const spend = part.spend
    const received = readAccounting(spend)
    const runId = spend?.run_id
    const state = typeof runId === 'string' && runId ? received.status : 'unknown'
    if (ACCOUNTING_ORDER.indexOf(state) > ACCOUNTING_ORDER.indexOf(status)) status = state
    if (!spend || typeof runId !== 'string' || !runId) continue
    const saved = readAccounting(runs.get(runId))
    // A duplicate delivery must not add a second charge. Preserve the highest known amount if snapshots differ.
    if (!runs.has(runId) || (received.knownCost ?? -1) > (saved.knownCost ?? -1)
      || (received.knownCost === saved.knownCost && ACCOUNTING_ORDER.indexOf(received.status) > ACCOUNTING_ORDER.indexOf(saved.status))) {
      runs.set(runId, spend)
    }
  }
  let knownCost: number | null = null
  for (const spend of runs.values()) {
    const cost = readAccounting(spend).knownCost
    if (cost !== null) knownCost = (knownCost ?? 0) + cost
  }
  return { spend_runs: [...runs.values()], accounting: { status, knownCost } }
}

export function mergeAnalyses(rs: AnalyzeResponse[]): AnalyzeResponse {
  const failed = rs.findIndex((r) => r.trace?.outcome === 'error' || r.trace?.outcome === 'model_unavailable')
  if (failed !== -1) {
    const part = rs[failed]
    throw new PartError(failed + 1, rs.length, { plain: part.plain_run, runId: part.trace?.run_id, spend: part.spend })
  }
  const clauses = rs.flatMap((r, k) => {
    const offset = rs.slice(0, k).reduce((n, x) => n + x.total_clauses, 0)
    const t = r.trace?.clauses ?? []
    return r.clauses.map((c) => {
      const own = t.find((x) => x.position === c.position) // match by position inside the part, before the offset
      return {
        ...c,
        position: c.position + offset,
        ...(r.trace && own ? { trace: { run_id: r.trace.run_id, part: k + 1, sha256: own.sha256, steps: own.steps, outcome: own.outcome } } : {}),
      }
    })
  })
  const terms = rs.map((r) => r.key_terms).filter((t) => t !== undefined)
  const uniq = <T,>(xs: T[], key: (x: T) => string) => [...new Map(xs.map((x) => [key(x), x])).values()]
  return {
    total_clauses: clauses.length,
    flagged_count: rs.reduce((n, r) => n + r.flagged_count, 0),
    abstained_count: rs.reduce((n, r) => n + r.abstained_count, 0),
    clauses,
    run_ids: rs.flatMap((r) => (r.trace?.run_id ? [r.trace.run_id] : [])),
    ...mergeAccounting(rs),
    // A keyword-only part provides the least evidence for the wording check.
    plain_run: (rs.find((r) => r.plain_run && (
      r.trace?.path === 'keyword' || r.trace?.path === 'memory_keyword' ||
      r.trace?.fallback_reason === 'no_type_model' || r.trace?.fallback_reason === 'no_estimates'
    )) ?? rs.find((r) => r.plain_run))?.plain_run ?? null,
    key_terms: terms.length
      ? {
          ok: terms.some((t) => t.ok),
          backend: terms[0].backend,
          parties: uniq(terms.flatMap((t) => t.parties), (p) => p),
          dates: uniq(terms.flatMap((t) => t.dates), (d) => d.value),
          amounts: uniq(terms.flatMap((t) => t.amounts), (a) => a.value),
        }
      : undefined,
  }
}

// Runs `call` over parts with at most `limit` in flight; results in part order. `call` also gets the 0-based part index.
export async function runParts<T>(parts: string[], call: (part: string, index: number) => Promise<T>, onDone?: (done: number) => void, limit = 4): Promise<T[]> {
  const results: T[] = new Array(parts.length)
  let next = 0
  let done = 0
  let failed = false // in-flight calls finish, but no worker starts another part
  const worker = async () => {
    while (!failed && next < parts.length) {
      const i = next++
      try {
        results[i] = await call(parts[i], i)
      } catch (e) {
        failed = true
        throw e
      }
      if (!failed) onDone?.(++done)
    }
  }
  await Promise.all(Array.from({ length: Math.min(limit, parts.length) }, worker))
  return results
}
