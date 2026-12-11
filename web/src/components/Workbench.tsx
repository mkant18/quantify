// Phase 4 split-pane document-first workbench: unified input header (paste or drop .pdf/.docx/.txt/.md),
// collapsible Deal Brief bar, annotated document with bidirectional highlight↔finding jumps, and a
// prioritized findings rail with j/k navigation and a collapsed clean-clauses pill.
import { useCallback, useEffect, useMemo, useRef, useState, type DragEvent, type KeyboardEvent, type ReactNode, type RefObject } from 'react'
import {
  fetchHealth, streamReview, uploadDocument,
  type Health, type ReviewClause, type ReviewResponse, type StageEvent,
} from '../api'
import { PATTERN_NOT_CAUSE, buildFindings, degradedStatus, modelLine, type Finding, type FindingGroup, type ReceiptInfo } from '../workbenchModel'
import { FailureBlock, RunBanner } from './PlainBits'
import { RunInspector, type RunState } from './RunInspector'

const CLIENT_SIDES = ['buyer', 'seller', 'customer', 'vendor', 'licensor', 'licensee', 'neutral'] as const

const SCENARIOS: { label: string; clientSide: string; jurisdiction: string; brief: string }[] = [
  {
    label: 'Vendor-side MSA',
    clientSide: 'vendor',
    jurisdiction: 'NY',
    brief: "Cap Vendor's aggregate liability at the fees paid in the twelve months preceding the claim. No uncapped exposure for ordinary breach; any confidentiality or IP-indemnity carve-out must be narrow and mutual.",
  },
  {
    label: 'Customer-side SaaS',
    clientSide: 'customer',
    jurisdiction: 'DE',
    brief: 'Require uncapped liability for data breach and confidentiality breaches, SLA service credits, and termination for material breach with a 30-day cure period. No auto-renewal without 60 days notice.',
  },
  {
    label: 'Software license (licensee)',
    clientSide: 'licensee',
    jurisdiction: 'NY',
    brief: 'Licensee needs source-code escrow, an IP infringement warranty with defend-and-indemnify, and the right to terminate if support SLAs slip for two consecutive months.',
  },
]

const GROUP_TITLES: Record<FindingGroup, string> = {
  defects: 'Defects & brief conflicts',
  wording: 'Unusual wordings',
  precedents: 'Verified analogous precedents',
}

const KIND_BADGE: Record<string, string> = {
  defect: 'Defect',
  brief_conflict: 'Brief conflict',
  unusual_wording: 'Unusual wording',
  precedent: 'Precedent',
}

// ---------- annotated document pane ----------

type Highlight = { start: number; end: number; kind: string; findingId: string; priority: number }

const KIND_PRIORITY: Record<string, number> = { defect: 3, brief_conflict: 3, unusual_wording: 2 }

type Segment = { text: string; hl?: Highlight }

// Split one clause's text into highlighted / plain segments; the highest-priority highlight wins on overlap.
export function clauseSegments(clause: ReviewClause, text: string, findings: Finding[]): Segment[] {
  const hls: Highlight[] = []
  for (const f of findings) {
    if (f.clausePosition !== clause.position) continue
    const priority = KIND_PRIORITY[f.kind]
    if (priority == null) continue // precedents jump to the clause but get no inline highlight
    for (const s of f.spans) {
      const start = Math.max(s.start, clause.start)
      const end = Math.min(s.end, clause.end)
      if (end > start) hls.push({ start, end, kind: f.kind, findingId: f.id, priority })
    }
  }
  const pts = new Set<number>([clause.start, clause.end])
  for (const h of hls) { pts.add(h.start); pts.add(h.end) }
  const sorted = [...pts].sort((a, b) => a - b)
  const out: Segment[] = []
  for (let i = 0; i < sorted.length - 1; i++) {
    const a = sorted[i]
    const b = sorted[i + 1]
    if (b <= a) continue
    let best: Highlight | null = null
    for (const h of hls) {
      if (h.start <= a && h.end >= b && (best == null || h.priority > best.priority)) best = h
    }
    out.push({ text: text.slice(a, b), hl: best ?? undefined })
  }
  return out
}

type PaneProps = {
  text: string
  review: ReviewResponse
  findings: Finding[]
  activeFinding: string | null
  pulseFinding: string | null
  showClean: boolean
  onSelect: (id: string, origin: 'rail' | 'doc') => void
  onToggleClean: () => void
  findingEls: RefObject<Map<string, HTMLElement>>
  spanEls: RefObject<Map<string, HTMLElement[]>>
}

export function ReviewView({ text, review, findings, activeFinding, pulseFinding, showClean, onSelect, onToggleClean, findingEls, spanEls }: PaneProps) {
  const cleanClauses = review.clauses.filter((c) => !c.actionable)
  const sorted = useMemo(() => [...review.clauses].sort((a, b) => a.start - b.start), [review.clauses])

  // j/k keyboard navigation across the findings rail.
  useEffect(() => {
    const onKey = (e: globalThis.KeyboardEvent) => {
      if (e.metaKey || e.ctrlKey || e.altKey) return
      const t = e.target as HTMLElement | null
      if (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.tagName === 'SELECT' || t.isContentEditable)) return
      if (e.key !== 'j' && e.key !== 'k') return
      if (findings.length === 0) return
      e.preventDefault()
      const idx = findings.findIndex((f) => f.id === activeFinding)
      const next = idx === -1
        ? (e.key === 'j' ? 0 : findings.length - 1)
        : (idx + (e.key === 'j' ? 1 : -1) + findings.length) % findings.length
      onSelect(findings[next].id, 'rail')
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [findings, activeFinding, onSelect])

  const renderClause = (c: ReviewClause) => (
    <article key={c.clause_id} id={`sec-${c.position}`} className={`wb-clause ${c.actionable ? 'wb-clause-actionable' : ''}`}>
      <div className="wb-clause-head">
        <span className="wb-anchor">
          {c.section_number != null ? `§ ${c.section_number}` : `Clause ${c.position + 1}`}
          {c.heading ? ` · ${c.heading}` : ''}
        </span>
      </div>
      <p className="wb-clause-text">
        {clauseSegments(c, text, findings).map((seg, i) => {
          const hl = seg.hl
          return hl ? (
            <mark
              key={i}
              className={`hl hl-${hl.kind}${pulseFinding === hl.findingId ? ' pulse' : ''}${activeFinding === hl.findingId ? ' hl-active' : ''}`}
              data-finding={hl.findingId}
              ref={(el) => {
                if (!el) return
                const list = spanEls.current.get(hl.findingId) ?? []
                if (!list.includes(el)) list.push(el)
                spanEls.current.set(hl.findingId, list)
              }}
              role="button"
              tabIndex={0}
              aria-label={`View finding: ${KIND_BADGE[hl.kind] ?? hl.kind}`}
              onClick={() => onSelect(hl.findingId, 'doc')}
              onKeyDown={(e: KeyboardEvent<HTMLElement>) => {
                if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onSelect(hl.findingId, 'doc') }
              }}
            >
              {seg.text}
            </mark>
          ) : (
            <span key={i}>{seg.text}</span>
          )
        })}
      </p>
    </article>
  )

  // Document body: clause articles with plain-text gaps preserved verbatim.
  const body: ReactNode[] = []
  let cursor = 0
  for (const c of sorted) {
    if (c.start > cursor) body.push(<p key={`gap-${cursor}`} className="wb-gap">{text.slice(cursor, c.start)}</p>)
    body.push(renderClause(c))
    cursor = Math.max(cursor, c.end)
  }
  if (cursor < text.length) body.push(<p key="tail" className="wb-gap">{text.slice(cursor)}</p>)

  const groups: FindingGroup[] = ['defects', 'wording', 'precedents']

  return (
    <div className="wb-grid">
      <div className="wb-doc" aria-label="Annotated document">
        {body}
        {review.key_terms?.ok && (
          <details className="card" style={{ marginTop: '1rem' }}>
            <summary>Names, dates and amounts (verbatim)</summary>
            <dl className="key-terms">
              <dt>Parties</dt><dd>{review.key_terms.parties.join('; ') || 'None found'}</dd>
              <dt>Dates</dt><dd>{review.key_terms.dates.map((d) => (d.kind ? `${d.value} (${d.kind})` : d.value)).join('; ') || 'None found'}</dd>
              <dt>Amounts</dt><dd>{review.key_terms.amounts.map((a) => a.value).join('; ') || 'None found'}</dd>
            </dl>
            <p className="muted" style={{ marginBottom: 0 }}>Only terms that appear word for word in the document are shown.</p>
          </details>
        )}
      </div>

      <aside className="wb-rail" aria-label="Prioritized findings">
        <div className="wb-rail-summary">
          <span className="badge badge-muted">{review.summary.clause_count} clauses</span>
          <span className="badge badge-sim">{review.summary.defect_count} defects</span>
          <span className="badge badge-synth">{review.summary.unusual_wording_count} unusual</span>
          <span className="badge badge-real">{review.summary.precedent_count} precedents</span>
        </div>

        {findings.length === 0 && <p className="muted">No actionable findings in this document.</p>}

        {groups.map((g) => {
          const items = findings.filter((f) => f.group === g)
          if (items.length === 0) return null
          return (
            <div key={g} className="wb-rail-group">
              <h4>{GROUP_TITLES[g]}</h4>
              {items.map((f) => (
                <article
                  key={f.id}
                  ref={(el) => { if (el) findingEls.current.set(f.id, el); }}
                  className={`finding-card finding-${f.kind}${activeFinding === f.id ? ' active' : ''}`}
                  role="button"
                  tabIndex={0}
                  aria-pressed={activeFinding === f.id}
                  onClick={() => onSelect(f.id, 'rail')}
                  onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onSelect(f.id, 'rail') } }}
                >
                  <div className="badge-row">
                    <span className={`badge ${f.kind === 'defect' || f.kind === 'brief_conflict' ? 'badge-sim' : f.kind === 'unusual_wording' ? 'badge-synth' : 'badge-real'}`}>
                      {KIND_BADGE[f.kind]}
                    </span>
                    {f.probability != null && <span className="badge badge-muted">p={f.probability.toFixed(2)}</span>}
                    {f.meta && <span className="badge badge-muted">{f.meta}</span>}
                    {f.synthetic && <span className="badge badge-synth">synthetic risk preview</span>}
                  </div>
                  <p className="finding-title">{f.title}</p>
                  <p className="finding-detail">{f.detail}</p>
                </article>
              ))}
            </div>
          )
        })}

        {cleanClauses.length > 0 && (
          <button type="button" className="clean-pill" aria-pressed={showClean} onClick={onToggleClean}>
            {showClean ? 'Hide clean clauses' : `${cleanClauses.length} clean clauses hidden`}
          </button>
        )}
        {showClean && cleanClauses.length > 0 && (
          <ul className="clean-list">
            {cleanClauses.map((c) => (
              <li key={c.clause_id}>
                <button type="button" className="chip" onClick={() => onSelect(`clause-${c.position}`, 'rail')}>
                  {c.section_number != null ? `§ ${c.section_number}` : `Clause ${c.position + 1}`}
                  {c.heading ? ` · ${c.heading}` : ''} — no actionable findings
                </button>
              </li>
            ))}
          </ul>
        )}
        <p className="muted wb-kbd-hint">Keyboard: j / k move between findings, Enter jumps to the evidence span.</p>
      </aside>
    </div>
  )
}

// ---------- workbench surface ----------

// Bidirectional jump state: clicking a finding scrolls to and pulses its evidence span(s); clicking a
// highlight focuses its finding in the rail. Exported so tests exercise the real logic.
export function useFindingJump() {
  const findingEls = useRef(new Map<string, HTMLElement>())
  const spanEls = useRef(new Map<string, HTMLElement[]>())
  const [activeFinding, setActiveFinding] = useState<string | null>(null)
  const [pulseFinding, setPulseFinding] = useState<string | null>(null)

  const select = useCallback((id: string, origin: 'rail' | 'doc') => {
    setActiveFinding(id)
    if (origin === 'rail') {
      // jump into the document and pulse the exact evidence span(s)
      const el = spanEls.current.get(id)?.[0]
      if (el && typeof el.scrollIntoView === 'function') el.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
      else {
        // clean-clause chips locate their clause anchor instead of a highlight
        const m = /^clause-(\d+)$/.exec(id)
        const anchor = m ? document.getElementById(`sec-${m[1]}`) : null
        if (anchor && typeof anchor.scrollIntoView === 'function') anchor.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
      }
      if (spanEls.current.has(id)) {
        setPulseFinding(id)
        window.setTimeout(() => setPulseFinding((p) => (p === id ? null : p)), 1500)
      }
    } else {
      const el = findingEls.current.get(id)
      if (el && typeof el.scrollIntoView === 'function') el.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
    }
  }, [])

  const reset = useCallback(() => { setActiveFinding(null); setPulseFinding(null) }, [])

  return { activeFinding, pulseFinding, select, reset, findingEls, spanEls }
}

export function Workbench() {
  const [text, setText] = useState('')
  const [fileName, setFileName] = useState<string | null>(null)
  const [dragOver, setDragOver] = useState(false)
  const [briefOpen, setBriefOpen] = useState(false)
  const [clientSide, setClientSide] = useState<string>('buyer')
  const [jurisdiction, setJurisdiction] = useState('NY')
  const [briefText, setBriefText] = useState('')
  const [synthetic, setSynthetic] = useState(false) // D47: synthetic risk preview is opt-in, off by default
  const [health, setHealth] = useState<Health | null>(null)
  const [healthFailed, setHealthFailed] = useState(false)
  const [loading, setLoading] = useState(false)
  const [stages, setStages] = useState<StageEvent[]>([])
  const [warnings, setWarnings] = useState<string[]>([])
  const [review, setReview] = useState<ReviewResponse | null>(null)
  const [err, setErr] = useState<unknown>(null)

  const { activeFinding, pulseFinding, select: selectFinding, reset: resetJump, findingEls, spanEls } = useFindingJump()
  const [showClean, setShowClean] = useState(false)

  useEffect(() => {
    fetchHealth().then(setHealth, () => setHealthFailed(true))
  }, [])

  const degraded = degradedStatus(health, healthFailed)
  const findings = useMemo(() => (review ? buildFindings(review).findings : []), [review])

  const addWarning = (m: string) => setWarnings((p) => (p.includes(m) ? p : [...p, m]))

  const acceptFile = async (file: File) => {
    const ext = file.name.slice(file.name.lastIndexOf('.')).toLowerCase()
    if (!['.pdf', '.docx', '.txt', '.md'].includes(ext)) {
      setErr(new Error(`Unsupported file type "${ext || file.name}". Use .pdf, .docx, .txt or .md.`))
      return
    }
    try {
      const content = ext === '.txt' || ext === '.md' ? await file.text() : (await uploadDocument(file)).text
      setText(content)
      setFileName(file.name)
      setReview(null)
      setErr(null)
      setStages([])
      setWarnings([])
    } catch (e) {
      setErr(e)
    }
  }

  const onDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault()
    setDragOver(false)
    const file = e.dataTransfer.files?.[0]
    if (file) void acceptFile(file)
  }

  const run = async () => {
    if (!text.trim() || loading) return
    setLoading(true)
    setErr(null)
    setReview(null)
    setStages([])
    setWarnings([])
    resetJump()
    try {
      await streamReview(
        {
          text,
          filename: fileName ?? undefined,
          brief: briefText || undefined,
          client_side: clientSide,
          jurisdiction,
          include_synthetic_risk: synthetic,
        },
        {
          onStage: (e) => setStages((p) => [...p, e]),
          onWarning: addWarning,
          onComplete: (r) => {
            setReview(r)
            for (const w of r.warnings ?? []) addWarning(w)
          },
        },
      )
    } catch (e) {
      setErr(e)
    } finally {
      setLoading(false)
    }
  }

  const receipt: ReceiptInfo | null = review?.run_id
    ? {
        runId: review.run_id,
        runtimeMode: review.runtime_mode,
        models: modelLine(health),
        costUsd: review.spend?.cost_usd ?? null,
        seconds: review.trace?.ms_total != null ? review.trace.ms_total / 1000 : null,
      }
    : null

  const runState: RunState = {
    running: loading,
    stages,
    receipt,
    trace: review?.trace ?? null,
    fallbackReason: review?.trace?.fallback_reason ?? null,
    error: null,
  }

  return (
    <section className="workbench">
      <div className="card wb-input">
        <div className="toolbar">
          <label className="file-upload">
            Load .pdf / .docx / .txt / .md:
            <input
              type="file"
              accept=".pdf,.docx,.txt,.md"
              onChange={(e) => {
                const f = e.target.files?.[0]
                if (f) void acceptFile(f)
                e.target.value = ''
              }}
            />
          </label>
          <label className="synthetic-toggle">
            <input type="checkbox" checked={synthetic} onChange={(e) => setSynthetic(e.target.checked)} />
            Simulated Risk Preview (Synthetic)
          </label>
        </div>

        <div
          className={`dropzone${dragOver ? ' drag-over' : ''}`}
          onDragOver={(e) => { e.preventDefault(); setDragOver(true) }}
          onDragLeave={() => setDragOver(false)}
          onDrop={onDrop}
        >
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            rows={9}
            aria-label="Contract text"
            placeholder="Paste contract text here, or drag and drop a .pdf / .docx / .txt / .md file. Clause types are detected automatically — a single clause and a full contract both work."
          />
          {fileName && <p className="muted" style={{ margin: '0.4rem 0 0' }}>Loaded: {fileName}</p>}
        </div>

        <details
          className="deal-brief"
          open={briefOpen}
          onToggle={(e) => setBriefOpen((e.target as HTMLDetailsElement).open)}
        >
          <summary>Deal Brief &amp; playbook (optional)</summary>
          <div className="toolbar" style={{ flexWrap: 'wrap' }}>
            <label>
              Client side
              <select value={clientSide} onChange={(e) => setClientSide(e.target.value)}>
                {CLIENT_SIDES.map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </label>
            <label>
              Jurisdiction
              <input value={jurisdiction} onChange={(e) => setJurisdiction(e.target.value)} style={{ width: '6rem' }} />
            </label>
          </div>
          <label htmlFor="brief-text" style={{ marginTop: '0.5rem' }}>Brief / playbook</label>
          <textarea
            id="brief-text"
            value={briefText}
            onChange={(e) => setBriefText(e.target.value)}
            rows={3}
            placeholder="What does your client insist on? Defect checks read the brief alongside the document."
          />
          <div className="presets">
            <span className="presets-label">Realistic scenarios:</span>
            {SCENARIOS.map((s) => (
              <button
                key={s.label}
                type="button"
                className="chip"
                onClick={() => { setClientSide(s.clientSide); setJurisdiction(s.jurisdiction); setBriefText(s.brief); setBriefOpen(true) }}
              >
                {s.label}
              </button>
            ))}
          </div>
        </details>

        <div className="actions-row">
          <button type="button" className="primary" onClick={run} disabled={!text.trim() || loading}>
            {loading ? 'Reviewing…' : 'Review document'}
          </button>
          {(text || review) && (
            <button
              type="button"
              onClick={() => { setText(''); setFileName(null); setReview(null); setErr(null); setStages([]); setWarnings([]); resetJump() }}
            >
              Clear
            </button>
          )}
          {degraded.degraded && <span className="degraded-pill" role="status">⚠ {degraded.reason}</span>}
        </div>
      </div>

      <RunInspector run={runState} review={review} />

      {err != null && (
        <>
          {(err as { plain?: { headline: string; text: string; next?: string | null } }).plain && (
            <RunBanner run={(err as { plain: { headline: string; text: string; next?: string | null } }).plain} />
          )}
          <FailureBlock err={err} />
        </>
      )}

      {warnings.map((w) => (
        <div key={`warning-${w}`} className="notice-fake" role="note">{w}</div>
      ))}

      {review?.synthetic_risk_notice && (
        <div className="notice-fake synthetic-banner" role="note">
          {review.synthetic_risk_notice}
          <p className="pattern-note">{PATTERN_NOT_CAUSE}</p>
        </div>
      )}

      {review && review.defect_status?.status !== 'completed' && review.defect_status?.status !== 'skipped' && (
        <RunBanner run={{
          headline: 'Defect checks were not completed',
          text: review.defect_status?.detail ?? `Defect status: ${review.defect_status?.status ?? 'unknown'}.`,
          next: 'Segmentation, wording and precedent checks are unaffected.',
        }} />
      )}

      {review && <ReviewView
        text={text}
        review={review}
        findings={findings}
        activeFinding={activeFinding}
        pulseFinding={pulseFinding}
        showClean={showClean}
        onSelect={selectFinding}
        onToggleClean={() => setShowClean((v) => !v)}
        findingEls={findingEls}
        spanEls={spanEls}
      />}
    </section>
  )
}
