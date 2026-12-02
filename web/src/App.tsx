import { useEffect, useState } from 'react'
import { BrowserRouter, NavLink, Route, Routes } from 'react-router-dom'

const API = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

type Score = {
  matched: boolean
  message?: string
  pattern_id?: string | number
  clause_type?: string
  pattern_label?: string
  similarity?: number
  exemplar?: string | null
  explanation?: string
  model_run?: string
  rate?: { per_contract_year: number; interval_90: number[]; interval_95: number[] }
  severity?: { median: number | null; interval_90: number[] | null }
  caveats?: string[]
  covariates_adjusted?: string[]
  sources?: { disputes: number; contracts: number }
}

type Item = {
  id: number
  dispute: string
  role: string
  confidence: number | null
  clause_text: string | null
  evidence_text: string | null
  severity_band?: string | null
  severity_confidence?: number | null
  severity_model?: string | null
  severity_uncertain?: boolean
}

const pct = (x: number) => `${(x * 100).toFixed(1)}%`
const usd = (x: number) => `$${Math.round(x).toLocaleString()}`

async function call<T>(path: string, body?: unknown): Promise<T> {
  const r = await fetch(API + path, {
    method: body === undefined ? 'GET' : 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (!r.ok) throw new Error(`${r.status} ${r.statusText}`)
  return r.json()
}

function Check() {
  const [text, setText] = useState('')
  const [res, setRes] = useState<Score | null>(null)
  const [err, setErr] = useState('')
  const go = () => call<Score>('/score', { text }).then(setRes, (e) => setErr(String(e)))
  return (
    <section>
      <h2>Check a clause</h2>
      <label htmlFor="clause">Clause text</label>
      <textarea id="clause" rows={6} value={text} onChange={(e) => setText(e.target.value)} />
      <button onClick={go} disabled={!text.trim()}>Check</button>
      <div role="status" aria-live="polite">
        {err && <p className="error">{err}</p>}
        {res && !res.matched && <p>{res.message}</p>}
        {res?.matched && res.rate && (
          <article className="flag">
            <h3>Flag: {res.pattern_label ?? `${res.clause_type} (${res.pattern_id})`}</h3>
            {res.similarity != null && <p>Closest wording family, cosine similarity {res.similarity.toFixed(2)}.</p>}
            {res.explanation && <p>{res.explanation}</p>}
            {res.exemplar && (
              <details>
                <summary>Most typical clause in this family (CUAD)</summary>
                <blockquote>{res.exemplar}</blockquote>
              </details>
            )}
            {res.model_run?.startsWith('SYNTHETIC') && (
              <p className="synthetic"><strong>SYNTHETIC outcomes.</strong> The rate and loss below are fitted to simulated disputes, not real ones. The wording family above is real.</p>
            )}
            <p>
              Dispute rate {pct(res.rate.per_contract_year)} per contract-year (90% interval{' '}
              {pct(res.rate.interval_90[0])} to {pct(res.rate.interval_90[1])}).
            </p>
            {res.severity?.median != null && res.severity.interval_90 && (
              <p>
                Median loss {usd(res.severity.median)} (90% interval {usd(res.severity.interval_90[0])} to{' '}
                {usd(res.severity.interval_90[1])}).
              </p>
            )}
            <p>Adjusted for: {res.covariates_adjusted?.join(', ') || 'nothing'}.</p>
            <h4>Caveats</h4>
            <ul>{res.caveats?.map((c) => <li key={c}>{c}</li>)}</ul>
            <p>Sources: {res.sources?.disputes} disputes, {res.sources?.contracts} contracts.{res.model_run && ` Model run: ${res.model_run}.`}</p>
          </article>
        )}
      </div>
    </section>
  )
}

function Review() {
  const [items, setItems] = useState<Item[]>([])
  const [err, setErr] = useState('')
  const [editing, setEditing] = useState<number | null>(null)
  const [draft, setDraft] = useState('')
  const load = () => call<Item[]>('/review').then(setItems, (e) => setErr(String(e)))
  useEffect(() => { load() }, [])
  const act = (id: number, action: string, body: unknown = {}) =>
    call(`/review/${id}/${action}`, body).then(() => { setEditing(null); load() }, (e) => setErr(String(e)))
  return (
    <section>
      <h2>Review queue ({items.length} pending)</h2>
      <p>Model proposals linking real ASBCA decisions to contract clauses. None has been checked by a lawyer yet.</p>
      {err && <p className="error" role="alert">{err}</p>}
      {items.length === 0 && <p>Nothing pending.</p>}
      <ul className="queue">
        {items.map((i) => (
          <li key={i.id}>
            <p><strong>{i.dispute}</strong> ({i.role}, confidence {i.confidence ?? 'n/a'})</p>
            {i.severity_band && (
              <p className="severity">
                Money at stake:{' '}
                <strong>{i.severity_uncertain ? `uncertain (leans ${i.severity_band})` : i.severity_band}</strong> (model {i.severity_model}, confidence{' '}
                {i.severity_confidence?.toFixed(2) ?? 'n/a'}; unchecked)
              </p>
            )}
            <blockquote>{i.clause_text}</blockquote>
            <p>Evidence span: <mark>{i.evidence_text}</mark></p>
            {editing === i.id ? (
              <>
                <label htmlFor={`ev-${i.id}`}>Edited evidence span</label>
                <input id={`ev-${i.id}`} value={draft} onChange={(e) => setDraft(e.target.value)} />
                <button onClick={() => act(i.id, 'edit', { evidence_text: draft })}>Save edit</button>
                <button onClick={() => setEditing(null)}>Cancel</button>
              </>
            ) : (
              <>
                <button onClick={() => act(i.id, 'approve')}>Approve</button>
                <button onClick={() => act(i.id, 'reject')}>Reject</button>
                <button onClick={() => { setEditing(i.id); setDraft(i.evidence_text ?? '') }}>Edit</button>
              </>
            )}
          </li>
        ))}
      </ul>
    </section>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <header>
        <h1>Quantify demo</h1>
        <nav aria-label="Main">
          <NavLink to="/">Check a clause</NavLink> <NavLink to="/review">Review queue</NavLink>
        </nav>
      </header>
      <main>
        <Routes>
          <Route path="/" element={<Check />} />
          <Route path="/review" element={<Review />} />
        </Routes>
      </main>
    </BrowserRouter>
  )
}
