export const API = import.meta.env.VITE_API_URL ?? (import.meta.env.DEV ? 'http://localhost:8000' : '/api')

const REVIEW_TOKEN_KEY = 'quantify_review_token'

export function getReviewToken(): string {
  try {
    return sessionStorage.getItem(REVIEW_TOKEN_KEY) ?? ''
  } catch {
    return ''
  }
}

export function setReviewToken(token: string): void {
  try {
    if (token) sessionStorage.setItem(REVIEW_TOKEN_KEY, token)
    else sessionStorage.removeItem(REVIEW_TOKEN_KEY)
  } catch {
    // ignore storage errors
  }
}

export type AlternativePattern = {
  pattern_id: number | string
  label: string
  member_count: number
  rate_per_contract_year: number
  rate_interval_90: number[]
  severity_median: number | null
}

// Written by the server (api/plain.py); the browser shows it as given.
export type Plain = { headline: string; confidence: string | null; text: string; notice: string | null; precedent_note?: string | null; retrieval_status?: RetrievalStatus }
export type PlainRun = { headline: string; text: string; next?: string | null }

export type RetrievalStatus = {
  result: 'found' | 'none'
  coverage: 'complete' | 'partial' | 'not_checked' | 'unavailable'
  reasons: string[]
}

export type AccountingStatus = 'complete' | 'pending' | 'unknown' | 'unavailable'
export type SpendSnapshot = {
  run_id: string
  cost_usd: number
  calls: number
  by_model: {
    provider: string
    model: string
    calls: number
    input_tokens: number
    output_tokens: number
    cost_usd: number
    cost_basis: 'reported' | 'list_price' | 'partial' | 'unpriced'
  }[]
  cost_complete?: boolean
  accounting_status?: AccountingStatus
  attempts?: number
  pending_attempts?: number
  unknown_attempts?: number
  pending_stages?: string[]
  unknown_stages?: string[]
}

export type AccountingSummary = { status: AccountingStatus; knownCost: number | null }

export type TraceStep = { step: string; result?: string; why?: string; ms?: number; [k: string]: unknown }
export type TraceOutcome = {
  flagged?: boolean
  method?: string | null
  clause_type?: string | null
  pattern_id?: number | string | null
  unusual_wording?: boolean
  synthetic_outcomes?: boolean
  abstain_reason?: string | null
}
export type TraceClause = {
  position: number
  start?: number
  end?: number
  chars?: number
  words?: number
  sha256?: string
  steps: TraceStep[]
  outcome: TraceOutcome
}
export type Trace = {
  schema?: number
  run_id: string
  route?: string
  outcome?: string
  error?: { class: string; stage: string; cause_class: string | null; status: number | null } | null
  path?: string | null
  fallback_reason?: string | null
  contract?: { id: string | null; part: number | null; parts: number | null }
  ms_total?: number
  run_steps?: TraceStep[]
  clauses: TraceClause[]
  [k: string]: unknown
}
// Attached by mergeAnalyses: the part's run id plus this clause's own trace entry.
export type ClauseTrace = { run_id: string; part: number; sha256?: string; steps: TraceStep[]; outcome: TraceOutcome }

export type PrecedentMatch = {
  case_key: string
  case_name: string
  court?: string | null
  docket?: string | null
  decision_date?: string | null
  clause_type: string
  similarity: number
  retrieval_basis?: 'clause_embedding' | 'reviewed_mechanism_embedding'
    | 'reviewed_reference_fields' | 'reviewed_reference_cross_encoder' | 'reviewed_reference_grounded'
    | 'reviewed_reference_span_relation' | 'reviewed_reference_grounded_constrained'
  reranker_logit?: number
  reranker_evidence_gap?: number
  reranker_margin?: number
  relationship: string
  different_agreement: boolean
  similarity_basis?: string | null
  material_differences?: string | null
  holding?: string | null
  sources?: { url: string; title?: string; kind?: string }[]
  limitations?: string[] | string | null
  reference_clause?: { clause_id: number | string; text: string } | null
  comparison_scope?: 'reviewed_reference_clause' | string
  draft_analysis?: boolean
}

export type Score = {
  plain?: Plain
  plain_run?: PlainRun | null
  trace?: Trace
  matched: boolean
  message?: string
  pattern_id?: string | number
  clause_type?: string
  pattern_label?: string
  similarity?: number
  matching_method?: 'keyword' | 'embedding' | 'type_only'
  margin?: number | null
  exemplar?: string | null
  explanation?: string
  model_run?: string
  rate?: { per_contract_year: number; interval_90: number[]; interval_95: number[] }
  severity?: { median: number | null; interval_90: number[] | null }
  caveats?: string[]
  covariates_adjusted?: string[]
  sources?: { disputes: number; contracts: number }
  alternatives?: AlternativePattern[]
  encoder_classification?: { label: string; score: number; backend: string }
  verification?: { status: 'verified' | 'divergent' | 'single_model'; summary: string; votes?: Record<string, string>; held_out_accuracy?: number } | null
  unusual_wording?: boolean
  precedents?: PrecedentMatch[]
  retrieval_status?: RetrievalStatus
  spend?: SpendSnapshot
}

export type SpecialistClassification = {
  model: string
  ok: boolean
  label?: string
  score?: number
  confidence?: number
  seconds?: number
  error?: string
}

export type SpecialistExtraction = {
  backend: string
  ok: boolean
  parties?: string[]
  parties_verbatim?: boolean[]
  dates?: { value: string; kind: string | null; verbatim: boolean }[]
  amounts?: { value: string; context: string; in_source: boolean }[]
  outcome?: string | null
  valid_json?: boolean
  seconds?: number
  error?: string
}

export type SpecialistsResponse = {
  classifications: SpecialistClassification[]
  extractions: SpecialistExtraction[]
  consensus?: {
    top_label: string | null
    agreement_count: number
    active_models: number
    total_models: number
    amounts_verified: number
    amounts_total: number
    dates_verified: number
    dates_total: number
  }
  note?: string
  spend?: SpendSnapshot
}

export type AnalyzedClause = {
  position: number
  heading: string | null
  text: string
  matched: boolean
  flag: Score
  retrieval_status?: RetrievalStatus
  plain?: Plain
  trace?: ClauseTrace
}

export type AnalyzeResponse = {
  plain_run?: PlainRun | null
  trace?: Trace
  run_ids?: string[]
  spend?: SpendSnapshot
  spend_runs?: SpendSnapshot[]
  accounting?: AccountingSummary
  total_clauses: number
  flagged_count: number
  abstained_count: number
  clauses: AnalyzedClause[]
  key_terms?: {
    ok: boolean
    backend: string
    parties: string[]
    dates: { value: string; kind?: string | null }[]
    amounts: { value: string; context?: string }[]
  }
}

export type PatternSummary = {
  pattern_id: number | string
  label: string
  clause_type: string
  member_count: number
  exemplar?: string | null
  model_run?: string | null
  rate: { per_contract_year: number; interval_90: number[]; interval_95: number[] }
  severity: { median: number | null; interval_90: number[] | null }
  sources: { disputes: number; contracts: number }
  caveats: string[]
}

export type PatternMember = {
  clause_id: number
  contract_title: string
  external_id: string
  governing_law: string | null
  heading: string | null
  text: string
  similarity: number
}

export type PatternDetail = {
  pattern: PatternSummary
  members: PatternMember[]
  alternatives: PatternSummary[]
}

export type ReviewItem = {
  id: number
  dispute: string
  forum?: string | null
  role: string
  status?: string
  confidence: number | null
  clause_text: string | null
  evidence_text: string | null
  decision_excerpt?: string | null
  severity_band?: string | null
  severity_confidence?: number | null
  severity_model?: string | null
  severity_uncertain?: boolean
  contract_title?: string | null
  clause_type?: string | null
  created_by?: string | null
  pattern_id?: number | string | null
  pattern_label?: string | null
}

export const MODEL_GUIDE: { id: string; name: string; kind: string; job: string; details: string }[] = [
  {
    id: 'qwen3-embed',
    name: 'Qwen3-Embedding-0.6B',
    kind: 'Local Embedding',
    job: 'Matches your draft clause to known CUAD wording families',
    details: 'Retrieves a wording family within the classifier-selected clause type. Local matching abstains below 0.40 similarity and marks results below 0.60 as unusual. Without the classifier, retrieval requires 0.60. The hosted demo uses keywords when no embedding worker is configured.',
  },
  {
    id: 'legal-bert-cuad',
    name: 'legal-bert-base-cuad',
    kind: 'Local Fine-Tuned Encoder',
    job: 'Selects the clause type before family retrieval',
    details: 'A Legal-BERT encoder fine-tuned on CUAD clauses. It selects from all CUAD types; types without indexed families abstain. Its output guides retrieval and is not independent verification of that retrieval.',
  },
  {
    id: 'roberta-cuad',
    name: 'roberta-large-cuad',
    kind: 'Local Fine-Tuned Encoder',
    job: 'High-capacity CUAD clause-type classification',
    details: 'A larger RoBERTa-Large model fine-tuned on CUAD clauses. Cross-checks Legal-BERT and the embedding matcher on ambiguous or multi-part clauses.',
  },
  {
    id: 'jev',
    name: 'Jev (jev-1.14.0)',
    kind: 'TypeSafe API',
    job: 'Typed legal classification, dispute linking & severity banding',
    details: 'TypeSafe structured legal model that classifies clauses, proposes links between ASBCA/court disputes and contract clauses, and estimates dollar severity bands.',
  },
  {
    id: 'scaledown',
    name: 'ScaleDown Classify & Extract',
    kind: 'OpenRouter API',
    job: 'Hosted typed classification & verbatim fact extraction',
    details: 'Classifies clause types and extracts verbatim parties, dates, and dollar amounts from text—verifying every extracted amount actually appears in the source.',
  },
  {
    id: 'laya',
    name: 'Laya (laya-typed-decisions)',
    kind: 'Local Fallback',
    job: 'Zero-egress typed-decision classification',
    details: 'Runs locally without external API calls when a firm requires 100% on-premises inference for typed decisions.',
  },
  {
    id: 'gliner2',
    name: 'GLiNER2 (fastino/gliner2-base-v1)',
    kind: 'Local Extractor',
    job: 'Zero-egress entity extraction (parties, dates, amounts)',
    details: 'Extracts structured entities locally from clauses and dispute opinions without sending text to any external LLM.',
  },
  {
    id: 'pymc',
    name: 'PyMC Hierarchical Model',
    kind: 'Local Bayesian Stats',
    job: 'Computes dispute rates & dollar intervals with uncertainty',
    details: 'Fits hierarchical Bayesian estimates (currently on synthetic outcomes) with 90% and 95% credible intervals so rare wording families shrink toward their clause-type baseline.',
  },
]

export type ReviewSummary = Record<'proposed' | 'approved' | 'rejected' | 'edited', number>

export type Overview = {
  repo: string
  embed_model: string
  pattern_version: number
  min_similarity: number
  counts: {
    contracts: number
    clauses: number
    patterns: number
    disputes: number
    attributions_total: number
    attributions_by_status: Record<string, number>
    severity_scored: number
  }
  clause_types: { clause_type: string; pattern_count: number; clause_count: number }[]
  dispute_forums: { forum: string; count: number }[]
  models?: { id: string; name: string; role: string; kind: string; status: string }[]
}

export const pct = (x: number) => `${(x * 100).toFixed(1)}%`
export const usd = (x: number) => `$${Math.round(x).toLocaleString()}`

export async function callApi<T>(path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  const tok = getReviewToken()
  if (tok && path.startsWith('/review/')) {
    headers['X-Review-Token'] = tok
  }
  const r = await fetch(API + path, {
    method: body === undefined ? 'GET' : 'POST',
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (!r.ok) {
    let body: { detail?: unknown; run_id?: unknown; plain?: unknown; spend?: unknown } = {}
    try {
      const j = await r.json()
      if (j && typeof j === 'object') body = j
    } catch {
      // non-JSON body: keep the status line only
    }
    throw new ApiError(r.status, r.statusText, {
      detail: typeof body.detail === 'string' ? body.detail : undefined,
      plain: body.plain && typeof body.plain === 'object' ? (body.plain as PlainRun) : undefined,
      runId: typeof body.run_id === 'string' ? body.run_id : undefined,
      spend: body.spend,
    })
  }
  return r.json()
}

export class ApiError extends Error {
  status: number
  statusText: string
  detail?: string
  plain?: PlainRun
  runId?: string
  spend?: unknown
  constructor(status: number, statusText: string, extra: { detail?: string; plain?: PlainRun; runId?: string; spend?: unknown } = {}) {
    super(`${status} ${statusText}`) // same text as before, so "401" checks still hold
    this.name = 'ApiError'
    this.status = status
    this.statusText = statusText
    Object.assign(this, extra)
  }
}

export const CLAUSE_PRESETS: { label: string; text: string }[] = [
  {
    label: 'Cap on Liability',
    text: "Each party's total liability under this Agreement shall not exceed the fees paid in the twelve months preceding the claim.",
  },
  {
    label: 'Uncapped Liability',
    text: 'Nothing in this Agreement shall limit or exclude either party’s liability for indemnification obligations, breach of confidentiality, gross negligence, or willful misconduct.',
  },
  {
    label: 'Termination for Convenience',
    text: 'Customer may terminate this Agreement at any time for convenience and without cause upon thirty (30) days prior written notice to Vendor.',
  },
  {
    label: 'Non-Compete',
    text: 'During the term of this Agreement and for a period of two (2) years thereafter, Seller shall not directly or indirectly engage in any business that competes with the Products within North America.',
  },
  {
    label: 'Unrelated Clause (Abstains)',
    text: 'The cafeteria serves lunch from noon until two o’clock on weekdays.',
  },
]

export const SAMPLE_US_CONTRACT = `1. Scope of Services. Vendor shall provide enterprise cloud analytics software and related implementation services to Customer as set forth in each Order Form.
2. Limitation of Liability. IN NO EVENT SHALL EITHER PARTY BE LIABLE FOR ANY INDIRECT, INCIDENTAL, SPECIAL, OR CONSEQUENTIAL DAMAGES, AND VENDOR'S AGGREGATE LIABILITY UNDER THIS AGREEMENT SHALL NOT EXCEED THE FEES PAID BY CUSTOMER IN THE TWELVE (12) MONTHS PRECEDING THE CLAIM.
3. Indemnification Carve-Out. Nothing in Section 2 shall limit or cap Vendor's liability for third-party intellectual property indemnification, breach of confidentiality, or gross negligence.
4. Termination for Convenience. Customer may terminate this Agreement or any Order Form at any time without cause upon thirty (30) days' prior written notice to Vendor.
5. Governing Law. This Agreement shall be governed by and construed in accordance with the laws of the State of Delaware, without regard to its conflict of laws principles.`
