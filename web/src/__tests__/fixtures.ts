// Shared fixtures for the Phase 4 workbench tests: a small document, clause offsets that address it
// exactly (as the backend guarantees), and a complete ReviewResponse builder.
import type { ReviewClause, ReviewResponse, StageEvent } from '../api'

export const LINES = [
  "1. Limitation of Liability. Vendor's aggregate liability shall not exceed the fees paid in the twelve (12) months preceding the claim.",
  '2. Indemnification. Vendor shall indemnify Customer against third-party claims arising from the Services.',
  '3. Cafeteria Hours. The cafeteria serves lunch from noon until two o’clock on weekdays.',
]

export const DOC = LINES.join('\n')

const lineStart = (position: number) => LINES.slice(0, position).reduce((n, l) => n + l.length + 1, 0)

export function makeClause(position: number, extra: Partial<ReviewClause> = {}): ReviewClause {
  const line = LINES[position] ?? ''
  const start = lineStart(position)
  return {
    clause_id: `clause-${position}`,
    position,
    heading: null,
    section_number: String(position + 1),
    start,
    end: start + line.length,
    text: line,
    defects: [],
    wording_match: null,
    precedents: [],
    retrieval_status: { result: 'found', coverage: 'complete', reasons: [] },
    actionable: false,
    ...extra,
  }
}

// A defect evidence span inside clause 0, addressed exactly as the backend does (absolute offsets).
export const DEFECT_SPAN = (() => {
  const line = LINES[0]
  const start = lineStart(0) + line.indexOf('shall not exceed the fees paid')
  return { start, end: start + 'shall not exceed the fees paid'.length, text: 'shall not exceed the fees paid' }
})()

export function makeReview(overrides: { clauseCount?: number; actionableCount?: number; noWording?: boolean } = {}): ReviewResponse {
  const clauseCount = overrides.clauseCount ?? 3
  const clauses: ReviewClause[] = []
  for (let i = 0; i < clauseCount; i++) {
    // The fixture document only has three lines; extra clauses reuse the last line's shape with unique offsets.
    if (i < LINES.length) {
      clauses.push(makeClause(i))
    } else {
      const start = lineStart(LINES.length - 1) + LINES[LINES.length - 1].length + 1 + (i - LINES.length) * 40
      clauses.push({
        ...makeClause(i),
        start,
        end: start + 30,
        text: `${i + 1}. Extra clause number ${i}.`,
      })
    }
  }
  if (overrides.actionableCount) {
    for (let i = 0; i < overrides.actionableCount && i < clauses.length; i++) {
      clauses[i] = { ...clauses[i], actionable: true }
    }
  }
  const defect = {
    rule_id: 'cap_missing_carveout',
    status: 'present',
    probability: 0.82,
    reason: 'The liability cap is missing the customary mutual carve-outs.',
    reason_code: 'cap_missing_carveout',
    evidence_kind: 'clause',
    authority_ids: [],
    evidence: [DEFECT_SPAN],
    clause_position: 0,
    clause_id: 'clause-0',
  }
  clauses[0] = { ...clauses[0], actionable: true, defects: [defect] }
  if (clauseCount > 2 && !overrides.noWording) {
    clauses[2] = {
      ...clauses[2],
      actionable: true,
      wording_match: {
        clause_type: 'Cafeteria',
        pattern_id: 99,
        pattern_label: 'Unusual family',
        similarity: 0.31,
        unusual_wording: true,
        explanation: 'This clause matches known wording less closely than usual.',
        synthetic_risk_omitted: true,
      },
    }
  }
  return {
    schema_version: 1,
    runtime_mode: 'hosted_api',
    roadmap: { local_only_edition: 'planned', word_addin: 'planned' },
    context: { filename: null, client_side: 'buyer', jurisdiction: 'NY' },
    summary: {
      clause_count: clauses.length,
      checked_clause_count: clauses.length,
      wording_match_count: clauseCount > 2 ? 1 : 0,
      unusual_wording_count: clauseCount > 2 ? 1 : 0,
      precedent_count: 0,
      defect_count: 1,
      actionable_clause_count: overrides.actionableCount ?? 2,
      defects_checked: true,
    },
    clauses,
    defects: [defect],
    defect_status: { status: 'completed', backend: 'jev', counts: { present: 1 } },
    key_terms: { ok: false, backend: null, parties: [], dates: [], amounts: [] },
    definitions: [],
    warnings: [],
    run_id: 'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
    spend: { run_id: 'a1b2c3', cost_usd: 0.004, calls: 3, by_model: [] },
    trace: { run_id: 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', ms_total: 2400, clauses: [], run_steps: [] },
    plain_run: null,
  }
}

export const HEALTHY_HEALTH = {
  status: 'ok',
  repo: 'postgres',
  write_gated: false,
  embeddings: 'hosted',
  runtime_mode: 'hosted_api',
  roadmap: { local_only_edition: 'planned', word_addin: 'planned' },
  providers: {
    openrouter: { configured: true, embed_model: 'qwen/qwen3-embedding-4b', rerank_model: 'cohere/rerank-5-fast' },
    typesafe: { configured: true, model: 'jev-1.14.0' },
  },
  db: { connected: true },
  spend: { monthly_status: 'ok', monthly_remaining_usd: 4.2 },
}

export const DEGRADED_HEALTH = {
  ...HEALTHY_HEALTH,
  providers: {
    openrouter: { configured: false, embed_model: 'qwen/qwen3-embedding-4b', rerank_model: 'cohere/rerank-5-fast' },
    typesafe: { configured: false, model: 'jev-1.14.0' },
  },
}

export function sseFrames(review: ReviewResponse): string[] {
  const frame = (event: string, data: unknown) => `event: ${event}\ndata: ${JSON.stringify(data)}\n\n`
  const stages: StageEvent[] = [
    { stage: 'parse', status: 'started', elapsed_ms: 0, warnings: [] },
    { stage: 'parse', status: 'completed', elapsed_ms: 120, clauses_done: review.summary.clause_count, clauses_total: review.summary.clause_count, warnings: [] },
    { stage: 'wording_match', status: 'completed', elapsed_ms: 900, active_model: 'qwen/qwen3-embedding-4b', warnings: [] },
    { stage: 'defects', status: 'completed', elapsed_ms: 1800, active_model: 'jev-1.14.0', warnings: [] },
    { stage: 'precedents', status: 'completed', elapsed_ms: 2400, active_model: 'cohere/rerank-5-fast', warnings: [] },
  ]
  return [
    ...stages.map((s) => frame('stage', s)),
    frame('complete', review),
  ]
}

// A fetch stand-in: streamReview only touches r.ok, r.status, r.statusText and r.body.getReader().
export function sseResponse(frames: string[]): Response {
  const encoder = new TextEncoder()
  let i = 0
  return {
    ok: true,
    status: 200,
    statusText: 'OK',
    body: {
      getReader() {
        return {
          read: async () =>
            i < frames.length
              ? { done: false, value: encoder.encode(frames[i++]) }
              : { done: true, value: undefined },
        }
      },
    },
  } as unknown as Response
}
