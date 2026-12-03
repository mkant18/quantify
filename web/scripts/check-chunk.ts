// Self-check for web/src/chunk.ts. Run: node web/scripts/check-chunk.ts
import assert from 'node:assert/strict'
import { chunkContract, mergeAnalyses } from '../src/chunk.ts'

const sections = Array.from({ length: 30 }, (_, i) => `${i + 1}. Heading ${i + 1}. ${'word '.repeat(200)}\ncontinued line of section ${i + 1}.`)
const text = sections.join('\n')
const parts = chunkContract(text, 3000)
assert.ok(parts.length > 1)
assert.equal(parts.join('\n'), text) // nothing lost or reordered
for (const p of parts) assert.match(p, /^\d+\. Heading/) // every part starts at a section, so no clause is cut
assert.deepEqual(chunkContract('short contract'), ['short contract'])
assert.equal(chunkContract('x'.repeat(10) + '\n' + 'y'.repeat(30000), 12000).length, 2) // runaway section still splits

const r = (n: number, f: number, terms: string[]) => ({
  total_clauses: n, flagged_count: f, abstained_count: n - f,
  clauses: Array.from({ length: n }, (_, i) => ({ position: i, heading: null, text: 't', matched: false, flag: { matched: false } })),
  key_terms: { ok: true, backend: 'scaledown-extract', parties: terms, dates: [{ value: 'January 1, 2027' }], amounts: [] },
})
const m = mergeAnalyses([r(3, 1, ['Acme']), r(2, 2, ['Acme', 'Beta'])] as never)
assert.equal(m.total_clauses, 5)
assert.equal(m.flagged_count, 3)
assert.deepEqual(m.clauses.map((c) => c.position), [0, 1, 2, 3, 4])
assert.deepEqual(m.key_terms?.parties, ['Acme', 'Beta'])
assert.equal(m.key_terms?.dates.length, 1)
console.log('chunk self-check ok')
