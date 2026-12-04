import { useEffect, useState, type ChangeEvent } from 'react'
import { BrowserRouter, NavLink, Route, Routes, useSearchParams } from 'react-router-dom'
import { chunkContract, mergeAnalyses, runParts, summarizeChecks } from './chunk'
import {
  ApiError,
  CLAUSE_PRESETS,
  MODEL_GUIDE,
  SAMPLE_US_CONTRACT,
  callApi,
  getReviewToken,
  pct,
  setReviewToken,
  usd,
  type AccountingSummary,
  type AnalyzeResponse,
  type ClauseTrace,
  type PlainRun,
  type Overview,
  type PatternDetail,
  type PatternSummary,
  type ReviewItem,
  type ReviewSummary,
  type Score,
  type SpecialistsResponse,
} from './api'
import { accountingText, failureText, PartError, progressText, readAccounting } from './clientPlain'
import { FlagCard } from './components/FlagCard'
import { GraphView } from './components/GraphView'
import { HowToUse } from './components/HowToUse'

// api/plain.py NOTICE, with "for flagged clauses" in place of "for this clause".
const CONTRACT_NOTICE =
  'The dispute and loss figures for flagged clauses are made up: we invented them to show how the tool will work, and they are not based on real disputes. Do not rely on them for any decision.'

function FailureBlock({ err, context = 'check' }: { err: unknown; context?: 'check' | 'page' }) {
  const f = failureText(err, context)
  return (
    <div className="error failure" role="alert">
      <p className="failure-head">{f.headline}</p>
      <p>{f.text}</p>
      <p>{f.next}</p>
      {f.reference && <p className="muted">Reference: {f.reference}</p>}
    </div>
  )
}

function RunBanner({ run }: { run: PlainRun }) {
  return (
    <div className="run-banner" role="note">
      <p className="failure-head">{run.headline}</p>
      <p>{run.text}</p>
      {run.next && <p>{run.next}</p>}
    </div>
  )
}

function AccountingNotice({ summary }: { summary: AccountingSummary }) {
  return <p className="muted" role="note">{accountingText(summary)}</p>
}

function ReferenceCoverage({ checks }: { checks: ReturnType<typeof summarizeChecks> }) {
  const { references, worst } = checks
  if (!worst) return null
  const counts = [
    [references.complete, 'completed'], [references.partial, 'partial'], [references.not_checked, 'skipped'],
    [references.unavailable, 'unavailable'], [references.unknown, 'unknown'],
  ].filter(([count]) => Number(count) > 0).map(([count, label]) => `${count} ${label}`).join(' · ')
  const caveat = {
    unavailable: 'At least one reference search was unavailable.',
    not_checked: 'At least one reference search did not run.',
    unknown: 'Coverage could not be confirmed for every clause.',
    partial: 'At least one reference search ran only in part.',
  }
  return worst === 'complete'
    ? <p className="muted">Reference searches by clause · {counts}</p>
    : <RunBanner run={{ headline: 'Incomplete reference search coverage', text: `${caveat[worst]} Reference searches by clause · ${counts}` }} />
}

// /score returns one trace for one clause; give it the same shape as a merged clause's trace.
function singleTrace(res: Score): ClauseTrace | undefined {
  const c = res.trace?.clauses?.[0]
  return res.trace && c ? { run_id: res.trace.run_id, part: 1, sha256: c.sha256, steps: c.steps, outcome: c.outcome } : undefined
}

function DraftAnalyzer() {
  const [mode, setMode] = useState<'single' | 'contract'>('single')
  const [text, setText] = useState('')
  const [loading, setLoading] = useState(false)
  const [res, setRes] = useState<Score | null>(null)
  const [contractRes, setContractRes] = useState<AnalyzeResponse | null>(null)
  const [progress, setProgress] = useState('')
  const [specRes, setSpecRes] = useState<SpecialistsResponse | null>(null)
  const [loadingSpec, setLoadingSpec] = useState(false)
  const [err, setErr] = useState<unknown>(null)
  const checks = contractRes ? summarizeChecks(contractRes.clauses) : null

  const runSingle = async (override?: string) => {
    const q = override ?? text
    if (!q.trim()) return
    setLoading(true)
    setErr(null)
    setRes(null)
    setContractRes(null)
    setProgress(progressText(0, 1))
    try {
      setRes(await callApi<Score>('/score', { text: q }))
    } catch (e) {
      setErr(e)
    } finally {
      setLoading(false)
      setProgress('')
    }
  }

  const runContract = async (override?: string) => {
    const q = override ?? text
    if (!q.trim()) return
    setLoading(true)
    setErr(null)
    setRes(null)
    setContractRes(null)
    try {
      const parts = chunkContract(q)
      const contract_id = crypto.randomUUID?.() // undefined on a non-secure http origin; the API treats it as optional
      setProgress(progressText(0, parts.length))
      const results = await runParts(
        parts,
        (part, i) =>
          callApi<AnalyzeResponse>('/analyze', { text: part, ...(contract_id ? { contract_id } : {}), part: i + 1, parts: parts.length }).catch((e) => {
            throw new PartError(i + 1, parts.length, e)
          }),
        (done) => setProgress(progressText(done, parts.length)),
      )
      setContractRes(mergeAnalyses(results))
    } catch (e) {
      setErr(e)
    } finally {
      setLoading(false)
      setProgress('')
    }
  }

  const runSpecialists = async () => {
    if (!text.trim()) return
    setLoadingSpec(true)
    setSpecRes(null)
    setErr(null)
    try {
      setSpecRes(await callApi<SpecialistsResponse>('/specialists', { text }))
    } catch (e) {
      setErr(e)
    } finally {
      setLoadingSpec(false)
    }
  }

  const handleFile = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    const content = await file.text()
    setMode('contract')
    setText(content)
    setRes(null)
    setContractRes(null)
  }

  return (
    <section>
      <h2>Draft Analyzer</h2>
      <p className="lead">
        Check a single clause or scan an entire US commercial contract draft against real CUAD wording families.
        Unrelated clauses abstain honestly instead of forcing a flag.
      </p>

      <details className="card" style={{ padding: '0.85rem 1.25rem' }}>
        <summary style={{ cursor: 'pointer', fontWeight: 600 }}>
          What happens when you click Check vs. Run Live Specialist Panel?
        </summary>
        <div className="split-grid" style={{ marginTop: '0.75rem' }}>
          <div className="metric-box">
            <div className="metric-title">1. Check / Analyze full contract (Primary Pipeline)</div>
            <p className="muted" style={{ marginBottom: 0 }}>
              When local models are available, <code>legal-bert-base-cuad</code> selects the clause type and
              <code> Qwen3-Embedding-0.6B</code> retrieves a family within that type. The hosted demo uses a
              labeled keyword fallback when those models are unavailable. All risk and loss figures are synthetic.
            </p>
          </div>
          <div className="metric-box">
            <div className="metric-title">2. Run Live Specialist Panel (Multi-Model Cross-Check)</div>
            <p className="muted" style={{ marginBottom: 0 }}>
              Runs all available specialist models side-by-side: local CUAD encoders (<code>legal-bert-base-cuad</code>{' '}
              and <code>roberta-large-cuad</code>), local typed-decision &amp; entity models (<code>Laya</code>,{' '}
              <code>GLiNER2</code>), and keyed APIs (<code>Jev</code>, <code>ScaleDown</code>) for verbatim fact extraction.
            </p>
          </div>
        </div>
      </details>

      <div className="card">
        <div className="toolbar">
          <div className="segmented" role="group" aria-label="Analysis mode">
            <button
              type="button"
              aria-pressed={mode === 'single'}
              className={mode === 'single' ? 'active' : ''}
              onClick={() => { setMode('single'); setContractRes(null); setErr(null) }}
            >
              Single clause
            </button>
            <button
              type="button"
              aria-pressed={mode === 'contract'}
              className={mode === 'contract' ? 'active' : ''}
              onClick={() => { setMode('contract'); setRes(null); setErr(null) }}
            >
              Full contract draft
            </button>
          </div>
          <label className="file-upload">
            Load .txt / .md draft:
            <input type="file" accept=".txt,.md,text/plain" onChange={handleFile} />
          </label>
        </div>

        <div className="presets">
          <span className="presets-label">Presets:</span>
          {mode === 'single' ? (
            CLAUSE_PRESETS.map((p) => (
              <button
                key={p.label}
                type="button"
                className="chip"
                onClick={() => { setText(p.text); setRes(null); setErr(null) }}
              >
                {p.label}
              </button>
            ))
          ) : (
            <button
              type="button"
              className="chip"
              onClick={() => { setText(SAMPLE_US_CONTRACT); setContractRes(null); setErr(null) }}
            >
              US Master Services Agreement (5 clauses)
            </button>
          )}
        </div>

        <label htmlFor="clause">{mode === 'single' ? 'Clause text' : 'Contract draft text'}</label>
        <textarea
          id="clause"
          name="clause"
          autoComplete="off"
          rows={mode === 'single' ? 5 : 10}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={
            mode === 'single'
              ? 'Paste a contract clause (e.g., limitation of liability, non-compete, termination for convenience)…'
              : 'Paste a numbered US commercial contract (e.g., 1. Scope… 2. Limitation of Liability…)…'
          }
        />

        <div className="actions-row">
          {mode === 'single' ? (
            <button type="button" className="primary" onClick={() => runSingle()} disabled={!text.trim() || loading}>
              {loading ? 'Checking…' : 'Check'}
            </button>
          ) : (
            <button type="button" className="primary" onClick={() => runContract()} disabled={!text.trim() || loading}>
              {loading ? 'Analyzing contract…' : 'Analyze full contract'}
            </button>
          )}
          <button type="button" onClick={runSpecialists} disabled={!text.trim() || loadingSpec}>
            {loadingSpec ? 'Running live models…' : 'Run Live Specialist Panel'}
          </button>
          {text && (
            <button type="button" onClick={() => { setText(''); setRes(null); setContractRes(null); setSpecRes(null); setErr(null) }}>
              Clear
            </button>
          )}
        </div>
      </div>

      {err != null && <FailureBlock err={err} />}
      <div role="status" aria-live="polite" aria-busy={loading || loadingSpec}>
        {loading && progress && <p className="muted">{progress}</p>}
        {err != null && <AccountingNotice summary={err instanceof ApiError && err.spend
          ? readAccounting(err.spend) : { status: 'unavailable', knownCost: null }} />}
        {mode === 'single' && res?.plain_run && <RunBanner run={res.plain_run} />}
        {mode === 'single' && res && (
          <>
            <AccountingNotice summary={readAccounting(res.spend)} />
            <FlagCard res={res} trace={singleTrace(res)} />
          </>
        )}

        {mode === 'contract' && contractRes && checks && (
          <>
            {contractRes.plain_run && <RunBanner run={contractRes.plain_run} />}
            <ReferenceCoverage checks={checks} />
            <AccountingNotice summary={contractRes.accounting ?? readAccounting(contractRes.spend)} />
            {contractRes.clauses.some((c) => c.plain?.notice) && (
              <div role="note" className="notice-fake contract-notice">{CONTRACT_NOTICE}</div>
            )}
            <div className="summary-strip">
              <div className="stat-card">
                <div className="num">{checks.checked}</div>
                <div className="lbl">Clauses checked for flags</div>
              </div>
              <div className="stat-card">
                <div className="num">{checks.flagged}</div>
                <div className="lbl">Flagged for a closer look</div>
              </div>
              <div className="stat-card">
                <div className="num">{checks.checked - checks.flagged}</div>
                <div className="lbl">Checked with no flag</div>
              </div>
            </div>
            {(checks.notChecked > 0 || checks.unknown > 0) && (
              <p className="muted">
                {[checks.notChecked ? `${checks.notChecked} skipped in the wording check` : '',
                  checks.unknown ? `${checks.unknown} with unknown wording-check coverage` : ''].filter(Boolean).join(' · ')}
              </p>
            )}
            {contractRes.key_terms && (
              <div className="card" style={{ marginBottom: '1rem' }}>
                <h3 style={{ marginTop: 0 }}>Names, dates and amounts</h3>
                {contractRes.key_terms.ok ? (
                  <dl className="key-terms">
                    <dt>Parties</dt>
                    <dd>{contractRes.key_terms.parties.join('; ') || 'None found'}</dd>
                    <dt>Dates</dt>
                    <dd>{contractRes.key_terms.dates.map((d) => (d.kind ? `${d.value} (${d.kind})` : d.value)).join('; ') || 'None found'}</dd>
                    <dt>Amounts</dt>
                    <dd>{contractRes.key_terms.amounts.map((a) => a.value).join('; ') || 'None found'}</dd>
                  </dl>
                ) : (
                  <p className="muted">We could not pick out the names, dates and amounts for this contract.</p>
                )}
                <p className="muted" style={{ marginBottom: 0 }}>
                  We only show words that appear exactly as written in your contract.
                </p>
              </div>
            )}
            <details className="contract-detail">
              <summary>Show the detail for the whole contract</summary>
              <div className="detail-strip">
                <div className="stat-card">
                  <div className="num">{contractRes.total_clauses}</div>
                  <div className="lbl">Clauses segmented</div>
                </div>
              </div>
              {contractRes.key_terms && (
                <div className="card" style={{ marginBottom: '1rem' }}>
                  <h3 style={{ marginTop: 0 }}>Key terms</h3>
                  {contractRes.key_terms.ok ? (
                    <dl className="key-terms">
                      <dt>Parties</dt>
                      <dd>{contractRes.key_terms.parties.join('; ') || 'none found verbatim'}</dd>
                      <dt>Dates</dt>
                      <dd>{contractRes.key_terms.dates.map((d) => (d.kind ? `${d.value} (${d.kind})` : d.value)).join('; ') || 'none found verbatim'}</dd>
                      <dt>Amounts</dt>
                      <dd>{contractRes.key_terms.amounts.map((a) => a.value).join('; ') || 'none found verbatim'}</dd>
                    </dl>
                  ) : (
                    <p className="muted">Key-term extraction was unavailable for this contract.</p>
                  )}
                  <p className="muted" style={{ marginBottom: 0 }}>
                    Extracted by ScaleDown; only terms that appear word for word in the contract are shown.
                  </p>
                </div>
              )}
            </details>
            {contractRes.clauses.map((c) => (
              <FlagCard key={c.position} res={c.flag} heading={c.heading ?? `Clause ${c.position + 1}`} trace={c.trace} retrievalStatus={c.retrieval_status} />
            ))}
          </>
        )}

        {specRes && (
          <div className="card" style={{ marginTop: '1rem', borderLeft: '4px solid var(--accent)' }}>
            <div className="badge-row">
              <span className="badge badge-real">LIVE SPECIALIST MODELS</span>
            </div>
            <h3>Live Multi-Model Consensus &amp; Fact Extraction</h3>
            <AccountingNotice summary={readAccounting(specRes.spend)} />
            <p className="muted">
              Side-by-side execution across local fine-tuned CUAD encoders (<code>legal-bert-base-cuad</code>,{' '}
              <code>roberta-large-cuad</code>), local fallback/extractors (<code>Laya</code>, <code>GLiNER2</code>),
              and keyed APIs (<code>Jev</code>, <code>ScaleDown</code>).
            </p>
            {specRes.note && <p className="muted">{specRes.note}</p>}
            {specRes.consensus && specRes.consensus.active_models > 0 && (
              <div className="verification-ok" style={{ marginBottom: '0.85rem' }}>
                <strong>Verification Summary:</strong>{' '}
                {specRes.consensus.agreement_count}/{specRes.consensus.active_models} active classifiers agree on{' '}
                <strong>{specRes.consensus.top_label}</strong>
                {specRes.consensus.amounts_total > 0 && (
                  <> · {specRes.consensus.amounts_verified}/{specRes.consensus.amounts_total} extracted amounts verified verbatim in source</>
                )}
                {specRes.consensus.dates_total > 0 && (
                  <> · {specRes.consensus.dates_verified}/{specRes.consensus.dates_total} dates verified verbatim</>
                )}
              </div>
            )}
            {specRes.classifications.length > 0 && (
              <>
                <h4>Clause Classification Consensus</h4>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Model</th>
                        <th>Role in Quantify</th>
                        <th>Predicted Type</th>
                        <th>Score / Conf</th>
                        <th>Latency</th>
                      </tr>
                    </thead>
                    <tbody>
                      {specRes.classifications.map((c) => {
                        const roleHint =
                          c.model.includes('legal-bert') ? 'Local Legal-BERT fine-tuned on CUAD clauses' :
                          c.model.includes('roberta-large') ? 'Local RoBERTa-Large fine-tuned on CUAD clauses' :
                          c.model.includes('jev') ? 'TypeSafe legal classifier & dispute linker' :
                          c.model.includes('scaledown') ? 'Hosted OpenRouter typed clause classifier' :
                          c.model.includes('laya') ? 'Local zero-egress typed-decision fallback' :
                          'Specialist classifier'
                        const missingKey = !c.ok && c.error?.includes('not set')
                        return (
                          <tr key={c.model}>
                            <td><code>{c.model}</code></td>
                            <td className="muted">{roleHint}</td>
                            <td>
                              {c.ok ? (
                                <strong>{c.label}</strong>
                              ) : missingKey ? (
                                <span className="badge badge-muted">Key not configured</span>
                              ) : (
                                <span className="err-text">{c.error}</span>
                              )}
                            </td>
                            <td>{c.ok && c.score != null ? `${(c.score * 100).toFixed(1)}%` : '—'}</td>
                            <td>{c.seconds != null ? `${c.seconds}s` : '—'}</td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              </>
            )}
            {specRes.extractions.length > 0 && (
              <>
                <h4>Verbatim Fact Extraction (Parties, Dates, Amounts)</h4>
                <div className="split-grid">
                  {specRes.extractions.map((ex) => (
                    <div key={ex.backend} className="metric-box">
                      <div className="metric-title">{ex.backend} ({ex.seconds ?? 0}s)</div>
                      {!ex.ok ? (
                        <p className="error">{ex.error}</p>
                      ) : (
                        <>
                          <p><strong>Parties:</strong> {ex.parties?.length ? ex.parties.join(', ') : 'None'}</p>
                          <p><strong>Dates:</strong> {ex.dates?.length ? ex.dates.map((d) => d.value).join(', ') : 'None'}</p>
                          <p>
                            <strong>Amounts (verbatim):</strong>{' '}
                            {ex.amounts?.length
                              ? ex.amounts.map((a) => `${a.value}${a.in_source ? ' ✓' : ' (dropped)'}`).join(', ')
                              : 'None'}
                          </p>
                        </>
                      )}
                    </div>
                  ))}
                </div>
              </>
            )}
          </div>
        )}
      </div>
      <details className="card" style={{ marginTop: '1rem' }}>
        <summary style={{ cursor: 'pointer', fontWeight: 600 }}>
          Model Guide: What each specialist model does (including Legal-BERT CUAD &amp; RoBERTa-Large CUAD)
        </summary>
        <div className="table-wrap" style={{ marginTop: '0.75rem' }}>
          <table>
            <thead>
              <tr>
                <th>Model</th>
                <th>Type</th>
                <th>Role in Quantify</th>
              </tr>
            </thead>
            <tbody>
              {MODEL_GUIDE.map((m) => (
                <tr key={m.id}>
                  <td><strong>{m.name}</strong></td>
                  <td><span className="badge badge-muted">{m.kind}</span></td>
                  <td>{m.job} — <span className="muted">{m.details}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  )
}

function WordingExplorer() {
  const [searchParams, setSearchParams] = useSearchParams()
  const clauseType = searchParams.get('clause_type') ?? ''
  const setClauseType = (ct: string) => {
    setLoading(true)
    if (ct) setSearchParams({ clause_type: ct })
    else setSearchParams({})
  }

  const [patterns, setPatterns] = useState<PatternSummary[]>([])
  const [types, setTypes] = useState<string[]>([])
  const [compareIds, setCompareIds] = useState<(number | string)[]>([])
  const [selected, setSelected] = useState<PatternDetail | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    callApi<Overview>('/overview').then((overview) => setTypes(overview.clause_types.map((t) => t.clause_type)), (e) => setErr(e))
  }, [])

  useEffect(() => {
    let active = true
    const q = clauseType ? `?clause_type=${encodeURIComponent(clauseType)}` : ''
    callApi<PatternSummary[]>(`/patterns${q}`)
      .then((rows) => { if (active) { setPatterns(rows); setErr(null) } })
      .catch((e) => { if (active) setErr(e) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [clauseType])

  const toggleCompare = (id: number | string) => {
    setCompareIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : prev.length < 2 ? [...prev, id] : [prev[1], id],
    )
  }

  const inspectPattern = (id: number | string) => {
    callApi<PatternDetail>(`/patterns/${id}`)
      .then(setSelected, (e) => setErr(e))
  }

  const compared = compareIds
    .map((id) => patterns.find((p) => p.pattern_id === id))
    .filter((x): x is PatternSummary => Boolean(x))

  return (
    <section>
      <h2>Wording Explorer &amp; Comparison</h2>
      <p className="lead">
        Browse real CUAD wording families (clauses clustered by semantic similarity using <code>Qwen3-Embedding-0.6B</code>),
        inspect their underlying SEC-filed contracts, and compare two wordings side-by-side by their dispute rate and exposure intervals.
      </p>

      {err != null && <FailureBlock err={err} context="page" />}

      <div className="card">
        <div className="toolbar">
          <div style={{ minWidth: '240px' }}>
            <label htmlFor="ctype-filter">Filter by clause type</label>
            <select id="ctype-filter" value={clauseType} onChange={(e) => setClauseType(e.target.value)}>
              <option value="">All clause types ({patterns.length} families)</option>
              {types.map((t) => (
                <option key={t} value={t}>{t}</option>
              ))}
            </select>
          </div>
          <div className="muted">
            Select up to 2 families to compare side-by-side ({compareIds.length}/2 selected).
          </div>
        </div>
      </div>

      {compared.length === 2 && (
        <div className="card" style={{ borderColor: 'var(--accent)' }}>
          <h3>Side-by-Side Wording Comparison</h3>
          <p className="synthetic">
            <strong>SYNTHETIC outcomes.</strong> Dispute rates and dollar losses below are simulated per real CUAD wording family.
          </p>
          <div className="split-grid">
            {compared.map((p) => (
              <div key={p.pattern_id} className="metric-box">
                <div className="badge-row">
                  <span className="badge badge-real">{p.clause_type}</span>
                  <span className="badge badge-muted">{p.member_count} clauses</span>
                </div>
                <h4 style={{ marginTop: 0 }}>{p.label}</h4>
                <p><strong>Dispute rate:</strong> {pct(p.rate.per_contract_year)} / yr ({pct(p.rate.interval_90[0])}–{pct(p.rate.interval_90[1])})</p>
                <p><strong>Median loss:</strong> {p.severity.median != null ? usd(p.severity.median) : 'n/a'}</p>
                {p.exemplar && <blockquote>{p.exemplar.slice(0, 240)}{p.exemplar.length > 240 ? '…' : ''}</blockquote>}
              </div>
            ))}
          </div>
        </div>
      )}

      {selected && (
        <div className="card" style={{ borderLeft: '4px solid var(--navy)' }}>
          <div className="toolbar">
            <h3 style={{ margin: 0 }}>Provenance: {selected.pattern.label}</h3>
            <button type="button" className="chip" onClick={() => setSelected(null)}>Close</button>
          </div>
          <p className="muted">
            Showing {selected.members.length} highest-similarity CUAD contract clauses (of {selected.pattern.member_count} total in family).
          </p>
          {selected.members.length === 0 ? (
            <p className="muted">No member clauses recorded in this mode.</p>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Contract</th>
                    <th>Similarity</th>
                    <th>Clause text</th>
                  </tr>
                </thead>
                <tbody>
                  {selected.members.slice(0, 10).map((m) => (
                    <tr key={m.clause_id}>
                      <td>
                        <strong>{m.contract_title}</strong>
                        {m.governing_law && <div className="muted">{m.governing_law}</div>}
                      </td>
                      <td>{m.similarity.toFixed(3)}</td>
                      <td>{m.text.length > 320 ? m.text.slice(0, 320) + '…' : m.text}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {loading ? (
        <div className="skeleton-stack" aria-busy="true" aria-label="Loading wording families">
          <div className="skeleton-card" />
          <div className="skeleton-card" />
          <div className="skeleton-card" />
        </div>
      ) : patterns.length === 0 ? (
        <div className="empty-state">
          <p>No wording families match this filter.</p>
          {clauseType && (
            <button type="button" onClick={() => setClauseType('')}>Clear filter</button>
          )}
        </div>
      ) : (
        <div className="pattern-list">
          {patterns.slice(0, 30).map((p) => {
            const isSel = compareIds.includes(p.pattern_id)
            const isInspected = selected?.pattern.pattern_id === p.pattern_id
            return (
              <div key={p.pattern_id} className={`pattern-item ${isSel ? 'selected' : ''}`}>
                <div className="toolbar" style={{ marginBottom: 0 }}>
                  <div>
                    <span className="badge badge-real">{p.clause_type}</span>{' '}
                    <strong>{p.label}</strong>
                  </div>
                  <div className="actions-row" style={{ marginTop: 0 }}>
                    <button
                      type="button"
                      className="chip"
                      aria-expanded={isInspected}
                      onClick={() => inspectPattern(p.pattern_id)}
                    >
                      Inspect provenance ({p.member_count})
                    </button>
                    <button
                      type="button"
                      className="chip"
                      aria-pressed={isSel}
                      onClick={() => toggleCompare(p.pattern_id)}
                    >
                      {isSel ? 'Selected for compare' : 'Compare'}
                    </button>
                  </div>
                </div>
                <div className="muted">
                  Synthetic rate: {pct(p.rate.per_contract_year)}/yr (90% CI {pct(p.rate.interval_90[0])}–{pct(p.rate.interval_90[1])})
                  {p.severity.median != null && ` · Median loss ${usd(p.severity.median)}`}
                </div>
                {p.exemplar && (
                  <div className="muted" style={{ fontStyle: 'italic' }}>
                    “{p.exemplar.slice(0, 180)}{p.exemplar.length > 180 ? '…' : ''}”
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}
    </section>
  )
}

function ReviewQueue() {
  const [searchParams, setSearchParams] = useSearchParams()
  const rawStatus = searchParams.get('status')
  const status: 'proposed' | 'approved' | 'rejected' | 'edited' =
    rawStatus === 'approved' || rawStatus === 'rejected' || rawStatus === 'edited' ? rawStatus : 'proposed'
  const setStatus = (st: 'proposed' | 'approved' | 'rejected' | 'edited') => {
    if (st === 'proposed') setSearchParams({})
    else setSearchParams({ status: st })
  }

  const [items, setItems] = useState<ReviewItem[]>([])
  const [summary, setSummary] = useState<ReviewSummary | null>(null)
  const [err, setErr] = useState<unknown>(null)
  const [editErr, setEditErr] = useState('')
  const [lastAction, setLastAction] = useState<{ id: number; dispute: string; action: string } | null>(null)
  const [editing, setEditing] = useState<number | null>(null)
  const [draft, setDraft] = useState('')
  const [roleDraft, setRoleDraft] = useState('primary')
  const [writeGated, setWriteGated] = useState(false)
  const [tokenInput, setTokenInput] = useState(() => getReviewToken())

  const load = (st = status) => {
    callApi<ReviewItem[]>(`/review?status=${st}`).then(setItems, (e) => setErr(e))
    callApi<ReviewSummary>('/review/summary').then(setSummary, () => {})
  }

  useEffect(() => {
    callApi<{ write_gated?: boolean }>('/health').then((h) => setWriteGated(Boolean(h.write_gated)), () => {})
  }, [])

  useEffect(() => { load(status) }, [status])

  const act = (id: number, action: string, body: unknown = {}, disputeLabel?: string) => {
    if (action === 'edit' && roleDraft !== 'none' && !draft.trim()) {
      setEditErr('Please provide an evidence span from the decision (or set role to "none").')
      return
    }
    setEditErr('')
    callApi(`/review/${id}/${action}`, body).then(
      () => {
        setEditing(null)
        setErr(null)
        if (disputeLabel && action !== 'reopen') setLastAction({ id, dispute: disputeLabel, action })
        else if (action === 'reopen') setLastAction(null)
        load(status)
      },
      (e) => setErr(e),
    )
  }

  return (
    <section>
      <h2>Review queue ({items.length} {status === 'proposed' ? 'pending' : status})</h2>
      <p className="lead">
        Review AI-proposed links between <strong>ASBCA contract disputes</strong> and similarly worded
        <strong> corpus clauses</strong>. The source contracts were not necessarily involved in the dispute.
        Review decisions update the graph; displayed risk baselines remain synthetic.
      </p>

      <div className="card" style={{ borderLeft: '4px solid var(--accent)', background: 'var(--accent-soft)' }}>
        <h3 style={{ marginTop: 0 }}>What you are being asked to decide</h3>
        <p style={{ marginTop: 0 }}>
          For each item below, an AI model read a real dispute decision and proposed that a specific{' '}
          <strong>similar corpus clause</strong> could help identify the wording at issue (<code>primary</code>, <code>contributing</code>,{' '}
          <code>mentioned</code>, or <code>none</code>). This is a candidate wording link, not proof that its source contract was litigated.
          Your decision updates the graph; it does not retrain a model:
        </p>
        <div className="decision-legend">
          <div>
            <span className="badge badge-real">Approve</span> Confirm the clause really played this role in the dispute based on the quoted evidence.
          </div>
          <div>
            <span className="badge badge-synth">Reject</span> Mark as a false positive (this clause did not cause the dispute); excludes it from baselines.
          </div>
          <div>
            <span className="badge badge-sim">Edit</span> Keep the link, but fix the causal role (e.g. primary &rarr; contributing) or refine the evidence span.
          </div>
        </div>
      </div>

      <div className="card" style={{ padding: '0.75rem 1rem' }}>
        <div className="toolbar" style={{ marginBottom: 0 }}>
          <div className="segmented" role="tablist" aria-label="Review status filter">
            {(['proposed', 'approved', 'rejected', 'edited'] as const).map((st) => (
              <button
                key={st}
                type="button"
                role="tab"
                aria-selected={status === st}
                className={status === st ? 'active' : ''}
                onClick={() => setStatus(st)}
              >
                {st[0].toUpperCase() + st.slice(1)}
                {summary ? ` (${summary[st] ?? 0})` : ''}
              </button>
            ))}
          </div>
          {writeGated && (
            <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.85rem' }}>
              <span>Reviewer token:</span>
              <input
                type="password"
                aria-label="Reviewer token"
                placeholder="Enter token to unlock edits"
                value={tokenInput}
                onChange={(e) => {
                  setTokenInput(e.target.value)
                  setReviewToken(e.target.value)
                }}
                style={{ width: '13rem', padding: '0.25rem 0.5rem' }}
              />
              {tokenInput && <span className="badge badge-muted">Token entered</span>}
            </label>
          )}
        </div>
        {writeGated && !tokenInput && (
          <p className="muted" style={{ margin: '0.5rem 0 0', fontSize: '0.85rem' }}>
            Read-only preview — browse all proposals and ASBCA decision context freely, or enter the reviewer token above to approve, reject, or edit items.
          </p>
        )}
      </div>

      {err != null && <FailureBlock err={err} context="page" />}
      {lastAction && (
        <div className="verification-ok toolbar" role="status" aria-live="polite" style={{ marginBottom: '1rem' }}>
          <span>
            Marked <strong>{lastAction.dispute}</strong> as <strong>{lastAction.action}</strong>.
          </span>
          <button type="button" className="chip" onClick={() => act(lastAction.id, 'reopen')}>
            Return to pending
          </button>
        </div>
      )}
      {items.length === 0 && (
        <div className="empty-state">
          <p className="muted">Nothing {status === 'proposed' ? 'pending' : status}.</p>
          {status !== 'proposed' && (
            <button type="button" onClick={() => setStatus('proposed')}>Show pending proposals</button>
          )}
        </div>
      )}
      <ul className="queue">
        {items.map((i) => (
          <li key={i.id}>
            <div className="badge-row">
              {i.forum && <span className="badge badge-real">{i.forum}</span>}
              {i.clause_type && <span className="badge badge-real">{i.clause_type}</span>}
              <span className="badge badge-sim">proposed role: {i.role}</span>
              <span className="badge badge-muted">confidence {i.confidence ?? 'n/a'}</span>
              {i.created_by && <span className="badge badge-muted">proposed by {i.created_by}</span>}
            </div>

            <div className="decision-prompt">
              <strong>Decision context:</strong> Does{' '}
              <strong>{i.dispute}</strong>
              {i.contract_title ? (
                <> (candidate wording from <em>{i.contract_title}</em>{i.pattern_label ? ` · ${i.pattern_label}` : ''})</>
              ) : null}{' '}
              support attributing a <strong>{i.role}</strong> role to this{' '}
              {i.clause_type ? <strong>{i.clause_type}</strong> : 'contract'} clause?
            </div>

            {i.severity_band && (
              <p className="severity">
                Money at stake:{' '}
                <strong>{i.severity_uncertain ? `uncertain (leans ${i.severity_band})` : i.severity_band}</strong>{' '}
                (model {i.severity_model}, confidence {i.severity_confidence?.toFixed(2) ?? 'n/a'}; unchecked)
              </p>
            )}

            <div className="split-grid" style={{ margin: '0.6rem 0' }}>
              <div className="metric-box">
                <div className="metric-title">Contract Clause Under Review</div>
                <blockquote style={{ margin: 0 }}>{i.clause_text ?? 'No clause text linked (role: none).'}</blockquote>
              </div>
              <div className="metric-box">
                <div className="metric-title">Evidence Span Quoted from Decision</div>
                <p style={{ margin: 0 }}><mark>{i.evidence_text ?? 'No evidence span'}</mark></p>
              </div>
            </div>

            {i.decision_excerpt && (
              <details>
                <summary>Read broader {i.forum ?? 'ASBCA'} decision context</summary>
                <blockquote>{i.decision_excerpt}</blockquote>
              </details>
            )}
            {editing === i.id ? (
              <div className="card-subtle">
                <label htmlFor={`role-${i.id}`}>Attribution role</label>
                <select id={`role-${i.id}`} value={roleDraft} onChange={(e) => setRoleDraft(e.target.value)}>
                  <option value="primary">primary</option>
                  <option value="contributing">contributing</option>
                  <option value="mentioned">mentioned</option>
                  <option value="none">none (not attributable)</option>
                </select>
                <label htmlFor={`ev-${i.id}`} style={{ marginTop: '0.6rem' }}>Edited evidence span</label>
                <input id={`ev-${i.id}`} name="evidence_text" autoComplete="off" value={draft} onChange={(e) => { setDraft(e.target.value); setEditErr('') }} />
                {editErr && <p className="error" role="alert" style={{ marginTop: '0.4rem', marginBottom: 0 }}>{editErr}</p>}
                <div className="actions-row">
                  <button type="button" className="primary" onClick={() => act(i.id, 'edit', { evidence_text: draft, role: roleDraft }, i.dispute)}>
                    Save edit
                  </button>
                  <button type="button" onClick={() => { setEditing(null); setEditErr('') }}>Cancel</button>
                </div>
              </div>
            ) : (
              status === 'proposed' ? (
                <div className="actions-row">
                  <button type="button" className="approve" onClick={() => act(i.id, 'approve', {}, i.dispute)}>Approve</button>
                  <button type="button" className="reject" onClick={() => act(i.id, 'reject', {}, i.dispute)}>Reject</button>
                  <button
                    type="button"
                    onClick={() => { setEditing(i.id); setDraft(i.evidence_text ?? ''); setRoleDraft(i.role); setEditErr('') }}
                  >
                    Edit
                  </button>
                </div>
              ) : (
                <div className="actions-row">
                  <button type="button" className="chip" onClick={() => act(i.id, 'reopen')}>
                    Reopen to pending
                  </button>
                </div>
              )
            )}
          </li>
        ))}
      </ul>
    </section>
  )
}

function FirmBeta() {
  const [ov, setOv] = useState<Overview | null>(null)
  const [err, setErr] = useState<unknown>(null)

  useEffect(() => {
    callApi<Overview>('/overview').then(setOv, (e) => setErr(e))
  }, [])

  return (
    <section>
      <h2>Firm Beta &amp; Graph Architecture</h2>
      <p className="lead">
        Designed to run <strong>on your firm’s systems, on your firm’s data</strong>—with zero third-party model
        training, strict client-confidentiality controls, and Microsoft Word integration.
      </p>

      {err != null && <FailureBlock err={err} context="page" />}

      {ov && (
        <>
          <div className="summary-strip">
            <div className="stat-card">
              <div className="num">{ov.counts.contracts.toLocaleString()}</div>
              <div className="lbl">Contracts indexed</div>
            </div>
            <div className="stat-card">
              <div className="num">{ov.counts.clauses.toLocaleString()}</div>
              <div className="lbl">Clauses segmented</div>
            </div>
            <div className="stat-card">
              <div className="num">{ov.counts.patterns.toLocaleString()}</div>
              <div className="lbl">Wording families</div>
            </div>
            <div className="stat-card">
              <div className="num">{ov.counts.disputes.toLocaleString()}</div>
              <div className="lbl">US disputes indexed</div>
            </div>
          </div>

          <div className="split-grid">
            <div className="card">
              <h3>Live Local Runtime</h3>
              <div className="table-wrap">
                <table>
                  <tbody>
                    <tr><th>Storage backend</th><td><code>{ov.repo}</code> (pgvector)</td></tr>
                    <tr><th>Embedding model</th><td><code>{ov.embed_model}</code> (local)</td></tr>
                    <tr><th>Typical-wording cut</th><td>cosine &ge; {ov.min_similarity}; with the type classifier loaded, a clause abstains below 0.4 or when its type has no families</td></tr>
                    <tr><th>External egress for scoring</th><td><strong>None</strong> (100% local inference)</td></tr>
                  </tbody>
                </table>
              </div>
            </div>

            <div className="card">
              <h3>Indexed US Dispute Forums</h3>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr><th>Forum</th><th>Decisions / Cases</th></tr>
                  </thead>
                  <tbody>
                    {ov.dispute_forums.map((f) => (
                      <tr key={f.forum}>
                        <td>{f.forum}</td>
                        <td>{f.count.toLocaleString()}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>

          {ov.models && ov.models.length > 0 && (
            <div className="card">
              <h3>Live Specialist Models &amp; Credentials</h3>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr><th>Model</th><th>Role</th><th>Credential / Runtime</th><th>Status</th></tr>
                  </thead>
                  <tbody>
                    {ov.models.map((m) => (
                      <tr key={m.id}>
                        <td><code>{m.name}</code></td>
                        <td>{m.role}</td>
                        <td>{m.kind}</td>
                        <td>
                          <span className={`badge ${m.status === 'active' ? 'badge-real' : 'badge-synth'}`}>
                            {m.status}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          <div className="card">
            <h3>Real Public Data vs. Synthetic Outcomes (Honesty Contract)</h3>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr><th>Layer</th><th>Status in this demo</th><th>What changes in a Firm Beta</th></tr>
                </thead>
                <tbody>
                  <tr>
                    <td><strong>Contracts &amp; Wording Families</strong></td>
                    <td><span className="badge badge-real">REAL</span> 515 CUAD SEC contracts, 166 wording families</td>
                    <td>Populated from your firm’s DMS / precedent library</td>
                  </tr>
                  <tr>
                    <td><strong>Disputes &amp; Severity Bands</strong></td>
                    <td><span className="badge badge-real">REAL</span> 1.22M US FJC + ASBCA + CourtListener disputes</td>
                    <td>Linked to your firm’s matter &amp; litigation outcomes</td>
                  </tr>
                  <tr>
                    <td><strong>Exposure Rates &amp; Dollar Intervals</strong></td>
                    <td><span className="badge badge-synth">SYNTHETIC</span> PyMC hierarchical intervals on simulated links</td>
                    <td>Fitted directly to your firm’s verified contract-to-dispute history</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}

      <div className="card">
        <h3>Beta Test Deployment: On Your Data, On Your Systems</h3>
        <ul>
          <li><strong>Zero-Egress Deployment:</strong> Runs inside your firm’s VPC or on-premises server (Postgres + pgvector + local embedding weights). No client contract text leaves your perimeter.</li>
          <li><strong>ABA Model Rule 1.6 &amp; Privilege Controls:</strong> Client identifiers are stripped at graph-build time; statistics attach to anonymized wording families, with permission-scoped drill-down for authorized matter teams.</li>
          <li><strong>Attorney Human-in-the-Loop:</strong> Every model-proposed dispute-to-clause link enters the Review Queue for partner/associate verification before influencing firm-wide baselines.</li>
          <li><strong>Microsoft Word Add-in Ready:</strong> A lightweight Word task-pane add-in (<code>addin/</code>, WordApi 1.4) connects to the same local <code>/score</code> API and writes suggested alternative wordings as native Tracked Changes.</li>
        </ul>
      </div>
    </section>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <a href="#main-content" className="skip-link">Skip to content</a>
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand">
            <h1>Quantify demo</h1>
            <span className="brand-tag">Empirical Contract Risk &amp; Wording Intelligence</span>
          </div>
          <nav className="nav" aria-label="Main">
            <NavLink to="/" end>Draft Analyzer</NavLink>
            <NavLink to="/patterns">Wording Explorer</NavLink>
            <NavLink to="/graph">Graph</NavLink>
            <NavLink to="/review">Review queue</NavLink>
            <NavLink to="/pilot">Firm Beta &amp; Graph</NavLink>
            <NavLink to="/guide">How to use this</NavLink>
          </nav>
        </div>
      </header>
      <main id="main-content">
        <Routes>
          <Route path="/" element={<DraftAnalyzer />} />
          <Route path="/patterns" element={<WordingExplorer />} />
          <Route path="/graph" element={<GraphView />} />
          <Route path="/review" element={<ReviewQueue />} />
          <Route path="/pilot" element={<FirmBeta />} />
          <Route path="/guide" element={<HowToUse />} />
        </Routes>
      </main>
    </BrowserRouter>
  )
}
