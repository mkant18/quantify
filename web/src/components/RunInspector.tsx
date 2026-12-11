// Live glass-box execution strip and Run Inspector: SSE stage progress, the persistent one-line Run Receipt,
// an expandable decision tree (stage, probability/margin, vote split, fallback reason) and a /runs history switcher.
import { useMemo, useState } from 'react'
import { fetchRunDetail, fetchRuns, type ReviewResponse, type RunDetail, type RunRow, type StageEvent, type Trace } from '../api'
import { receiptLine, type ReceiptInfo } from '../workbenchModel'
import { RunBanner } from './PlainBits'

// The actual backend stage names (api/review_orchestrator.py STAGES), with plain labels.
export const STAGE_ORDER = ['parse', 'key_terms', 'wording_match', 'defects', 'precedents'] as const
export const STAGE_LABELS: Record<string, string> = {
  parse: 'Parsing',
  key_terms: 'Key terms',
  wording_match: 'Wording match',
  defects: 'Defect verification',
  precedents: 'Precedent reranking',
}

const STATUS_GLYPH: Record<string, string> = { started: '…', completed: '✓', degraded: '⚠', skipped: '–' }

export type RunState = {
  running: boolean
  stages: StageEvent[]
  receipt: ReceiptInfo | null
  trace?: Trace | null
  fallbackReason?: string | null
  error?: string | null
}

function latestPerStage(stages: StageEvent[]): Map<string, StageEvent> {
  const m = new Map<string, StageEvent>()
  for (const s of stages) m.set(s.stage, s)
  return m
}

function stageProgressText(stages: StageEvent[]): string {
  const latest = latestPerStage(stages)
  for (const name of [...STAGE_ORDER].reverse()) {
    const s = latest.get(name)
    if (s && s.status === 'started') {
      const done = s.clauses_done != null ? ` ${s.clauses_done}${s.clauses_total != null ? `/${s.clauses_total}` : ''} clauses` : ''
      return `${STAGE_LABELS[name] ?? s.stage}${done} · ${(s.elapsed_ms / 1000).toFixed(1)}s`
    }
  }
  return ''
}

export function RunInspector({ run, review }: { run: RunState; review?: ReviewResponse | null }) {
  const [expanded, setExpanded] = useState(false)
  const [history, setHistory] = useState<RunRow[] | null>(null)
  const [historyErr, setHistoryErr] = useState<string | null>(null)
  const [selected, setSelected] = useState<RunDetail | null>(null)
  const [detailErr, setDetailErr] = useState<string | null>(null)

  const latest = useMemo(() => latestPerStage(run.stages), [run.stages])
  const visible = run.running || run.stages.length > 0 || run.receipt != null
  if (!visible) return null

  const progress = run.running ? stageProgressText(run.stages) : ''

  const loadHistory = async () => {
    setHistoryErr(null)
    try {
      const res = await fetchRuns()
      setHistory(res.runs)
      setSelected(null)
    } catch (e) {
      setHistoryErr(e instanceof Error ? e.message : 'Run history unavailable.')
    }
  }

  const loadRun = async (row: RunRow) => {
    setDetailErr(null)
    try {
      setSelected(await fetchRunDetail(row.run_id))
    } catch (e) {
      setDetailErr(e instanceof Error ? e.message : 'Run detail unavailable.')
    }
  }

  return (
    <section className="run-inspector card" aria-label="Run inspector">
      {/* Live SSE stage progress strip */}
      <div className="stage-strip" role="status" aria-live="polite" aria-busy={run.running}>
        {STAGE_ORDER.map((name) => {
          const s = latest.get(name)
          const cls = s ? `stage-chip stage-${s.status}` : 'stage-chip stage-pending'
          return (
            <span key={name} className={cls} title={s?.active_model ?? undefined}>
              <span aria-hidden="true">{STATUS_GLYPH[s?.status ?? ''] ?? '·'}</span> {STAGE_LABELS[name] ?? name}
              {s?.clauses_done != null && s.status === 'started' ? ` ${s.clauses_done}/${s.clauses_total ?? '?'}` : ''}
            </span>
          )
        })}
        {progress && <span className="muted stage-progress">{progress}</span>}
      </div>

      {/* Persistent one-line Run Receipt */}
      {run.receipt && (
        <div className="receipt-line">
          <button
            type="button"
            className="receipt"
            aria-expanded={expanded}
            onClick={() => setExpanded((v) => !v)}
          >
            {receiptLine(run.receipt)}
          </button>
          {run.receipt.runId && (
            <button type="button" className="chip" onClick={loadHistory}>
              Run history
            </button>
          )}
        </div>
      )}

      {run.error && <RunBanner run={{ headline: 'This run did not complete', text: run.error, next: null }} />}

      {expanded && run.receipt && (
        <div className="decision-tree">
          <h4>Decision tree</h4>
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Stage</th><th>Status</th><th>Elapsed</th><th>Model</th><th>Cost so far</th></tr>
              </thead>
              <tbody>
                {STAGE_ORDER.filter((name) => latest.has(name)).map((name) => {
                  const s = latest.get(name)!
                  return (
                    <tr key={name}>
                      <td>{STAGE_LABELS[name] ?? name}</td>
                      <td>{s.status}</td>
                      <td>{(s.elapsed_ms / 1000).toFixed(1)}s</td>
                      <td><code>{s.active_model ?? '—'}</code></td>
                      <td>{s.cost_usd_so_far != null ? `$${s.cost_usd_so_far.toFixed(4)}` : '—'}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>

          {review && review.defects.length > 0 && (
            <>
              <h5>Defect probabilities</h5>
              <ul className="tree-list">
                {review.defects.map((d, i) => (
                  <li key={i}>
                    <code>{d.rule_id ?? 'rule'}</code> · probability{' '}
                    {d.probability != null ? d.probability.toFixed(2) : 'n/a'} · {d.status}
                    {d.reason_code ? ` · ${d.reason_code}` : ''}
                  </li>
                ))}
              </ul>
            </>
          )}

          {review && review.clauses.some((c) => c.precedents.some((p) => p.reranker_margin != null)) && (
            <>
              <h5>Reranker margins</h5>
              <ul className="tree-list">
                {review.clauses.flatMap((c) =>
                  c.precedents
                    .filter((p) => p.reranker_margin != null)
                    .map((p) => (
                      <li key={`${c.position}-${p.case_key}`}>
                        clause {c.position + 1} · {p.case_name} · margin {p.reranker_margin!.toFixed(2)} · {p.relationship}
                      </li>
                    )),
                )}
              </ul>
            </>
          )}

          {review && (() => {
            const votes = review.clauses
              .map((c) => c.wording_match?.verification?.votes)
              .find((v): v is Record<string, string> => Boolean(v))
            return votes ? (
              <>
                <h5>Vote split</h5>
                <ul className="tree-list">
                  {Object.entries(votes).map(([model, label]) => <li key={model}><code>{model}</code> · {label}</li>)}
                </ul>
              </>
            ) : null
          })()}

          {(run.fallbackReason || run.trace?.fallback_reason) && (
            <p className="muted">Fallback reason: {run.fallbackReason ?? run.trace?.fallback_reason}</p>
          )}

          {run.trace?.run_steps && run.trace.run_steps.length > 0 && (
            <>
              <h5>Run steps</h5>
              <ul className="tree-list">
                {run.trace.run_steps.map((s, i) => (
                  <li key={i}>
                    <code>{s.step}</code>
                    {s.result ? ` → ${s.result}` : ''}
                    {s.ms != null ? ` · ${s.ms}ms` : ''}
                    {s.why ? ` · ${s.why}` : ''}
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
      )}

      {/* /runs history switcher */}
      {history !== null && (
        <div className="run-history">
          <h5>Recent runs</h5>
          {historyErr && <p className="error">{historyErr}</p>}
          {history.length === 0 && <p className="muted">No recorded runs yet.</p>}
          <ul className="tree-list">
            {history.map((row) => (
              <li key={row.run_id}>
                <button type="button" className="chip" onClick={() => loadRun(row)}>
                  #{row.run_id.slice(0, 6)} · {row.route ?? '?'} · {row.outcome ?? '?'}
                  {row.timestamp ? ` · ${row.timestamp}` : ''}
                </button>
              </li>
            ))}
          </ul>
          {detailErr && <p className="error">{detailErr}</p>}
          {selected && (
            <div className="card-subtle">
              <p><strong>Run #{selected.run_id.slice(0, 6)}</strong> · {selected.trace?.route ?? '?'} · {selected.trace?.outcome ?? '?'}</p>
              {selected.plain?.run && <RunBanner run={selected.plain.run} />}
              {selected.trace?.run_steps && selected.trace.run_steps.length > 0 && (
                <ul className="tree-list">
                  {selected.trace.run_steps.slice(0, 12).map((s, i) => (
                    <li key={i}><code>{s.step}</code>{s.result ? ` → ${s.result}` : ''}{s.ms != null ? ` · ${s.ms}ms` : ''}</li>
                  ))}
                </ul>
              )}
              {selected.trace?.fallback_reason && <p className="muted">Fallback reason: {selected.trace.fallback_reason}</p>}
            </div>
          )}
        </div>
      )}
    </section>
  )
}
