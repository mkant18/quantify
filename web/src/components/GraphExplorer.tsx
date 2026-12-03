import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { callApi, pct, usd, type GraphEdge, type GraphNode, type GraphResponse } from '../api'

type PositionedNode = GraphNode & { x: number; y: number }

const KIND_COLOR: Record<GraphNode['kind'], { fill: string; stroke: string; text: string; badge: string; label: string }> = {
  clause_type: { fill: '#0f172a', stroke: '#0f172a', text: '#ffffff', badge: '#e2e8f0', label: 'Clause Type' },
  pattern: { fill: '#eff6ff', stroke: '#1d4ed8', text: '#1e3a8a', badge: '#dbeafe', label: 'Wording Family' },
  contract: { fill: '#f8fafc', stroke: '#64748b', text: '#334155', badge: '#f1f5f9', label: 'CUAD Contract' },
  dispute: { fill: '#fffbeb', stroke: '#d97706', text: '#92400e', badge: '#fef3c7', label: 'Dispute' },
}

export function GraphExplorer() {
  const [searchParams, setSearchParams] = useSearchParams()
  const clauseType = searchParams.get('clause_type') ?? ''
  const setClauseType = (ct: string) => {
    setLoading(true)
    if (ct) setSearchParams({ clause_type: ct })
    else setSearchParams({})
  }

  const [data, setData] = useState<GraphResponse | null>(null)
  const [search, setSearch] = useState('')
  const [showContracts, setShowContracts] = useState(true)
  const [showDisputes, setShowDisputes] = useState(true)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [zoom, setZoom] = useState(1)
  const [loading, setLoading] = useState(true)
  const [err, setErr] = useState('')

  useEffect(() => {
    let active = true
    const q = clauseType ? `?clause_type=${encodeURIComponent(clauseType)}&limit=80` : '?limit=50'
    callApi<GraphResponse>(`/graph${q}`)
      .then((res) => {
        if (!active) return
        setData(res)
        setErr('')
        setSelectedId((prev) => (prev && res.nodes.some((n) => n.id === prev) ? prev : res.nodes[0]?.id ?? null))
      })
      .catch((e) => { if (active) setErr(String(e)) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [clauseType])

  const allClauseTypes = useMemo(() => {
    if (!data) return []
    return data.nodes.filter((n) => n.kind === 'clause_type').map((n) => n.label).sort()
  }, [data])

  const { positioned, visibleEdges, colHeaders, width, height } = useMemo(() => {
    if (!data) {
      return {
        positioned: [] as PositionedNode[],
        visibleEdges: [] as GraphEdge[],
        colHeaders: [] as { kind: GraphNode['kind']; x: number; label: string }[],
        width: 1000,
        height: 540,
      }
    }

    const visibleNodes = data.nodes.filter((n) => {
      if (n.kind === 'contract' && !showContracts) return false
      if (n.kind === 'dispute' && !showDisputes) return false
      return true
    })
    const nodeIds = new Set(visibleNodes.map((n) => n.id))
    const edges = data.edges.filter((e) => nodeIds.has(e.source) && nodeIds.has(e.target))

    const cols: Record<GraphNode['kind'], GraphNode[]> = {
      clause_type: [],
      pattern: [],
      contract: [],
      dispute: [],
    }
    for (const n of visibleNodes) cols[n.kind].push(n)

    const colOrder: GraphNode['kind'][] = ['clause_type', 'pattern']
    if (showContracts && cols.contract.length > 0) colOrder.push('contract')
    if (showDisputes && cols.dispute.length > 0) colOrder.push('dispute')

    const maxRows = Math.max(1, ...colOrder.map((k) => cols[k].length))
    const rowGap = 54
    const h = Math.max(480, maxRows * rowGap + 100)
    const w = Math.max(920, colOrder.length * 270)
    const colX = (idx: number) => 120 + idx * ((w - 240) / Math.max(1, colOrder.length - 1))

    const pos: PositionedNode[] = []
    const headers: { kind: GraphNode['kind']; x: number; label: string }[] = []
    colOrder.forEach((kind, cIdx) => {
      const list = cols[kind]
      const x = colOrder.length === 1 ? w / 2 : colX(cIdx)
      headers.push({ kind, x, label: `${KIND_COLOR[kind].label}s (${list.length})` })
      const totalH = list.length * rowGap
      const startY = Math.max(60, (h - totalH) / 2 + rowGap / 2)
      list.forEach((n, rIdx) => {
        pos.push({ ...n, x, y: startY + rIdx * rowGap })
      })
    })

    return { positioned: pos, visibleEdges: edges, colHeaders: headers, width: w, height: h }
  }, [data, showContracts, showDisputes])

  const posMap = useMemo(() => new Map(positioned.map((n) => [n.id, n])), [positioned])

  const connectedIds = useMemo(() => {
    const s = new Set<string>()
    if (!selectedId) return s
    s.add(selectedId)
    for (const e of visibleEdges) {
      if (e.source === selectedId) s.add(e.target)
      if (e.target === selectedId) s.add(e.source)
    }
    return s
  }, [selectedId, visibleEdges])

  const selectedNode = selectedId ? posMap.get(selectedId) ?? null : null
  const neighbors = useMemo(() => {
    if (!selectedNode) return []
    return visibleEdges
      .filter((e) => e.source === selectedNode.id || e.target === selectedNode.id)
      .map((e) => {
        const otherId = e.source === selectedNode.id ? e.target : e.source
        const other = posMap.get(otherId)
        return other ? { edge: e, node: other, direction: e.source === selectedNode.id ? 'outgoing' : 'incoming' } : null
      })
      .filter((x): x is NonNullable<typeof x> => Boolean(x))
  }, [selectedNode, visibleEdges, posMap])

  const searchQ = search.trim().toLowerCase()

  return (
    <section>
      <h2>Interactive Graph Explorer</h2>
      <p className="lead">
        Explore the live Quantify knowledge graph: how high-level <strong>Clause Types</strong> branch into clustered{' '}
        <strong>Wording Families</strong>, appear inside real <strong>CUAD Contracts</strong>, and link to{' '}
        <strong>Disputes</strong> in the Review Queue. Click any node to trace its connections.
      </p>

      {err && <p className="error" role="alert">{err}</p>}

      {data && (
        <div className="summary-strip">
          <div className="stat-card">
            <div className="num">{data.summary.clause_types}</div>
            <div className="lbl">Clause Types</div>
          </div>
          <div className="stat-card">
            <div className="num">{data.summary.patterns}</div>
            <div className="lbl">Wording Families</div>
          </div>
          <div className="stat-card">
            <div className="num">{data.summary.contracts}</div>
            <div className="lbl">Contracts Shown</div>
          </div>
          <div className="stat-card">
            <div className="num">{data.summary.disputes}</div>
            <div className="lbl">Attributed Disputes</div>
          </div>
          <div className="stat-card">
            <div className="num">{data.summary.edges}</div>
            <div className="lbl">Graph Edges</div>
          </div>
        </div>
      )}

      <div className="card">
        <div className="toolbar" style={{ marginBottom: '0.75rem' }}>
          <div style={{ minWidth: '220px' }}>
            <label htmlFor="graph-ctype">Focus on Clause Type</label>
            <select id="graph-ctype" value={clauseType} onChange={(e) => setClauseType(e.target.value)}>
              <option value="">All clause types (top 50 families)</option>
              {allClauseTypes.map((t) => (
                <option key={t} value={t}>{t}</option>
              ))}
            </select>
          </div>

          <div style={{ minWidth: '220px', flex: 1 }}>
            <label htmlFor="graph-search">Highlight node</label>
            <input
              id="graph-search"
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search clause, contract, or ASBCA docket…"
            />
          </div>

          <div className="actions-row" style={{ marginTop: '1.25rem' }}>
            <label className="chip" style={{ cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={showContracts}
                onChange={(e) => setShowContracts(e.target.checked)}
                style={{ width: 'auto', marginRight: '0.35rem' }}
              />
              Contracts
            </label>
            <label className="chip" style={{ cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={showDisputes}
                onChange={(e) => setShowDisputes(e.target.checked)}
                style={{ width: 'auto', marginRight: '0.35rem' }}
              />
              Disputes
            </label>
            <button type="button" className="chip" onClick={() => setZoom((z) => Math.max(0.6, +(z - 0.15).toFixed(2)))}>
              − Zoom
            </button>
            <button type="button" className="chip" onClick={() => setZoom((z) => Math.min(1.8, +(z + 0.15).toFixed(2)))}>
              + Zoom
            </button>
            <button type="button" className="chip" onClick={() => { setZoom(1); setSearch(''); setClauseType('') }}>
              Reset
            </button>
          </div>
        </div>

        <div className="badge-row" style={{ marginBottom: '0.5rem' }}>
          {(['clause_type', 'pattern', 'contract', 'dispute'] as const).map((k) => (
            <span
              key={k}
              className="badge"
              style={{
                background: KIND_COLOR[k].fill,
                color: KIND_COLOR[k].text,
                border: `1px solid ${KIND_COLOR[k].stroke}`,
              }}
            >
              {KIND_COLOR[k].label}
            </span>
          ))}
        </div>
      </div>

      {loading ? (
        <div className="skeleton-card" />
      ) : (
        <div className="graph-layout">
          <div className="graph-canvas-wrap" aria-label="Interactive Knowledge Graph">
            <svg
              width={width * zoom}
              height={height * zoom}
              viewBox={`0 0 ${width} ${height}`}
              role="img"
              aria-label="Quantify contract and dispute knowledge graph"
            >
              {/* Column headers */}
              {colHeaders.map((h) => (
                <text key={h.kind} x={h.x} y={28} textAnchor="middle" className="graph-col-title">
                  {h.label}
                </text>
              ))}

              {/* Edges */}
              {visibleEdges.map((e, idx) => {
                const s = posMap.get(e.source)
                const t = posMap.get(e.target)
                if (!s || !t) return null
                const isActive = !selectedId || (connectedIds.has(e.source) && connectedIds.has(e.target) && (e.source === selectedId || e.target === selectedId))
                const dx = (t.x - s.x) * 0.45
                const d = `M ${s.x} ${s.y} C ${s.x + dx} ${s.y}, ${t.x - dx} ${t.y}, ${t.x} ${t.y}`
                return (
                  <path
                    key={`${e.source}-${e.target}-${idx}`}
                    d={d}
                    fill="none"
                    stroke={e.kind === 'ATTRIBUTED_TO' ? '#d97706' : e.kind === 'APPEARS_IN' ? '#94a3b8' : '#3b82f6'}
                    strokeWidth={isActive ? 2.2 : 1}
                    strokeDasharray={e.kind === 'ATTRIBUTED_TO' ? '5 3' : undefined}
                    opacity={isActive ? 0.85 : 0.14}
                  />
                )
              })}

              {/* Nodes */}
              {positioned.map((n) => {
                const style = KIND_COLOR[n.kind]
                const isSelected = n.id === selectedId
                const isConnected = connectedIds.has(n.id)
                const matchesSearch = !searchQ || n.label.toLowerCase().includes(searchQ)
                const dimmed = (selectedId && !isConnected) || (searchQ && !matchesSearch)
                const boxW = n.kind === 'pattern' ? 200 : 176
                const boxH = 34
                const shortLabel = n.label.length > 24 ? n.label.slice(0, 22) + '…' : n.label
                return (
                  <g
                    key={n.id}
                    transform={`translate(${n.x}, ${n.y})`}
                    onClick={() => setSelectedId(n.id)}
                    style={{ cursor: 'pointer' }}
                    opacity={dimmed ? 0.22 : 1}
                  >
                    <rect
                      x={-boxW / 2}
                      y={-boxH / 2}
                      width={boxW}
                      height={boxH}
                      rx={8}
                      fill={style.fill}
                      stroke={isSelected ? '#1d4ed8' : style.stroke}
                      strokeWidth={isSelected ? 3 : 1.5}
                    />
                    <text
                      x={0}
                      y={4}
                      textAnchor="middle"
                      fill={style.text}
                      fontSize="11.5"
                      fontWeight={isSelected ? 700 : 600}
                    >
                      {shortLabel}
                    </text>
                  </g>
                )
              })}
            </svg>
          </div>

          <aside className="card graph-inspector" aria-label="Selected node details">
            {!selectedNode ? (
              <p className="muted">Click any node in the graph to inspect its metadata and connections.</p>
            ) : (
              <>
                <div className="badge-row">
                  <span className="badge badge-real">{KIND_COLOR[selectedNode.kind].label}</span>
                  {selectedNode.kind === 'dispute' && typeof selectedNode.meta.status === 'string' && (
                    <span className="badge badge-sim">{selectedNode.meta.status}</span>
                  )}
                </div>
                <h3 style={{ marginTop: '0.25rem' }}>{selectedNode.label}</h3>

                {selectedNode.kind === 'clause_type' && (
                  <>
                    <p><strong>Wording families:</strong> {String(selectedNode.meta.pattern_count ?? 0)}</p>
                    <p><strong>Indexed clauses:</strong> {String(selectedNode.meta.clause_count ?? 0)}</p>
                    {clauseType !== selectedNode.label && (
                      <button type="button" className="primary" onClick={() => setClauseType(selectedNode.label)}>
                        Zoom into {selectedNode.label}
                      </button>
                    )}
                  </>
                )}

                {selectedNode.kind === 'pattern' && (
                  <>
                    <p><strong>Clause type:</strong> {String(selectedNode.meta.clause_type ?? '')}</p>
                    <p><strong>Clauses in family:</strong> {String(selectedNode.meta.member_count ?? 0)}</p>
                    {typeof selectedNode.meta.rate === 'number' && (
                      <p><strong>Synthetic dispute rate:</strong> {pct(selectedNode.meta.rate)} / yr</p>
                    )}
                    {typeof selectedNode.meta.severity_median === 'number' && (
                      <p><strong>Synthetic median loss:</strong> {usd(selectedNode.meta.severity_median)}</p>
                    )}
                    {typeof selectedNode.meta.exemplar === 'string' && (
                      <blockquote>{selectedNode.meta.exemplar.slice(0, 260)}{selectedNode.meta.exemplar.length > 260 ? '…' : ''}</blockquote>
                    )}
                  </>
                )}

                {selectedNode.kind === 'contract' && (
                  <>
                    <p><strong>Full title:</strong> {String(selectedNode.meta.title ?? selectedNode.label)}</p>
                    {selectedNode.meta.governing_law ? (
                      <p><strong>Governing law:</strong> {String(selectedNode.meta.governing_law)}</p>
                    ) : null}
                  </>
                )}

                {selectedNode.kind === 'dispute' && (
                  <>
                    {selectedNode.meta.forum ? <p><strong>Forum:</strong> {String(selectedNode.meta.forum)}</p> : null}
                    {selectedNode.meta.role ? <p><strong>Proposed role:</strong> {String(selectedNode.meta.role)}</p> : null}
                    {selectedNode.meta.confidence != null ? (
                      <p><strong>Model confidence:</strong> {Number(selectedNode.meta.confidence).toFixed(2)}</p>
                    ) : null}
                    {selectedNode.meta.severity_band ? (
                      <p><strong>Severity band:</strong> {String(selectedNode.meta.severity_band)}</p>
                    ) : null}
                    {selectedNode.meta.evidence_text ? (
                      <blockquote>{String(selectedNode.meta.evidence_text)}</blockquote>
                    ) : null}
                  </>
                )}

                <h4>Connected nodes ({neighbors.length})</h4>
                {neighbors.length === 0 ? (
                  <p className="muted">No visible connections with current filters.</p>
                ) : (
                  <ul className="neighbor-list">
                    {neighbors.map(({ edge, node, direction }, i) => (
                      <li key={`${node.id}-${i}`}>
                        <button type="button" className="chip" onClick={() => setSelectedId(node.id)}>
                          {direction === 'outgoing' ? '→' : '←'} {KIND_COLOR[node.kind].label}: {node.label.slice(0, 34)}{node.label.length > 34 ? '…' : ''}
                          {edge.label ? ` (${edge.label})` : ''}
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </>
            )}
          </aside>
        </div>
      )}
    </section>
  )
}
