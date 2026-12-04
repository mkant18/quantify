import { useState, type ReactNode } from 'react'
import { callApi, pct, usd, type ClauseTrace, type PatternDetail, type Plain, type RetrievalStatus, type Score } from '../api'
import { readRetrievalStatus, referenceSearchText, stepLabel } from '../clientPlain'

// Shown under the made-up-figures notice, never in place of it.
const PATTERN_NOT_CAUSE = 'The figures show a pattern across contracts, not that this clause causes disputes or losses.'

// Default layer: server-written plain wording, shown as given. Everything else sits one click away in <details>.
function Layered({ plain, heading, trace, abstained, referenceText, children }: { plain: Plain; heading?: string | null; trace?: ClauseTrace; abstained?: boolean; referenceText: string; children: ReactNode }) {
  const fp = trace?.sha256?.slice(0, 12)
  return (
    <article className={abstained ? 'flag abstained' : 'flag'}>
      {heading && <p className="muted" style={{ marginTop: 0 }}><strong>{heading}</strong></p>}
      <div className="plain-head">
        <p role="heading" aria-level={3} className="plain-headline">{plain.headline}</p>
        {plain.confidence && <span className="conf-chip">Confidence: {plain.confidence}</span>}
      </div>
      <p className="plain-text">{plain.text}</p>
      {plain.precedent_note && <p role="note" className="muted" style={{ marginTop: 0 }}>{plain.precedent_note}</p>}
      {referenceText && <p className="muted" style={{ marginTop: 0 }}>{referenceText}</p>}
      {plain.notice && <div role="note" className="notice-fake">{plain.notice}</div>}
      {plain.notice && <p className="pattern-note">{PATTERN_NOT_CAUSE}</p>}
      <details className="layer-detail">
        <summary>Show the detail and how we got here</summary>
        {children}
        {trace && trace.steps.length > 0 && (
          <>
            <h4>How we got here</h4>
            <ol className="trace-steps">{trace.steps.map((s, i) => <li key={i}>{stepLabel(s)}</li>)}</ol>
          </>
        )}
        {trace && (
          <p className="muted">Run reference: {trace.run_id}{fp ? `. Clause fingerprint: ${fp}` : ''}</p>
        )}
      </details>
    </article>
  )
}

function IntervalBar({ lo, mid, hi, maxVal }: { lo: number; mid: number; hi: number; maxVal: number }) {
  const scale = Math.max(maxVal, hi * 1.15, 1e-6)
  const left = Math.max(0, Math.min(100, (lo / scale) * 100))
  const width = Math.max(2, Math.min(100 - left, ((hi - lo) / scale) * 100))
  const pt = Math.max(0, Math.min(100, (mid / scale) * 100))
  return (
    <div className="ci-track" aria-hidden="true">
      <div className="ci-range" style={{ left: `${left}%`, width: `${width}%` }} />
      <div className="ci-point" style={{ left: `${pt}%` }} />
    </div>
  )
}

function PrecedentsList({ precedents }: { precedents?: Score['precedents'] }) {
  if (!precedents || precedents.length === 0) return null
  return (
    <div className="precedents-block" style={{ marginTop: '0.75rem' }}>
      <h4>Retrieved reference comparisons</h4>
      <p className="muted" style={{ marginTop: 0 }}>
        Retrieval similarity helps find reviewed material; it is not a legal relevance score or an estimate of this draft’s litigation risk.
      </p>
      {precedents.map((p) => {
        const limitations = Array.isArray(p.limitations)
          ? p.limitations
          : typeof p.limitations === 'string' && p.limitations.trim() ? [p.limitations] : []
        return (
        <div key={`${p.case_key}:${p.reference_clause?.clause_id ?? ''}`} className="metric-box" style={{ marginBottom: '0.5rem' }}>
          <div className="badge-row">
            <span className="badge badge-muted">
              {p.relationship === 'analogous_different_agreement' && p.different_agreement
                ? 'Analogous case · different agreement'
                : p.different_agreement ? 'Different agreement' : 'Agreement not marked different'}
            </span>
            <span className="badge badge-sim">{p.retrieval_basis === 'reviewed_mechanism_embedding' ? 'reviewed-mechanism similarity' : 'retrieval similarity'} {p.similarity.toFixed(2)}</span>
            <span className="badge badge-muted">{p.clause_type}</span>
          </div>
          <strong>{p.case_name}</strong>
          {p.court && <div className="muted">{p.court}{p.decision_date ? ` · ${p.decision_date}` : ''}</div>}
          {p.holding && <p style={{ margin: '0.35rem 0' }}>{p.holding}</p>}
          {p.reference_clause && (
            <details style={{ marginTop: '0.5rem' }}>
              <summary>Reviewed reference clause ({p.reference_clause.clause_id})</summary>
              <blockquote>{p.reference_clause.text}</blockquote>
              {(p.comparison_scope === 'reviewed_reference_clause' || p.similarity_basis || p.material_differences) && (
                <div className="card-subtle">
                  <strong>Stored review notes about this reference clause</strong>
                  {p.draft_analysis === false && <p>The submitted draft was not separately reviewed; these notes describe the displayed reference clause.</p>}
                  {p.similarity_basis && <p>{p.similarity_basis}</p>}
                  {p.material_differences && <p>Material differences recorded in that review: {p.material_differences}</p>}
                  {p.draft_analysis && <p className="error">This result is marked as draft-specific analysis.</p>}
                </div>
              )}
            </details>
          )}
          <div className="muted" style={{ marginTop: '0.5rem' }}>
            <strong>Sources</strong>
            {p.sources?.length ? (
              <ul>{p.sources.map((source, i) => (
                <li key={`${source.url}-${i}`}>
                  {/^https?:\/\//i.test(source.url)
                    ? <a href={source.url} target="_blank" rel="noreferrer">{source.title ?? source.url}</a>
                    : source.title ?? 'Source URL unavailable'}
                  {source.kind ? ` · ${source.kind}` : ''}
                </li>
              ))}</ul>
            ) : <p>No source links were supplied for this result.</p>}
          </div>
          <div className="muted">
            <strong>Limitations</strong>
            <ul>
              {(limitations.length ? limitations : ['This selected set of reviewed comparisons does not show how often disputes occur and cannot estimate litigation risk for this draft.'])
                .map((limitation, i) => <li key={i}>{limitation}</li>)}
            </ul>
          </div>
        </div>
        )
      })}
    </div>
  )
}

export function FlagCard({
  res,
  heading,
  trace,
  retrievalStatus,
}: {
  res: Score
  heading?: string | null
  trace?: ClauseTrace
  retrievalStatus?: RetrievalStatus
}) {
  const [detail, setDetail] = useState<PatternDetail | null>(null)
  const [loadingProv, setLoadingProv] = useState(false)
  const [provErr, setProvErr] = useState('')
  const plain = res.plain
  const search = readRetrievalStatus(retrievalStatus ?? res.retrieval_status ?? plain?.retrieval_status)
  const referenceText = referenceSearchText(search, Boolean(res.precedents?.length), Boolean(plain?.precedent_note))

  if (!res.matched || !res.rate) {
    const msg = (
      <>
        <p>{res.message ?? 'No known clause pattern matched this text closely enough.'}</p>
        <PrecedentsList precedents={res.precedents} />
      </>
    )
    if (plain) return <Layered plain={plain} heading={heading} trace={trace} referenceText={referenceText} abstained>{msg}</Layered>
    return (
      <article className="flag abstained">
        {heading && <p className="muted"><strong>{heading}</strong></p>}
        {referenceText && <p className="muted">{referenceText}</p>}
        {msg}
      </article>
    )
  }

  const toggleProvenance = async () => {
    if (detail) {
      setDetail(null)
      return
    }
    if (res.pattern_id == null) return
    setLoadingProv(true)
    setProvErr('')
    try {
      const d = await callApi<PatternDetail>(`/patterns/${res.pattern_id}`)
      setDetail(d)
    } catch (e) {
      setProvErr(String(e))
    } finally {
      setLoadingProv(false)
    }
  }

  const body = (
    <>
      <div className="badge-row">
        <span className={`badge ${res.matching_method === 'embedding' || res.matching_method === 'type_only' ? 'badge-real' : 'badge-synth'}`}>
          {res.matching_method === 'embedding' ? 'REAL WORDING FAMILY (CUAD)' : res.matching_method === 'type_only' ? 'TYPE ONLY, WORDING NOT COMPARED' : 'KEYWORD MATCH (LAST RESORT)'}
        </span>
        {res.similarity != null && (
          <span className="badge badge-sim">
            cosine similarity {res.similarity.toFixed(2)}
            {res.margin != null ? ` (+${res.margin.toFixed(2)} margin)` : ''}
          </span>
        )}
        {res.verification && (
          <span className={`badge ${res.verification.status === 'verified' ? 'badge-real' : res.verification.status === 'divergent' ? 'badge-synth' : 'badge-muted'}`}>
            {res.verification.status === 'verified'
              ? 'Legal-BERT and Jev agree'
              : res.verification.status === 'divergent'
                ? 'Jev differs: review'
                : res.matching_method === 'keyword' ? 'Keyword fallback' : 'Cross-check incomplete'}
          </span>
        )}
        {res.encoder_classification && (
          <span className="badge badge-muted">
            {res.encoder_classification.backend}: {res.encoder_classification.label} ({(res.encoder_classification.score * 100).toFixed(0)}%)
          </span>
        )}
        {res.model_run?.startsWith('SYNTHETIC') && (
          <span className="badge badge-synth">SYNTHETIC OUTCOMES</span>
        )}
        {res.unusual_wording && <span className="badge badge-synth">UNUSUAL WORDING</span>}
      </div>

      <h3>Flag: {res.pattern_label ?? `${res.clause_type} (${res.pattern_id})`}</h3>
      {res.similarity != null && (
        <p className="muted" style={{ marginTop: 0 }}>
          Closest wording family, cosine similarity {res.similarity.toFixed(2)}.
          {res.unusual_wording && ' This wording is unlike any known family of its type, so the figures below may not apply.'}
        </p>
      )}
      {res.verification && (
        <p className="muted">
          {res.verification.summary}
        </p>
      )}
      {res.explanation && <p>{res.explanation}</p>}
      <PrecedentsList precedents={res.precedents} />

      {res.exemplar && (
        <details>
          <summary>Most typical clause in this family (CUAD)</summary>
          <blockquote>{res.exemplar}</blockquote>
        </details>
      )}

      {res.pattern_id != null && (
        <div style={{ margin: '0.75rem 0' }}>
          <button
            type="button"
            className="chip"
            aria-expanded={Boolean(detail)}
            onClick={toggleProvenance}
            disabled={loadingProv}
          >
            {loadingProv
              ? 'Loading provenance…'
              : detail
                ? 'Hide underlying CUAD contracts'
                : 'Inspect underlying CUAD contracts (provenance)'}
          </button>
          {provErr && <p className="error" role="alert">{provErr}</p>}
          {detail && (
            <div className="card-subtle">
              <h4 style={{ marginTop: 0 }}>
                Source clauses in this wording family ({detail.members.length} shown of {detail.pattern.member_count})
              </h4>
              {detail.members.length === 0 ? (
                <p className="muted">No member clauses recorded in this mode.</p>
              ) : (
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Contract (CUAD / SEC)</th>
                        <th>Similarity</th>
                        <th>Clause excerpt</th>
                      </tr>
                    </thead>
                    <tbody>
                      {detail.members.slice(0, 6).map((m) => (
                        <tr key={m.clause_id}>
                          <td>
                            <strong>{m.contract_title}</strong>
                            {m.governing_law && <div className="muted">{m.governing_law}</div>}
                          </td>
                          <td>{m.similarity.toFixed(3)}</td>
                          <td>{m.text.length > 260 ? m.text.slice(0, 260) + '…' : m.text}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {res.model_run?.startsWith('SYNTHETIC') && (
        <p className="synthetic">
          <strong>SYNTHETIC outcomes.</strong> The rate and loss below are fitted to simulated disputes, not real ones. The wording family above is real.
        </p>
      )}

      <div className="metrics-grid">
        <div className="metric-box">
          <div className="metric-title">Dispute rate</div>
          <div className="metric-value">{pct(res.rate.per_contract_year)} / contract-yr</div>
          <div className="metric-sub">
            Dispute rate {pct(res.rate.per_contract_year)} per contract-year (90% interval{' '}
            {pct(res.rate.interval_90[0])} to {pct(res.rate.interval_90[1])}).
          </div>
          <IntervalBar
            lo={res.rate.interval_90[0]}
            mid={res.rate.per_contract_year}
            hi={res.rate.interval_90[1]}
            maxVal={Math.max(0.15, res.rate.interval_90[1] * 1.2)}
          />
        </div>

        {res.severity?.median != null && res.severity.interval_90 && (
          <div className="metric-box">
            <div className="metric-title">Estimated exposure (median loss)</div>
            <div className="metric-value">{usd(res.severity.median)}</div>
            <div className="metric-sub">
              Median loss {usd(res.severity.median)} (90% interval {usd(res.severity.interval_90[0])} to{' '}
              {usd(res.severity.interval_90[1])}).
            </div>
            <IntervalBar
              lo={res.severity.interval_90[0]}
              mid={res.severity.median}
              hi={res.severity.interval_90[1]}
              maxVal={res.severity.interval_90[1] * 1.2}
            />
          </div>
        )}
      </div>

      {res.alternatives && res.alternatives.length > 0 && (
        <details>
          <summary>Alternative wording families in {res.clause_type} ({res.alternatives.length})</summary>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Wording family</th>
                  <th>Clauses</th>
                  <th>Rate (90% CI)</th>
                  <th>Median loss</th>
                </tr>
              </thead>
              <tbody>
                {res.alternatives.map((a) => (
                  <tr key={a.pattern_id}>
                    <td>{a.label}</td>
                    <td>{a.member_count}</td>
                    <td>
                      {pct(a.rate_per_contract_year)} ({pct(a.rate_interval_90[0])}–{pct(a.rate_interval_90[1])})
                    </td>
                    <td>{a.severity_median != null ? usd(a.severity_median) : 'n/a'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}

      <p className="muted">Adjusted for: {res.covariates_adjusted?.join(', ') || 'nothing'}.</p>
      <h4>Caveats</h4>
      <ul className="caveats-list">{res.caveats?.map((c) => <li key={c}>{c}</li>)}</ul>
      <p className="muted">
        Sources: {res.sources?.disputes} disputes, {res.sources?.contracts} contracts.
        {res.model_run && ` Model run: ${res.model_run}.`}
      </p>
    </>
  )

  const head = heading ? `Section: ${heading}` : null
  if (plain) return <Layered plain={plain} heading={head} trace={trace} referenceText={referenceText}>{body}</Layered>
  return (
    <article className="flag">
      {head && <p className="muted" style={{ marginTop: 0 }}><strong>{head}</strong></p>}
      {referenceText && <p className="muted">{referenceText}</p>}
      {body}
    </article>
  )
}
