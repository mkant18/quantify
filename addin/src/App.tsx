import { useState } from 'react'

const API = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

type Score = {
  unusual_wording?: boolean
  matched: boolean
  message?: string
  pattern_id?: string
  clause_type?: string
  rate?: { per_contract_year: number; interval_90: number[] }
  severity?: { median: number | null; interval_90: number[] | null }
  caveats?: string[]
  sources?: { disputes: number; contracts: number }
}

const pct = (x: number) => `${(x * 100).toFixed(1)}%`
const usd = (x: number) => `$${Math.round(x).toLocaleString()}`

export default function App() {
  const [text, setText] = useState('')
  const [res, setRes] = useState<Score | null>(null)
  const [msg, setMsg] = useState('')
  const [suggestion, setSuggestion] = useState('')

  async function check() {
    setMsg('')
    try {
      const t = await Word.run(async (ctx) => {
        const sel = ctx.document.getSelection()
        sel.load('text')
        await ctx.sync()
        return sel.text
      })
      setText(t)
      const r = await fetch(`${API}/score`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: t }),
      })
      if (!r.ok) throw new Error(`${r.status} ${r.statusText}`)
      setRes(await r.json())
    } catch (e) {
      setMsg(String(e))
    }
  }

  // Tracked-change write: turn tracking on, then replace the selection. Word records the replace as
  // delete + insert by the current user. Needs WordApi 1.4. NOT verified in Word (see docs/setup/decisions-ws6.md).
  async function suggest() {
    try {
      await Word.run(async (ctx) => {
        ctx.document.changeTrackingMode = Word.ChangeTrackingMode.trackAll
        ctx.document.getSelection().insertText(suggestion, Word.InsertLocation.replace)
        await ctx.sync()
      })
      setMsg('Suggested edit written as a tracked change.')
    } catch (e) {
      setMsg(String(e))
    }
  }

  return (
    <main>
      <h1>Quantify (demo, synthetic data)</h1>
      <button onClick={check}>Check selected clause</button>
      <div role="status" aria-live="polite">
        {msg && <p>{msg}</p>}
        {res && !res.matched && <p>{res.message}</p>}
        {res?.matched && res.rate && (
          <article className="flag">
            <h2>Flag: {res.clause_type}</h2>
            {res.unusual_wording && <p>Unusual wording: unlike any known family of this type, so the figures below may not apply.</p>}
            <p>
              Dispute rate {pct(res.rate.per_contract_year)} per contract-year (90% interval{' '}
              {pct(res.rate.interval_90[0])} to {pct(res.rate.interval_90[1])}).
            </p>
            {res.severity?.median != null && res.severity.interval_90 && (
              <p>Median loss {usd(res.severity.median)} ({usd(res.severity.interval_90[0])} to {usd(res.severity.interval_90[1])}).</p>
            )}
            <ul>{res.caveats?.map((c) => <li key={c}>{c}</li>)}</ul>
            <p>Sources: {res.sources?.disputes} disputes, {res.sources?.contracts} contracts.</p>
          </article>
        )}
      </div>
      {text && (
        <>
          <label htmlFor="sug">Replacement wording</label>
          <textarea id="sug" rows={4} value={suggestion} onChange={(e) => setSuggestion(e.target.value)} />
          <button onClick={suggest} disabled={!suggestion.trim()}>Suggest edit (tracked)</button>
        </>
      )}
    </main>
  )
}
