// Edge-case self-check for web/src/chunk.ts. Run: node web/scripts/check-chunk-edges.ts
import assert from 'node:assert/strict'
import { chunkContract, mergeAnalyses, runParts } from '../src/chunk.ts'

// chunkContract
assert.deepEqual(chunkContract(''), [])
assert.deepEqual(chunkContract('  \n \n'), [])
assert.deepEqual(chunkContract('one line'), ['one line'])
const sec = (n: number, words: number) => `${n}. Heading ${n}. ${'w '.repeat(words)}`
const text = [1, 2, 3, 4].map((n) => sec(n, 100)).join('\n')
assert.equal(chunkContract(text, 1_000_000).length, 1) // fits in one part
const parts = chunkContract(text, 300)
assert.ok(parts.length > 1 && parts.every((p) => /^\d\. Heading/.test(p)))
assert.equal(parts.join('\n'), text)
// "Section N" and "ARTICLE IV" also start a part; a plain sentence line never does
const mixed = ['Section 1 ' + 'a'.repeat(100), 'continued text ' + 'b'.repeat(100), 'ARTICLE IV ' + 'c'.repeat(100)].join('\n')
const mp = chunkContract(mixed, 150)
assert.equal(mp.length, 2)
assert.ok(mp[0].startsWith('Section 1') && mp[1].startsWith('ARTICLE IV'))
assert.equal(mp.join('\n'), mixed)
// no heading at all: splits only once a part passes twice the size, so nothing is cut mid-line
const flat = Array.from({ length: 50 }, (_, i) => `line ${i} ` + 'x'.repeat(90)).join('\n')
const fp = chunkContract(flat, 1000)
assert.ok(fp.length > 1 && fp.every((p) => p.length <= 2100))
assert.equal(fp.join('\n'), flat)

// mergeAnalyses
const clause = (position: number) => ({ position, heading: null, text: 't', matched: false, flag: { matched: false } })
const r = (n: number, f: number, kt?: object) => ({ total_clauses: n, flagged_count: f, abstained_count: n - f, clauses: Array.from({ length: n }, (_, i) => clause(i)), key_terms: kt })
const none = mergeAnalyses([r(2, 1), r(1, 0)] as never)
assert.equal(none.key_terms, undefined) // no part reported key terms
assert.deepEqual(none.clauses.map((c) => c.position), [0, 1, 2])
assert.equal(none.abstained_count, 2)
const one = mergeAnalyses([r(2, 0)] as never)
assert.equal(one.total_clauses, 2)
const kt = (ok: boolean, parties: string[], amounts: { value: string }[]) => ({ ok, backend: 'b', parties, dates: [], amounts })
const merged = mergeAnalyses([r(1, 0, kt(false, ['A'], [{ value: '$5' }])), r(1, 0), r(1, 0, kt(true, ['A', 'B'], [{ value: '$5' }, { value: '$6' }]))] as never)
assert.equal(merged.key_terms?.ok, true) // ok if any part's extraction worked
assert.deepEqual(merged.key_terms?.parties, ['A', 'B'])
assert.deepEqual(merged.key_terms?.amounts.map((a) => a.value), ['$5', '$6'])
assert.deepEqual(merged.clauses.map((c) => c.position), [0, 1, 2])
const failed = mergeAnalyses([r(1, 0, kt(false, [], []))] as never)
assert.equal(failed.key_terms?.ok, false)
// runParts: order + concurrency cap on the happy path
const tick = () => new Promise((res) => setTimeout(res, 5))
const twelve = Array.from({ length: 12 }, (_, i) => String(i))
let inFlight = 0
let peak = 0
const okRes = await runParts(twelve, async (p) => {
  peak = Math.max(peak, ++inFlight)
  await tick()
  inFlight--
  return `r${p}`
}, undefined, 4)
assert.deepEqual(okRes, twelve.map((p) => `r${p}`))
assert.ok(peak > 1 && peak <= 4)
// runParts: after the first failure no new part starts and onDone stays silent
let rejected = false
let startedAfter = 0
let doneAfter = 0
await assert.rejects(
  runParts(twelve, async (p) => {
    if (rejected) startedAfter++
    await tick()
    if (p === '1') throw new Error('boom')
    return p
  }, () => { if (rejected) doneAfter++ }, 4).catch((e) => { rejected = true; throw e }),
  /boom/,
)
await tick(); await tick(); await tick() // let in-flight calls settle
assert.equal(startedAfter, 0)
assert.equal(doneAfter, 0)
console.log('chunk edge self-check ok')
