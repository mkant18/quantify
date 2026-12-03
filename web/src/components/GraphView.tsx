import { useEffect, useMemo, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react'
import { callApi, pct, usd } from '../api'

type Kind = 'type' | 'family' | 'contract' | 'dispute'
type Litigation = {
  contract_id: number
  case_name: string
  docket: string | null
  reported_docket?: string
  docket_url: string | null
  procedural_status: string
  decision_summary: string
  final_amount_status: string
  sources: { url: string; title: string; kind: string }[]
  judicial_language: { quote: string; source_url: string; locator: string }[]
  amounts: { value: string; currency: string; kind: string; is_final: boolean; source_url: string; description: string }[]
  limitations: string[]
  relationship?: string
  agreement_scope?: string
  docket_verification?: string
}
type Analogy = {
  case_key: string
  case_name: string
  docket: string | null
  citation?: string
  decision_date: string
  revision_date?: string
  issue: string
  holding: string
  posture: string
  finality: string
  limitations: string
  sources: { url: string; title: string; kind: string; locator?: string }[]
  judicial_language: Litigation['judicial_language']
  amounts: { value: number | string; currency: string; kind: string; status: string; approximate?: boolean; source_url: string; basis: string }[]
  contract_id: number
  clause_id: number
  clause_type: string
  clause_quote: string
  similarity_basis: string
  material_differences: string
}
type GNode = {
  id: string
  kind: Kind
  label: string
  clause_type?: string
  member_count?: number
  exemplar?: string | null
  model_run?: string | null
  rate?: number
  rate_interval_90?: number[]
  severity_median?: number | null
  governing_law?: string | null
  source?: string
  is_corpus?: boolean
  forum?: string | null
  litigation?: Litigation[]
  analogies?: Analogy[]
  research?: {
    status: string
    searched_at: string
    queries: string[]
    search_notes: string
    federal_search?: {
      rows_scanned: number
      party_caption_hits: number
      filing_date_range: string
      limitation: string
    } | null
    deep_pass?: {
      assessment: string
      search_notes: string
      remaining_gap: string
      next_action: string
      search_steps: { query: string; channel: string; result_urls: string[]; observation: string }[]
      sources_examined: { url: string; title: string; locator: string; observation: string }[]
      batch_response_receipts?: { request_group: string; observation: string; result_urls: string[] }[]
    } | null
    leads: { case_name: string; match_status: string; identity_evidence: string; sources: Litigation['sources'] }[]
  }
}
type GEdge = {
  source: string
  target: string
  kind: 'has_family' | 'member' | 'attribution' | 'litigation' | 'analogy'
  clause_id?: number
  clause_type?: string
  clauses?: number
  similarity?: number
  status?: string
  role?: string
  confidence?: number | null
  judge?: string
  evidence?: string
}
type Graph = { nodes: GNode[]; edges: GEdge[]; meta: {
  repo: string
  disputes_total: number
  litigation_research?: Record<string, number>
  actual_contract_links?: number
  research_contracts_total?: number
  expanded_search_contracts?: number
  federal_contracts_checked?: number
  relationship_counts?: Record<string, number>
  analogous_cases?: number
  analogous_clause_links?: number
  analogous_contracts?: number
} }
type Link = { node: GNode; edge: GEdge }
type Placed = { node: GNode; x: number; y: number; r: number; angle?: number }

const W = 820
const FOCUS_H = 660
const RING_CAP = 60 // most neighbours drawn round a focused node; the side list always has them all
const KIND_LABEL: Record<Kind, string> = { type: 'Clause type', family: 'Wording family', contract: 'Contract', dispute: 'Dispute' }
const KIND_ORDER: Kind[] = ['type', 'family', 'contract', 'dispute']

// A family's label repeats its clause type; drop it only where the surrounding view already says the type.
const short = (n: GNode, type?: string) =>
  n.kind !== 'family' ? n.label : n.clause_type === type ? n.label.replace(`${type}: wording `, '') : n.label.replace(/^(.*): wording (.*)$/, '$2, $1')
const clip = (s: string, n: number) => (s.length > n ? s.slice(0, n - 1) + '…' : s)
const weight = (l: Link) => l.edge.clauses ?? l.node.member_count ?? 0
const famR = (n: GNode) => Math.min(11, 2.5 + Math.sqrt(n.member_count ?? 1) * 0.75)
const baseR = (n: GNode) => (n.kind === 'type' ? 15 : n.kind === 'family' ? famR(n) : 6)
const reviewed = (e: GEdge) => e.status === 'approved' || e.status === 'edited'

function describe(l: Link): string {
  const e = l.edge
  if (e.kind === 'member') return `${e.clauses} clause${e.clauses === 1 ? '' : 's'}, similarity ${e.similarity?.toFixed(2)}`
  if (e.kind === 'attribution')
    return `${reviewed(e) ? `${e.status} by a reviewer` : `${e.judge}-proposed, not reviewed`}; role ${e.role}; confidence ${e.confidence ?? 'n/a'}`
  if (e.kind === 'litigation') return 'Actual agreement identified in primary sources; clause causation not adjudicated here'
  if (e.kind === 'analogy') return `Clause analogy: ${e.clause_type}; different agreement and parties; research judgment`
  return ''
}

function Shape({ kind, r }: { kind: Kind; r: number }) {
  if (kind === 'type') {
    const pts = Array.from({ length: 6 }, (_, i) => {
      const a = (Math.PI / 3) * i + Math.PI / 6
      return `${(r * Math.cos(a)).toFixed(1)},${(r * Math.sin(a)).toFixed(1)}`
    }).join(' ')
    return <polygon points={pts} />
  }
  if (kind === 'contract') return <rect x={-r} y={-r} width={2 * r} height={2 * r} rx={1.5} />
  if (kind === 'dispute') return <rect x={-r} y={-r} width={2 * r} height={2 * r} rx={1} transform="rotate(45)" />
  return <circle r={r} />
}

function mapLayout(g: Graph, adj: Map<string, Link[]>) {
  const placed: Placed[] = []
  const at = new Map<string, { x: number; y: number }>()
  const titles: { id: string; x: number; y: number; text: string }[] = []
  const types = g.nodes
    .filter((n) => n.kind === 'type')
    .map((t) => ({
      t,
      fams: (adj.get(t.id) ?? []).filter((l) => l.node.kind === 'family').map((l) => l.node)
        .sort((a, b) => (b.member_count ?? 0) - (a.member_count ?? 0)),
    }))
    .sort((a, b) => b.fams.length - a.fams.length)
  const put = (node: GNode, x: number, y: number) => { placed.push({ node, x, y, r: baseR(node) }); at.set(node.id, { x, y }) }
  // Pack clusters into rows by their size, so large and small clause types each get the room they need.
  const size = (n: number) => 30 + 12 * Math.sqrt(n) + 34
  const rows: (typeof types)[] = []
  let used = W
  for (const c of types) {
    if (used + 2 * size(c.fams.length) > W) { rows.push([]); used = 0 }
    rows[rows.length - 1].push(c)
    used += 2 * size(c.fams.length)
  }
  let top = 0
  for (const row of rows) {
    const rowR = Math.max(...row.map((c) => size(c.fams.length)))
    const gap = (W - row.reduce((a, c) => a + 2 * size(c.fams.length), 0)) / (row.length + 1)
    let x = 0
    for (const { t, fams } of row) {
      const R = size(fams.length)
      const cx = x + gap + R
      const cy = top + 30 + rowR
      x = cx + R
      titles.push({ id: t.id, x: cx, y: top + 20, text: `${t.label} (${fams.length})` })
      put(t, cx, cy)
      // Sunflower spiral: largest families nearest the hub.
      fams.forEach((f, j) => {
        const rad = 30 + 12 * Math.sqrt(j + 0.5)
        const a = j * 2.39996
        put(f, cx + rad * Math.cos(a), cy + rad * Math.sin(a))
      })
      // Disputes sit just outside the cluster, on the side of the family they are linked to.
      let k = 0
      fams.forEach((f) => {
        const fp = at.get(f.id)!
        for (const l of adj.get(f.id) ?? []) {
          if (l.node.kind !== 'dispute' || at.has(l.node.id)) continue
          const a = Math.atan2(fp.y - cy, fp.x - cx) + (k % 2 ? 1 : -1) * 0.16 * Math.ceil(k / 2)
          k++
          put(l.node, cx + (R - 12) * Math.cos(a), cy + (R - 12) * Math.sin(a))
        }
      })
    }
    top += 30 + 2 * rowR
  }
  const actualLinks = g.edges.filter((edge) => edge.kind === 'litigation' || edge.kind === 'analogy')
  const actualIds = [...new Set(actualLinks.flatMap((edge) => [edge.source, edge.target]))]
    .filter((id) => !at.has(id))
  if (actualIds.length) {
    titles.push({ id: 'actual-litigation', x: W / 2, y: top + 20, text: 'Agreement evidence and separately labeled clause analogies' })
    const nodeById = new Map(g.nodes.map((node) => [node.id, node]))
    actualIds.forEach((id, i) => {
      const node = nodeById.get(id)
      if (node) put(node, 65 + (i % 6) * 135, top + 60 + Math.floor(i / 6) * 65)
    })
    top += 95 + Math.floor((actualIds.length - 1) / 6) * 65
  }
  const edges = g.edges.filter((e) => e.kind !== 'member' && at.has(e.source) && at.has(e.target))
  return { placed, at, edges, titles, hidden: 0, h: Math.max(top, 200) }
}

function focusLayout(center: GNode, links: Link[]) {
  // Disputes before contracts, so the few dispute links are never the ones the ring cap drops.
  const order: Kind[] = ['type', 'dispute', 'family', 'contract']
  const sorted = [...links].sort((a, b) => order.indexOf(a.node.kind) - order.indexOf(b.node.kind) || weight(b) - weight(a))
  const shown = sorted.slice(0, RING_CAP)
  const placed: Placed[] = [{ node: center, x: W / 2, y: FOCUS_H / 2, r: 20 }]
  const at = new Map([[center.id, { x: W / 2, y: FOCUS_H / 2 }]])
  shown.forEach((l, i) => {
    const a = -Math.PI / 2 + (2 * Math.PI * i) / Math.max(shown.length, 1)
    const x = W / 2 + 175 * Math.cos(a)
    const y = FOCUS_H / 2 + 175 * Math.sin(a)
    placed.push({ node: l.node, x, y, r: Math.min(8, baseR(l.node)), angle: a })
    at.set(l.node.id, { x, y })
  })
  return { placed, at, edges: shown.map((l) => l.edge), titles: [], hidden: sorted.length - shown.length, h: FOCUS_H }
}

function AnalogousEvidence({ records }: { records: Analogy[] }) {
  const first = records[0]
  if (!first) return null
  return <div>
    <h4>Analogous litigation · different agreement</h4>
    <p>These clause comparisons are research judgments. They do not establish that the CUAD parties litigated, that a clause is defective, or that this ruling governs their agreement.</p>
    <p>Docket: {first.docket || 'not stated in reviewed source'} · Decision: {first.decision_date}</p>
    {first.revision_date && <p>Revised opinion: {first.revision_date}</p>}
    {first.citation && <p>Citation: {first.citation}</p>}
    <p><strong>Issue:</strong> {first.issue}</p>
    <p>{first.holding}</p><p><strong>Posture:</strong> {first.posture}</p>
    <p><strong>Final outcome limits:</strong> {first.finality}</p>
    {first.amounts.length === 0 && <p>No monetary outcome established by the reviewed sources.</p>}
    {first.amounts.map((amount, i) => <p key={i}>
      <strong>{amount.approximate ? 'About ' : ''}{amount.currency} {Number(amount.value).toLocaleString(undefined, { maximumFractionDigits: 2 })} — {amount.kind.replaceAll('_', ' ')} ({amount.status.replaceAll('_', ' ')})</strong>. {amount.basis}{' '}
      <a href={amount.source_url} target="_blank" rel="noreferrer">Amount source</a>
    </p>)}
    <p className="muted">Amounts can overlap and are not additive. An award is not proof of payment.</p>
    {first.judicial_language.map((quote, i) => <blockquote key={i}>{quote.quote}
      <footer><a href={quote.source_url} target="_blank" rel="noreferrer">Judicial language · {quote.locator}</a></footer>
    </blockquote>)}
    <ul>{first.sources.map((source, i) => <li key={i}>
      <a href={source.url} target="_blank" rel="noreferrer">{source.title || source.url}</a> · {source.locator}
    </li>)}</ul>
    <p>{first.limitations}</p>
    {records.map((record) => <details key={record.clause_id}>
      <summary>Compare {record.clause_type} · contract {record.contract_id}, clause {record.clause_id}</summary>
      <blockquote>{record.clause_quote}</blockquote>
      <p><strong>Shared mechanism:</strong> {record.similarity_basis}</p>
      <p><strong>Material differences:</strong> {record.material_differences}</p>
    </details>)}
  </div>
}

export function GraphView() {
  const [g, setG] = useState<Graph | null>(null)
  const [err, setErr] = useState('')
  const [trail, setTrail] = useState<string[]>([])
  const [hover, setHover] = useState<string | null>(null)
  const [query, setQuery] = useState('')
  const [view, setView] = useState({ x: 0, y: 0, k: 1 })
  const svgRef = useRef<SVGSVGElement>(null)
  const drag = useRef<{ px: number; py: number; x: number; y: number } | null>(null)

  // Fetched on every visit: the review queue can approve or reject dispute links.
  useEffect(() => { callApi<Graph>('/graph').then(setG, (e) => setErr(String(e))) }, [])

  const { byId, adj } = useMemo(() => {
    const byId = new Map((g?.nodes ?? []).map((n) => [n.id, n]))
    const adj = new Map<string, Link[]>()
    for (const e of g?.edges ?? []) {
      const s = byId.get(e.source)
      const t = byId.get(e.target)
      if (!s || !t) continue
      adj.set(s.id, [...(adj.get(s.id) ?? []), { node: t, edge: e }])
      adj.set(t.id, [...(adj.get(t.id) ?? []), { node: s, edge: e }])
    }
    return { byId, adj }
  }, [g])

  const focusId = trail[trail.length - 1] ?? null
  const focus = focusId ? byId.get(focusId) ?? null : null
  const links = useMemo(() => (focus ? adj.get(focus.id) ?? [] : []), [focus, adj])
  const layout = useMemo(
    () => (g ? (focus ? focusLayout(focus, links) : mapLayout(g, adj)) : null),
    [g, focus, links, adj],
  )

  // `jump` (search) starts a new path: the node found need not be a neighbour of the one on screen.
  const goto = (id: string | null, jump = false) => {
    setHover(null)
    setQuery('')
    setView({ x: 0, y: 0, k: 1 })
    setTrail((t) => (id === null ? [] : jump ? [id] : t.includes(id) ? t.slice(0, t.indexOf(id) + 1) : [...t, id]))
  }
  const H = layout?.h ?? FOCUS_H
  const zoom = (f: number) =>
    setView((v) => {
      const k = Math.min(5, Math.max(1, v.k * f))
      // Keep the centre of the canvas fixed while zooming.
      return k === 1 ? { x: 0, y: 0, k } : { k, x: W / 2 - ((W / 2 - v.x) * k) / v.k, y: H / 2 - ((H / 2 - v.y) * k) / v.k }
    })

  // Ctrl + wheel zooms; a plain wheel keeps scrolling the page. Needs a non-passive listener to cancel the browser zoom.
  useEffect(() => {
    const el = svgRef.current
    if (!el) return
    const onWheel = (e: WheelEvent) => {
      if (!e.ctrlKey) return
      e.preventDefault()
      zoom(e.deltaY < 0 ? 1.25 : 0.8)
    }
    el.addEventListener('wheel', onWheel, { passive: false })
    return () => el.removeEventListener('wheel', onWheel)
  }) // no dependency list: zoom closes over the current canvas height

  const onDown = (e: PointerEvent<SVGSVGElement>) => {
    if ((e.target as Element).closest('.g-node')) return
    drag.current = { px: e.clientX, py: e.clientY, x: view.x, y: view.y }
    e.currentTarget.setPointerCapture(e.pointerId)
  }
  const onMove = (e: PointerEvent<SVGSVGElement>) => {
    const d = drag.current
    if (!d) return
    const s = W / e.currentTarget.clientWidth
    setView((v) => ({ ...v, x: d.x + (e.clientX - d.px) * s, y: d.y + (e.clientY - d.py) * s }))
  }
  const key = (id: string) => (e: KeyboardEvent) => {
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); goto(id) }
  }

  if (err) return <section><h2>Graph</h2><p className="error" role="alert">{err}</p></section>
  const ctx = focus?.kind === 'type' ? focus.label : focus?.clause_type
  if (!g || !layout) return <section><h2>Graph</h2><div className="skeleton-stack" aria-busy="true" aria-label="Loading graph"><div className="skeleton-card" /></div></section>

  const count = (k: Kind) => g.nodes.filter((n) => n.kind === k).length
  const att = g.edges.filter((e) => e.kind === 'attribution')
  const linkedFamilies = new Set(att.map((e) => e.target)).size
  const q = query.trim().toLowerCase()
  const hits = q ? g.nodes.filter((n) => n.label.toLowerCase().includes(q)).slice(0, 8) : []
  const hovered = hover ? byId.get(hover) : null
  const hoverLink = hovered && focus ? links.find((l) => l.node.id === hovered.id) : null
  const lit = (e: GEdge) => !!hover && (e.source === hover || e.target === hover)
  const grouped = KIND_ORDER.map((k) => ({
    kind: k,
    items: links.filter((l) => l.node.kind === k).sort((a, b) => weight(b) - weight(a)),
  })).filter((x) => x.items.length)

  return (
    <section className="graph-root">
      <h2>Graph</h2>
      <p className="lead">
        Every wording family in the database, with its clause type, the contracts its clauses come from and the
        disputes linked to it. Select a node to centre on it and see what it connects to; select a neighbour to keep
        walking.
      </p>

      <div className="card graph-bar">
        <nav className="graph-trail" aria-label="Path">
          <button type="button" className="chip" onClick={() => goto(null)} aria-current={focus ? undefined : 'page'}>Whole map</button>
          {trail.map((id, i) => {
            const n = byId.get(id)
            return n ? (
              <span key={id}>
                <span aria-hidden="true"> › </span>
                <button type="button" className="chip" onClick={() => goto(id)} aria-current={i === trail.length - 1 ? 'page' : undefined} title={n.label}>
                  {clip(short(n), 44)}
                </button>
              </span>
            ) : null
          })}
        </nav>
        <div className="graph-search">
          <label htmlFor="graph-search" className="sr-only">Find a node</label>
          <input
            id="graph-search"
            type="search"
            autoComplete="off"
            placeholder="Find a family, contract or dispute…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          {q && (
            <ul className="graph-hits" aria-label="Search results">
              {hits.length === 0 && <li className="muted">Nothing matches.</li>}
              {hits.map((n) => (
                <li key={n.id}>
                  <button type="button" onClick={() => goto(n.id, true)}>
                    <svg className={`g-key g-${n.kind}`} viewBox="-8 -8 16 16" aria-hidden="true"><Shape kind={n.kind} r={5} /></svg>
                    <span>{clip(n.label, 60)}</span>
                    <span className="muted">{KIND_LABEL[n.kind]}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      <div className="graph-layout">
        <div className="card graph-canvas">
          <svg
            ref={svgRef}
            className={view.k > 1 ? 'zoomed' : undefined}
            viewBox={`0 0 ${W} ${H}`}
            role="group"
            aria-label={focus ? `Neighbours of ${focus.label}` : 'Map of clause types and wording families'}
            onPointerDown={onDown}
            onPointerMove={onMove}
            onPointerUp={() => { drag.current = null }}
            onPointerCancel={() => { drag.current = null }}
          >
            <g transform={`translate(${view.x} ${view.y}) scale(${view.k})`}>
              {layout.edges.map((e, i) => {
                const a = layout.at.get(e.source)!
                const b = layout.at.get(e.target)!
                return (
                  <line
                    key={i}
                    x1={a.x} y1={a.y} x2={b.x} y2={b.y}
                    className={`g-edge g-edge-${e.kind}${lit(e) ? ' lit' : ''}${e.kind === 'attribution' && !reviewed(e) ? ' unreviewed' : ''}`}
                    strokeWidth={e.kind === 'member' ? Math.min(4, 0.8 + (e.clauses ?? 1) * 0.4) : undefined}
                  />
                )
              })}
              {layout.titles.map((t) => (
                <text key={t.id} x={t.x} y={t.y} className="g-title" textAnchor="middle">{t.text}</text>
              ))}
              {layout.placed.map((p) => {
                const n = p.node
                const isCenter = n.id === focusId
                const left = p.angle !== undefined && Math.cos(p.angle) < 0
                const deg = p.angle !== undefined ? (p.angle * 180) / Math.PI + (left ? 180 : 0) : 0
                return (
                  <g
                    key={n.id}
                    transform={`translate(${p.x.toFixed(1)} ${p.y.toFixed(1)})`}
                    className={`g-node g-${n.kind}${isCenter ? ' center' : ''}${hover === n.id ? ' hover' : ''}`}
                    role="button"
                    tabIndex={focus || n.kind !== 'family' ? 0 : -1}
                    aria-label={`${KIND_LABEL[n.kind]}: ${n.label}`}
                    aria-current={isCenter ? 'true' : undefined}
                    onClick={() => !isCenter && goto(n.id)}
                    onKeyDown={key(n.id)}
                    onPointerEnter={() => setHover(n.id)}
                    onPointerLeave={() => setHover(null)}
                    onFocus={() => setHover(n.id)}
                    onBlur={() => setHover(null)}
                  >
                    <circle r={Math.max(p.r + 4, 9)} className="g-hit" />
                    <Shape kind={n.kind} r={n.kind === 'dispute' ? p.r * 0.8 : p.r} />
                    {p.angle !== undefined && (
                      <text
                        className="g-label"
                        transform={`rotate(${deg.toFixed(1)})`}
                        x={left ? -(p.r + 6) : p.r + 6}
                        dy="0.35em"
                        textAnchor={left ? 'end' : 'start'}
                      >
                        {clip(short(n, ctx), 28)}
                      </text>
                    )}
                    {isCenter && (
                      <text className="g-label g-center-label" y={p.r + 16} textAnchor="middle">{clip(short(n, ctx), 44)}</text>
                    )}
                  </g>
                )
              })}
              {focus && links.length === 0 && (
                <text x={W / 2} y={H / 2 + 60} textAnchor="middle" className="g-label">No recorded links.</text>
              )}
            </g>
          </svg>
          <div className="graph-foot">
          <div className="graph-readout" role="status" aria-live="polite">
            {hovered ? (
              <>
                <strong>{KIND_LABEL[hovered.kind]}:</strong> {clip(hovered.label, 90)}
                {hoverLink && describe(hoverLink) && <span className="muted"> ({describe(hoverLink)})</span>}
              </>
            ) : (
              <span className="muted">
                {layout.hidden > 0 && `Showing the ${RING_CAP} strongest of ${links.length} links; the list has all of them. `}
                Drag to pan, Ctrl + scroll or the buttons to zoom.
              </span>
            )}
          </div>
            <div className="graph-zoom" role="group" aria-label="Zoom">
              <button type="button" onClick={() => zoom(1.25)} aria-label="Zoom in">+</button>
              <button type="button" onClick={() => zoom(0.8)} aria-label="Zoom out">−</button>
              <button type="button" onClick={() => setView({ x: 0, y: 0, k: 1 })}>Reset</button>
            </div>
          </div>
          <ul className="graph-legend" aria-label="Legend">
            {KIND_ORDER.map((k) => (
              <li key={k}>
                <svg className={`g-key g-${k}`} viewBox="-8 -8 16 16" aria-hidden="true"><Shape kind={k} r={k === 'dispute' ? 4.5 : 5.5} /></svg>
                {KIND_LABEL[k]} ({count(k).toLocaleString()})
              </li>
            ))}
            <li><svg className="g-key" viewBox="0 0 24 16" aria-hidden="true"><line x1="1" y1="8" x2="23" y2="8" className="g-edge g-edge-attribution unreviewed" /></svg>Proposed link, not reviewed</li>
            <li><svg className="g-key" viewBox="0 0 24 16" aria-hidden="true"><line x1="1" y1="8" x2="23" y2="8" className="g-edge g-edge-analogy" /></svg>Clause analogy, different agreement</li>
          </ul>
        </div>

        <aside className="card graph-panel" aria-label="Selected node">
          {!focus ? (
            <>
              <h3>How to read this</h3>
              <p>
                Each cluster is a clause type. Each circle is a wording family: clauses from real CUAD contracts that
                say the same thing in nearly the same words. A bigger circle holds more clauses.
              </p>
              <p>
                Contracts appear when you open a family. A proposed dispute link to a family means similar wording.
                An agreement link identifies the contract in primary sources. A dashed clause-analogy link compares a specific clause with litigation over a different agreement.
              </p>
              <p className="muted">
                Coverage: {new Set(att.map((e) => e.source)).size} of {g.meta.disputes_total.toLocaleString()} indexed
                disputes have a link, touching {linkedFamilies} of {count('family')} families.
                {att.length > 0 && !att.some(reviewed) && ' No wording-similarity proposal has been reviewed.'}
              </p>
              {g.meta.litigation_research && (
                <div><p>
                  Public-source research: {Object.values(g.meta.litigation_research).reduce((sum, n) => sum + n, 0)} of{' '}
                  {g.meta.research_contracts_total} contracts searched. {g.meta.actual_contract_links} agreement links
                  checked against primary sources. Search for any contract to inspect its research notes.
                </p>
                  <p>Expanded search completed for {g.meta.expanded_search_contracts ?? 0} contracts. No public match found means unresolved; it does not establish that no case exists.</p>
                  {(g.meta.federal_contracts_checked ?? 0) > 0 && <p>Federal docket captions cross-checked for {g.meta.federal_contracts_checked} contracts against the retained historical dataset.</p>}
                  {g.meta.relationship_counts && <p>{Object.entries(g.meta.relationship_counts).map(([kind, n]) => `${n} ${kind.replaceAll('_', ' ')}`).join(' · ')}</p>}
                </div>
              )}
              {(g.meta.analogous_cases ?? 0) > 0 && <p>
                Analogous litigation: {g.meta.analogous_cases} cases, {g.meta.analogous_clause_links} specific clause comparisons across {g.meta.analogous_contracts} contracts. These comparisons do not establish litigation of those contracts. Unlinked contracts remain open research work.
              </p>}
              <h4>Clause types</h4>
              <ul className="graph-links">
                {g.nodes.filter((n) => n.kind === 'type').map((n) => (
                  <li key={n.id}>
                    <button type="button" onClick={() => goto(n.id)}>
                      <span>{n.label}</span>
                      <span className="muted">{(adj.get(n.id) ?? []).length} families</span>
                    </button>
                  </li>
                ))}
              </ul>
            </>
          ) : (
            <>
              <div className="badge-row">
                <span className="badge badge-muted">{KIND_LABEL[focus.kind]}</span>
                {focus.kind === 'dispute' && focus.forum && <span className="badge badge-real">{focus.forum}</span>}
              </div>
              <h3>{focus.label}</h3>
              {focus.kind === 'family' && (
                <>
                  {focus.exemplar && <blockquote>{clip(focus.exemplar, 320)}</blockquote>}
                  {focus.rate !== undefined && (
                    <p>
                      <span className="badge badge-synth">SYNTHETIC</span>{' '}
                      Dispute rate {pct(focus.rate)} a year
                      {focus.rate_interval_90 && ` (90% interval ${pct(focus.rate_interval_90[0])} to ${pct(focus.rate_interval_90[1])})`}
                      {focus.severity_median != null && `; median loss ${usd(focus.severity_median)}`}. Simulated, not observed.
                    </p>
                  )}
                </>
              )}
              {focus.kind === 'contract' && (
                <p className="muted">
                  {focus.is_corpus ? 'Clause corpus, not a single contract' : 'Contract'} from source {focus.source?.toUpperCase() ?? 'unknown'}
                  {focus.governing_law ? `, governed by ${focus.governing_law}` : ''}. Links show wording families and any source-identified litigation or settlement.
                </p>
              )}
              {focus.research && (
                <div>
                  <h4>Litigation search</h4>
                  <p>{focus.research.status.replaceAll('_', ' ')} · {focus.research.searched_at}</p>
                  <p>{focus.research.search_notes}</p>
                  {focus.research.deep_pass && <div>
                    <p><strong>Expanded search worker assessment: {focus.research.deep_pass.assessment.replaceAll('_', ' ')}</strong></p>
                    <p>{focus.research.deep_pass.search_notes}</p>
                    <p><strong>Remaining gap:</strong> {focus.research.deep_pass.remaining_gap}</p>
                    <p><strong>Next source to check:</strong> {focus.research.deep_pass.next_action}</p>
                    <details>
                      <summary>Expanded search evidence</summary>
                      {focus.research.deep_pass.search_steps.map((step, i) => <div key={i}>
                        <p><strong>{step.channel}</strong>: {step.query}</p><p>{step.observation}</p>
                        <ul>{step.result_urls.map((url) => <li key={url}><a href={url} target="_blank" rel="noreferrer">Search result source</a></li>)}</ul>
                      </div>)}
                      {focus.research.deep_pass.sources_examined.map((source, i) => <p key={i}>
                        <a href={source.url} target="_blank" rel="noreferrer">{source.title || source.url}</a> · {source.locator}. {source.observation}
                      </p>)}
                      {focus.research.deep_pass.batch_response_receipts?.map((receipt, i) => <details key={i}>
                        <summary>Grouped search response: {receipt.request_group}</summary>
                        <p>{receipt.observation} These sources are not attributed to an individual query or contract unless separately examined above.</p>
                        <ul>{receipt.result_urls.map((url, j) => <li key={j}><a href={url} target="_blank" rel="noreferrer">Search response source</a></li>)}</ul>
                      </details>)}
                    </details>
                  </div>}
                  {focus.research.federal_search && <details>
                    <summary>Federal docket caption cross-check</summary>
                    <p>{focus.research.federal_search.rows_scanned.toLocaleString()} retained federal contract-case records screened; {focus.research.federal_search.party_caption_hits.toLocaleString()} rows contain a party-name lead. These are not verified agreement matches.</p>
                    <p>Filing date range: {focus.research.federal_search.filing_date_range}.</p>
                    <p>{focus.research.federal_search.limitation}</p>
                  </details>}
                  <p className="muted">A public search cannot establish that no dispute occurred. Case leads below require agreement identity checks before a direct graph link is added.</p>
                  <details>
                    <summary>Searches and case leads</summary>
                    <ul>{focus.research.queries.map((queryText) => <li key={queryText}>{queryText}</li>)}</ul>
                    {focus.research.leads.map((lead, i) => (
                      <div key={i}>
                        <p><strong>{lead.case_name}</strong> · {lead.match_status} by research worker</p>
                        <p>{lead.identity_evidence}</p>
                        <ul>{lead.sources.map((source) => <li key={source.url}><a href={source.url} target="_blank" rel="noreferrer">{source.title || source.url}</a></li>)}</ul>
                      </div>
                    ))}
                  </details>
                </div>
              )}
              {focus.kind === 'dispute' && (
                <p className="muted">
                  {focus.analogies?.length
                    ? 'The reviewed analogy compares specific clauses with a different agreement. Open the comparisons below to inspect the wording and material differences.'
                    : focus.litigation?.length
                    ? 'The directly linked agreement is identified in these court or settlement records. Sources distinguish allegations, rulings and monetary events; agreement identity does not establish that a drafting defect caused a loss.'
                    : 'The link below ties this decision to a wording family by similar wording. It does not identify the contracts in that family as parties to this dispute.'}
                </p>
              )}
              {focus.analogies && <AnalogousEvidence records={focus.analogies} />}
              {focus.litigation?.map((caseRecord) => (
                <div key={caseRecord.contract_id}>
                  <h4>Litigation evidence</h4>
                  {caseRecord.relationship && <p><strong>{caseRecord.relationship.replaceAll('_', ' ')}</strong> · {caseRecord.agreement_scope?.replaceAll('_', ' ')}</p>}
                  {caseRecord.docket_verification && <p>Case evidence: {caseRecord.docket_verification.replaceAll('_', ' ')}</p>}
                  {caseRecord.docket && <p>Docket: {caseRecord.docket}</p>}
                  {caseRecord.reported_docket && <p>Unconfirmed docket lead: {caseRecord.reported_docket}</p>}
                  <p>{caseRecord.procedural_status}</p>
                  <p>{caseRecord.decision_summary}</p>
                  <h4>Monetary events</h4>
                  <p className="muted">Final amount: {caseRecord.final_amount_status}. Monetary events can overlap; these figures are not additive.</p>
                  {caseRecord.amounts.map((amount, i) => (
                    <p key={i}>
                      <strong>{amount.currency} {Number(amount.value).toLocaleString(undefined, { maximumFractionDigits: 2 })} — {amount.kind.replaceAll('_', ' ')}</strong>
                      {amount.is_final ? ' (final as reported)' : ' (final recovery not established)'}. {amount.description}{' '}
                      <a href={amount.source_url} target="_blank" rel="noreferrer">Amount source</a>
                    </p>
                  ))}
                  {caseRecord.judicial_language.map((quote, i) => (
                    <blockquote key={i}>
                      {quote.quote}
                      <footer><a href={quote.source_url} target="_blank" rel="noreferrer">Judicial language · {quote.locator}</a></footer>
                    </blockquote>
                  ))}
                  <ul>
                    {caseRecord.sources.map((source) => <li key={source.url}><a href={source.url} target="_blank" rel="noreferrer">{source.title || source.url}</a> ({source.kind})</li>)}
                  </ul>
                  {caseRecord.limitations.map((limitation, i) => <p key={i} className="muted">{limitation}</p>)}
                </div>
              ))}
              {grouped.map(({ kind, items }) => (
                <div key={kind}>
                  <h4>{KIND_LABEL[kind]} ({items.length})</h4>
                  <ul className="graph-links">
                    {items.map((l) => (
                      <li key={`${l.node.id}:${l.edge.clause_id ?? l.edge.kind}`}>
                        <button
                          type="button"
                          onClick={() => goto(l.node.id)}
                          onPointerEnter={() => setHover(l.node.id)}
                          onPointerLeave={() => setHover(null)}
                          title={l.node.label}
                        >
                          <span>{clip(short(l.node, ctx), 70)}</span>
                          <span className="muted">{describe(l)}</span>
                        </button>
                        {l.edge.kind === 'attribution' && l.edge.evidence && (
                          <blockquote className="graph-evidence">{l.edge.evidence}</blockquote>
                        )}
                        {l.edge.kind === 'analogy' && l.edge.evidence && <p>{l.edge.evidence}</p>}
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
              {links.length === 0 && <p className="muted">No recorded links.</p>}
            </>
          )}
        </aside>
      </div>
    </section>
  )
}
