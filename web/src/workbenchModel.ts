// Pure helpers for the Phase 4 workbench: findings prioritization, degraded-mode detection, run receipt formatting.
// No React, no fetch: every rule here is unit-testable in isolation.
import type { Health, ReviewResponse } from './api'

export type FindingKind = 'defect' | 'brief_conflict' | 'unusual_wording' | 'precedent'
export type FindingGroup = 'defects' | 'wording' | 'precedents'

export type Finding = {
  id: string
  kind: FindingKind
  group: FindingGroup
  title: string
  detail: string
  clausePosition: number | null
  // Absolute offsets into the reviewed document text; empty when the finding has no locatable span (e.g. a precedent).
  spans: { start: number; end: number }[]
  probability?: number | null
  meta?: string
  synthetic?: boolean
}

export type FindingsResult = {
  findings: Finding[]
  // Clauses the backend marked not actionable: no defects, no unusual wording, no precedents.
  cleanPositions: number[]
}

const isBriefConflict = (d: { reason?: string | null; reason_code?: string | null }): boolean =>
  /brief/i.test(d.reason_code ?? '') || /brief/i.test(d.reason ?? '')

// Prioritized findings rail: Defects & Brief Conflicts → Unusual Wordings → Verified Analogous Precedents.
export function buildFindings(review: ReviewResponse): FindingsResult {
  const findings: Finding[] = []
  const runTag = review.run_id ?? 'run'
  let n = 0

  for (const d of review.defects ?? []) {
    const pos = typeof d.clause_position === 'number' ? d.clause_position : null
    findings.push({
      id: `defect-${runTag}-${n++}`,
      kind: isBriefConflict(d) ? 'brief_conflict' : 'defect',
      group: 'defects',
      title: d.rule_id ? `Defect check: ${d.rule_id}` : 'Drafting defect',
      detail: d.reason ?? d.reason_code ?? 'A defect check found a problem in this clause.',
      clausePosition: pos,
      spans: (d.evidence ?? []).map((s) => ({ start: s.start, end: s.end })),
      probability: d.probability ?? null,
      meta: d.evidence_kind ? `evidence: ${d.evidence_kind}` : undefined,
    })
  }

  for (const c of review.clauses ?? []) {
    const wm = c.wording_match
    if (wm?.unusual_wording) {
      findings.push({
        id: `wording-${c.position}`,
        kind: 'unusual_wording',
        group: 'wording',
        title: `Unusual wording${wm.clause_type ? `: ${wm.clause_type}` : ''}`,
        detail: wm.explanation ?? 'This clause matches known wording less closely than usual; read it carefully.',
        clausePosition: c.position,
        spans: [{ start: c.start, end: c.end }],
        meta: wm.similarity != null ? `similarity ${wm.similarity.toFixed(2)}` : undefined,
        synthetic: Boolean(wm.synthetic_preview),
      })
    }
  }

  for (const c of review.clauses ?? []) {
    for (const p of c.precedents ?? []) {
      findings.push({
        id: `precedent-${c.position}-${p.case_key}`,
        kind: 'precedent',
        group: 'precedents',
        title: `Analogous precedent: ${p.case_name}`,
        detail: p.holding ?? p.relationship ?? 'A reviewed dispute involved similar wording.',
        clausePosition: c.position,
        // Precedents locate the reviewed reference clause, not a span in this draft; jump to the draft clause instead.
        spans: [{ start: c.start, end: c.end }],
        meta: p.similarity != null ? `similarity ${p.similarity.toFixed(2)}` : undefined,
      })
    }
  }

  const cleanPositions = (review.clauses ?? []).filter((c) => !c.actionable).map((c) => c.position)
  return { findings, cleanPositions }
}

export type Degraded = { degraded: boolean; reason: string }

// Zero silent lies: a missing hosted key, an unreachable backend, or an offline database all surface as an
// explicit degraded-mode pill, never as a normal result.
export function degradedStatus(health: Health | null, fetchFailed: boolean): Degraded {
  if (fetchFailed) return { degraded: true, reason: 'Backend unreachable — live review and corpus data are unavailable right now.' }
  if (!health) return { degraded: false, reason: '' }
  const missing: string[] = []
  if (health.providers && !health.providers.openrouter?.configured) missing.push('OpenRouter key')
  if (health.providers && !health.providers.typesafe?.configured) missing.push('TypeSafe (Jev) key')
  if (missing.length > 0) {
    return { degraded: true, reason: `Degraded mode — ${missing.join(' and ')} missing. Live model checks are unavailable; results may be incomplete.` }
  }
  if (health.db && health.db.connected === false) {
    return { degraded: true, reason: 'Degraded mode — database offline. Wording checks may fall back to the synthetic demo set.' }
  }
  return { degraded: false, reason: '' }
}

export type ReceiptInfo = {
  runId: string
  runtimeMode?: string
  models?: string
  costUsd?: number | null
  seconds?: number | null
}

export const fmtCost = (usd: number): string => {
  if (usd < 0.01) return `$${usd.toFixed(4).replace(/0+$/, '').replace(/\.$/, '')}`
  return `$${usd.toFixed(2)}`
}

// "Hosted API · Qwen3-4B + Jev + Cohere Rerank · $0.004 · 2.4s · Run #a1b2c3"
export function receiptLine(r: ReceiptInfo): string {
  const runtime = !r.runtimeMode || r.runtimeMode === 'hosted_api' ? 'Hosted API' : r.runtimeMode
  const models = r.models ?? 'hosted models'
  const cost = r.costUsd == null ? 'cost unknown' : fmtCost(r.costUsd)
  const secs = r.seconds == null ? '' : ` · ${r.seconds.toFixed(1)}s`
  const run = r.runId ? ` · Run #${r.runId.slice(0, 6)}` : ''
  return `${runtime} · ${models} · ${cost}${secs}${run}`
}

// Short model names for the receipt, derived from the live /health payload when available.
export function modelLine(health: Health | null): string {
  const parts: string[] = []
  const embed = health?.providers?.openrouter?.embed_model ?? ''
  parts.push(/embedding-4b/i.test(embed) ? 'Qwen3-4B' : embed ? 'Qwen3 embeddings' : 'Qwen3-4B')
  if (!health || health.providers?.typesafe?.configured !== false) parts.push('Jev')
  const rerank = health?.providers?.openrouter?.rerank_model ?? ''
  parts.push(/cohere/i.test(rerank) ? 'Cohere Rerank' : rerank ? 'Reranker' : 'Cohere Rerank')
  return parts.join(' + ')
}

/** Fail-closed companion to the synthetic notice: synthetic figures are a cross-contract pattern, never causation. */
export const PATTERN_NOT_CAUSE = 'The figures show a pattern across contracts, not that this clause causes disputes or losses.'
