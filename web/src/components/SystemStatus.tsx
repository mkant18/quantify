// Header "System & Roadmap Status" popover: live hosted-runtime status from GET /health, the deferred-roadmap
// notices (D48 / D50), corpus counts folded in from the old "Firm Beta & Graph" page, and the honest-status
// note folded in from the old "How to use this" guide. Also renders the explicit degraded-mode pill.
import { useEffect, useState } from 'react'
import { callApi, type Health, type Overview } from '../api'
import { degradedStatus } from '../workbenchModel'

export function SystemStatus() {
  const [health, setHealth] = useState<Health | null>(null)
  const [failed, setFailed] = useState(false)
  const [overview, setOverview] = useState<Overview | null>(null)
  const [open, setOpen] = useState(false)

  const load = () => {
    callApi<Health>('/health').then(
      (h) => { setHealth(h); setFailed(false) },
      () => setFailed(true),
    )
  }

  useEffect(() => {
    load()
  }, [])

  useEffect(() => {
    if (open) callApi<Overview>('/overview').then(setOverview, () => {})
  }, [open])

  const degraded = degradedStatus(health, failed)

  const roadmapNote = (key: string, label: string) => {
    const state = health?.roadmap?.[key]
    return `${label}: ${state === 'planned' ? 'On Roadmap' : state ?? 'Unknown'}`
  }

  return (
    <div className="system-status">
      {degraded.degraded && (
        <span className="degraded-pill" role="status" title={degraded.reason}>⚠ {degraded.reason}</span>
      )}
      <button
        type="button"
        className="chip"
        aria-expanded={open}
        aria-haspopup="dialog"
        onClick={() => setOpen((v) => !v)}
        onKeyDown={(e) => { if (e.key === 'Escape') setOpen(false) }}
      >
        System &amp; Roadmap Status
      </button>
      {open && (
        <div className="popover card" role="dialog" aria-label="System and roadmap status">
          <h3 style={{ marginTop: 0 }}>Hosted runtime</h3>
          {failed ? (
            <p className="error" role="alert">Backend unreachable — live status unavailable. No findings are being invented.</p>
          ) : health ? (
            <table className="status-table">
              <tbody>
                <tr>
                  <th>Runtime</th>
                  <td>{health.runtime_mode === 'hosted_api' ? 'Hosted API (Decision 48)' : health.runtime_mode}</td>
                </tr>
                <tr>
                  <th>OpenRouter</th>
                  <td>
                    {health.providers?.openrouter?.configured
                      ? `configured · ${health.providers.openrouter.embed_model ?? '?'} + ${health.providers.openrouter.rerank_model ?? '?'}`
                      : <span className="badge badge-sim">key missing</span>}
                  </td>
                </tr>
                <tr>
                  <th>TypeSafe (Jev)</th>
                  <td>
                    {health.providers?.typesafe?.configured
                      ? `configured · ${health.providers.typesafe.model ?? 'jev'}`
                      : <span className="badge badge-sim">key missing</span>}
                  </td>
                </tr>
                <tr>
                  <th>Database</th>
                  <td>{health.db?.connected ? 'connected' : <span className="badge badge-sim">offline</span>}</td>
                </tr>
                {health.spend?.monthly_status && (
                  <tr>
                    <th>Spend cap</th>
                    <td>
                      {health.spend.monthly_status}
                      {health.spend.monthly_remaining_usd != null ? ` · $${health.spend.monthly_remaining_usd.toFixed(2)} remaining` : ''}
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          ) : (
            <p className="muted">Loading runtime status…</p>
          )}

          <h3>Roadmap</h3>
          <ul className="tree-list">
            <li>{roadmapNote('local_only_edition', 'Zero-Egress Local-Only Edition')}</li>
            <li>{roadmapNote('word_addin', 'Word Add-in')}</li>
          </ul>

          {overview && (
            <>
              {/* Fail closed: only the Postgres corpus is real; the no-database fallback is a SYNTHETIC seed. */}
              <h3>{overview.repo === 'postgres' ? 'Corpus (real data)' : 'Corpus (SYNTHETIC demo seed, no database)'}</h3>
              <p className="muted" style={{ marginTop: 0 }}>
                {overview.counts.contracts.toLocaleString()} SEC contracts · {overview.counts.clauses.toLocaleString()} clauses ·{' '}
                {overview.counts.patterns.toLocaleString()} wording families · {overview.counts.disputes.toLocaleString()} US disputes indexed.
                Designed to run on your firm&apos;s systems with attorney review in the loop.
              </p>
            </>
          )}

          <h3>Honest status</h3>
          <p style={{ marginBottom: 0 }}>
            Contracts and disputes are real; <strong>dispute rates and dollar figures are synthetic</strong> until enough
            human-reviewed dispute-to-clause links exist. The Simulated Risk Preview toggle keeps those figures hidden by default.
          </p>
        </div>
      )}
    </div>
  )
}
