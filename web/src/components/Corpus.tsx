// "Corpus & Evidence" surface: the old Wording Explorer, Graph and Review Queue tabs folded into one
// route with sub-view switching (?view=wording|graph|queue). Legacy URLs redirect here from App.tsx.
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import {
  callApi, getReviewToken, pct, setReviewToken, usd,
  type Overview, type PatternDetail, type PatternSummary, type ReviewItem, type ReviewSummary,
} from '../api'
import { GraphView } from './GraphView'
import { FailureBlock } from './PlainBits'

type View = 'wording' | 'graph' | 'queue'

const VIEWS: { id: View; label: string }[] = [
  { id: 'wording', label: 'Wording Explorer' },
  { id: 'graph', label: 'Graph' },
  { id: 'queue', label: 'Review Queue' },
]

export function Corpus() {
  const [params, setParams] = useSearchParams()
  const raw = params.get('view')
  const view: View = raw === 'graph' || raw === 'queue' ? raw : 'wording'
  const setView = (v: View) => {
    const next = new URLSearchParams(params)
    if (v === 'wording') next.delete('view')
    else next.set('view', v)
    setParams(next)
  }

  return (
    <section>
      <div className="segmented" role="tablist" aria-label="Corpus and evidence views" style={{ marginBottom: '1rem' }}>
        {VIEWS.map((v) => (
          <button
            key={v.id}
            type="button"
            role="tab"
            aria-selected={view === v.id}
            className={view === v.id ? 'active' : ''}
            onClick={() => setView(v.id)}
          >
            {v.label}
          </button>
        ))}
      </div>
      {view === 'wording' && <WordingExplorer />}
      {view === 'graph' && <GraphView />}
      {view === 'queue' && <ReviewQueue />}
    </section>
  )
}

function WordingExplorer() {
  const [searchParams, setSearchParams] = useSearchParams()
  const clauseType = searchParams.get('clause_type') ?? ''
  const setClauseType = (ct: string) => {
    const next = new URLSearchParams(searchParams)
    if (ct) next.set('clause_type', ct)
    else next.delete('clause_type')
    setSearchParams(next)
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
    <>
      <h2>Wording Explorer &amp; Comparison</h2>
      <p className="lead">
        Browse real CUAD wording families (clauses clustered by semantic similarity), inspect their underlying
        SEC-filed contracts, and compare two wordings side-by-side.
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
    </>
  )
}

function ReviewQueue() {
  const [searchParams, setSearchParams] = useSearchParams()
  const rawStatus = searchParams.get('status')
  const status: 'proposed' | 'approved' | 'rejected' | 'edited' =
    rawStatus === 'approved' || rawStatus === 'rejected' || rawStatus === 'edited' ? rawStatus : 'proposed'
  const setStatus = (st: 'proposed' | 'approved' | 'rejected' | 'edited') => {
    const next = new URLSearchParams(searchParams)
    if (st === 'proposed') next.delete('status')
    else next.set('status', st)
    setSearchParams(next)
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
    <>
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
    </>
  )
}
