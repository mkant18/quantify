import { useEffect, useMemo, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react'
import { callApi, pct, usd } from '../api'

type Kind = 'type' | 'family' | 'contract' | 'dispute'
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
}
type GEdge = {
  source: string
  target: string
  kind: 'has_family' | 'member' | 'attribution'
  clauses?: number
  similarity?: number
  status?: string
  role?: string
  confidence?: number | null
  judge?: string
  evidence?: string
}
type Graph = { nodes: GNode[]; edges: GEdge[]; meta: { repo: string; disputes_total: number } }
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
                Contracts appear when you open a family. A dispute is tied to a wording family, not to a contract: the
                link says the decision turns on a clause worded like that family.
              </p>
              <p className="muted">
                Coverage: {new Set(att.map((e) => e.source)).size} of {g.meta.disputes_total.toLocaleString()} indexed
                disputes have a link, touching {linkedFamilies} of {count('family')} families.
                {att.length > 0 && !att.some(reviewed) && ' No link has been reviewed.'}
              </p>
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
                  {focus.governing_law ? `, governed by ${focus.governing_law}` : ''}. Only its clauses that sit in a wording family are linked here.
                </p>
              )}
              {focus.kind === 'dispute' && (
                <p className="muted">
                  The link below ties this decision to a wording family. The contracts in that family were not
                  themselves in this dispute.
                </p>
              )}
              {grouped.map(({ kind, items }) => (
                <div key={kind}>
                  <h4>{KIND_LABEL[kind]} ({items.length})</h4>
                  <ul className="graph-links">
                    {items.map((l) => (
                      <li key={l.node.id}>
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
