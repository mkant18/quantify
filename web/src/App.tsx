import { useEffect, useState, type ChangeEvent } from 'react'
import { BrowserRouter, NavLink, Route, Routes } from 'react-router-dom'
import {
  CLAUSE_PRESETS,
  SAMPLE_US_CONTRACT,
  callApi,
  getReviewToken,
  pct,
  setReviewToken,
  usd,
  type AnalyzeResponse,
  type Overview,
  type PatternDetail,
  type PatternSummary,
  type ReviewItem,
  type ReviewSummary,
  type Score,
  type SpecialistsResponse,
} from './api'
import { FlagCard } from './components/FlagCard'
import { GraphView } from './components/GraphView'

function DraftAnalyzer() {
  const [mode, setMode] = useState<'single' | 'contract'>('single')
  const [text, setText] = useState('')
  const [loading, setLoading] = useState(false)
  const [res, setRes] = useState<Score | null>(null)
  const [contractRes, setContractRes] = useState<AnalyzeResponse | null>(null)
  const [specRes, setSpecRes] = useState<SpecialistsResponse | null>(null)
  const [loadingSpec, setLoadingSpec] = useState(false)
  const [err, setErr] = useState('')

  const runSingle = async (override?: string) => {
    const q = override ?? text
    if (!q.trim()) return
    setLoading(true)
    setErr('')
    setContractRes(null)
    try {
      setRes(await callApi<Score>('/score', { text: q }))
    } catch (e) {
      setErr(String(e))
    } finally {
      setLoading(false)
    }
  }

  const runContract = async (override?: string) => {
    const q = override ?? text
    if (!q.trim()) return
    setLoading(true)
    setErr('')
    setRes(null)
    try {
      setContractRes(await callApi<AnalyzeResponse>('/analyze', { text: q }))
    } catch (e) {
      setErr(String(e))
    } finally {
      setLoading(false)
    }
  }

  const runSpecialists = async () => {
    if (!text.trim()) return
    setLoadingSpec(true)
    setErr('')
    try {
      setSpecRes(await callApi<SpecialistsResponse>('/specialists', { text }))
    } catch (e) {
      setErr(String(e))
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

      <div className="card">
        <div className="toolbar">
          <div className="segmented" role="group" aria-label="Analysis mode">
            <button
              type="button"
              aria-pressed={mode === 'single'}
              className={mode === 'single' ? 'active' : ''}
              onClick={() => { setMode('single'); setContractRes(null); setErr('') }}
            >
              Single clause
            </button>
            <button
              type="button"
              aria-pressed={mode === 'contract'}
              className={mode === 'contract' ? 'active' : ''}
              onClick={() => { setMode('contract'); setRes(null); setErr('') }}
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
                onClick={() => { setText(p.text); setRes(null); setErr('') }}
              >
                {p.label}
              </button>
            ))
          ) : (
            <button
              type="button"
              className="chip"
              onClick={() => { setText(SAMPLE_US_CONTRACT); setContractRes(null); setErr('') }}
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
            <button type="button" onClick={() => { setText(''); setRes(null); setContractRes(null); setSpecRes(null); setErr('') }}>
              Clear
            </button>
          )}
        </div>
      </div>

      <div role="status" aria-live="polite" aria-busy={loading || loadingSpec}>
        {err && <p className="error">{err}</p>}
        {mode === 'single' && res && !res.matched && (
          <article className="flag abstained">
            <p>{res.message}</p>
          </article>
        )}
        {mode === 'single' && res?.matched && <FlagCard res={res} />}

        {mode === 'contract' && contractRes && (
          <>
            <div className="summary-strip">
              <div className="stat-card">
                <div className="num">{contractRes.total_clauses}</div>
                <div className="lbl">Clauses segmented</div>
              </div>
              <div className="stat-card">
                <div className="num">{contractRes.flagged_count}</div>
                <div className="lbl">Wording families flagged</div>
              </div>
              <div className="stat-card">
                <div className="num">{contractRes.abstained_count}</div>
                <div className="lbl">Unflagged / abstained</div>
              </div>
            </div>
            {contractRes.clauses.map((c) => (
              <FlagCard key={c.position} res={c.flag} heading={c.heading ?? `Clause ${c.position + 1}`} />
            ))}
          </>
        )}

        {specRes && (
          <div className="card" style={{ marginTop: '1rem', borderLeft: '4px solid var(--accent)' }}>
            <div className="badge-row">
              <span className="badge badge-real">LIVE SPECIALIST MODELS</span>
            </div>
            <h3>Live Multi-Model Consensus &amp; Fact Extraction</h3>
            <p className="muted">
              Real-time execution across keyed APIs (<code>Jev</code>, <code>ScaleDown</code>) and local fine-tuned weights (<code>legal-bert-base-cuad</code>, <code>Laya</code>, <code>GLiNER2</code>).
            </p>
            {specRes.note && <p className="muted">{specRes.note}</p>}
            {specRes.classifications.length > 0 && (
              <>
                <h4>Clause Classification Consensus</h4>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Model</th>
                        <th>Predicted Type</th>
                        <th>Score / Conf</th>
                        <th>Latency</th>
                      </tr>
                    </thead>
                    <tbody>
                      {specRes.classifications.map((c) => (
                        <tr key={c.model}>
                          <td><code>{c.model}</code></td>
                          <td>{c.ok ? <strong>{c.label}</strong> : <span className="err-text">{c.error}</span>}</td>
                          <td>{c.ok && c.score != null ? `${(c.score * 100).toFixed(1)}%` : '—'}</td>
                          <td>{c.seconds != null ? `${c.seconds}s` : '—'}</td>
                        </tr>
                      ))}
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
    </section>
  )
}

function WordingExplorer() {
  const [patterns, setPatterns] = useState<PatternSummary[]>([])
  const [clauseType, setClauseType] = useState('')
  const [compareIds, setCompareIds] = useState<(number | string)[]>([])
  const [selected, setSelected] = useState<PatternDetail | null>(null)
  const [err, setErr] = useState('')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    setLoading(true)
    const q = clauseType ? `?clause_type=${encodeURIComponent(clauseType)}` : ''
    callApi<PatternSummary[]>(`/patterns${q}`)
      .then((rows) => { setPatterns(rows); setErr('') })
      .catch((e) => setErr(String(e)))
      .finally(() => setLoading(false))
  }, [clauseType])

  const types = Array.from(new Set(patterns.map((p) => p.clause_type)))
  const toggleCompare = (id: number | string) => {
    setCompareIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : prev.length < 2 ? [...prev, id] : [prev[1], id],
    )
  }

  const inspectPattern = (id: number | string) => {
    callApi<PatternDetail>(`/patterns/${id}`)
      .then(setSelected, (e) => setErr(String(e)))
  }

  const compared = compareIds
    .map((id) => patterns.find((p) => p.pattern_id === id))
    .filter((x): x is PatternSummary => Boolean(x))

  return (
    <section>
      <h2>Wording Explorer &amp; Comparison</h2>
      <p className="lead">
        Browse real CUAD wording families, inspect their underlying SEC-filed contracts, and compare two wordings
        side-by-side by their dispute rate and exposure intervals.
      </p>

      {err && <p className="error" role="alert">{err}</p>}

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
  const [status, setStatus] = useState<'proposed' | 'approved' | 'rejected' | 'edited'>('proposed')
  const [items, setItems] = useState<ReviewItem[]>([])
  const [summary, setSummary] = useState<ReviewSummary | null>(null)
  const [err, setErr] = useState('')
  const [editing, setEditing] = useState<number | null>(null)
  const [draft, setDraft] = useState('')
  const [roleDraft, setRoleDraft] = useState('primary')
  const [writeGated, setWriteGated] = useState(false)
  const [tokenInput, setTokenInput] = useState(() => getReviewToken())

  const load = (st = status) => {
    callApi<ReviewItem[]>(`/review?status=${st}`).then(setItems, (e) => setErr(String(e)))
    callApi<ReviewSummary>('/review/summary').then(setSummary, () => {})
  }

  useEffect(() => {
    callApi<{ write_gated?: boolean }>('/health').then((h) => setWriteGated(Boolean(h.write_gated)), () => {})
  }, [])

  useEffect(() => { load(status) }, [status])

  const act = (id: number, action: string, body: unknown = {}) =>
    callApi(`/review/${id}/${action}`, body).then(
      () => { setEditing(null); setErr(''); load(status) },
      (e) => {
        const msg = String(e)
        if (msg.includes('401')) {
          setWriteGated(true)
          setErr('401 Unauthorized: enter a reviewer token above to approve, reject, or edit items.')
        } else {
          setErr(msg)
        }
      },
    )

  return (
    <section>
      <h2>Review queue ({items.length} {status === 'proposed' ? 'pending' : status})</h2>
      <p>Model proposals linking real ASBCA decisions to contract clauses. None has been checked by a lawyer yet.</p>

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
              {tokenInput && <span className="badge badge-real">Unlocked</span>}
            </label>
          )}
        </div>
        {writeGated && !tokenInput && (
          <p className="muted" style={{ margin: '0.5rem 0 0', fontSize: '0.85rem' }}>
            Read-only preview — browse all proposals and ASBCA decision context freely, or enter the reviewer token above to approve, reject, or edit items.
          </p>
        )}
      </div>

      {err && <p className="error" role="alert">{err}</p>}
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
              <span className="badge badge-sim">role: {i.role}</span>
              <span className="badge badge-muted">confidence {i.confidence ?? 'n/a'}</span>
            </div>
            <p style={{ marginTop: 0 }}>
              <strong>{i.dispute}</strong> ({i.role}, confidence {i.confidence ?? 'n/a'})
            </p>
            {i.severity_band && (
              <p className="severity">
                Money at stake:{' '}
                <strong>{i.severity_uncertain ? `uncertain (leans ${i.severity_band})` : i.severity_band}</strong>{' '}
                (model {i.severity_model}, confidence {i.severity_confidence?.toFixed(2) ?? 'n/a'}; unchecked)
              </p>
            )}
            <blockquote>{i.clause_text}</blockquote>
            <p>Evidence span: <mark>{i.evidence_text}</mark></p>
            {i.decision_excerpt && (
              <details>
                <summary>Read ASBCA decision context</summary>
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
                <input id={`ev-${i.id}`} name="evidence_text" autoComplete="off" value={draft} onChange={(e) => setDraft(e.target.value)} />
                <div className="actions-row">
                  <button type="button" className="primary" onClick={() => act(i.id, 'edit', { evidence_text: draft, role: roleDraft })}>
                    Save edit
                  </button>
                  <button type="button" onClick={() => setEditing(null)}>Cancel</button>
                </div>
              </div>
            ) : (
              status === 'proposed' && (
                <div className="actions-row">
                  <button type="button" className="approve" onClick={() => act(i.id, 'approve')}>Approve</button>
                  <button type="button" className="reject" onClick={() => act(i.id, 'reject')}>Reject</button>
                  <button
                    type="button"
                    onClick={() => { setEditing(i.id); setDraft(i.evidence_text ?? ''); setRoleDraft(i.role) }}
                  >
                    Edit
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
  const [err, setErr] = useState('')

  useEffect(() => {
    callApi<Overview>('/overview').then(setOv, (e) => setErr(String(e)))
  }, [])

  return (
    <section>
      <h2>Firm Beta &amp; Graph Architecture</h2>
      <p className="lead">
        Designed to run <strong>on your firm’s systems, on your firm’s data</strong>—with zero third-party model
        training, strict client-confidentiality controls, and Microsoft Word integration.
      </p>

      {err && <p className="error" role="alert">{err}</p>}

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
        </Routes>
      </main>
    </BrowserRouter>
  )
}
