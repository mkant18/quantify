// Times /analyze on a long contract the way the web app sends it. Run: node web/scripts/time-long-contract.ts <file> [API]
import { readFileSync } from 'node:fs'
import { chunkContract, mergeAnalyses } from '../src/chunk.ts'
const text = readFileSync(process.argv[2], 'utf8')
const API = process.argv[3] ?? 'https://quantify-demo-one.vercel.app/api'
const parts = chunkContract(text)
const t0 = Date.now()
const results = new Array(parts.length)
let next = 0
const worker = async () => {
  while (next < parts.length) {
    const i = next++
    const r = await fetch(`${API}/analyze`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text: parts[i] }) })
    if (!r.ok) throw new Error(`part ${i}: HTTP ${r.status}`)
    results[i] = await r.json()
  }
}
await Promise.all(Array.from({ length: Math.min(4, parts.length) }, worker))
const m = mergeAnalyses(results)
const st = {}
for (const c of m.clauses) { const k = c.matched ? c.flag.verification?.status ?? 'none' : (c.flag.message ?? '').includes('both rejected') ? 'unconfirmed' : 'abstain'; st[k] = (st[k] ?? 0) + 1 }
console.log(`${text.length} chars, ${parts.length} parts, ${((Date.now() - t0) / 1000).toFixed(1)} s; segmented ${m.total_clauses}, flagged ${m.flagged_count}`, st)
