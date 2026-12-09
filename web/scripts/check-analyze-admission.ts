// Run against the local fixture API: node web/scripts/check-analyze-admission.ts http://127.0.0.1:PORT
import assert from 'node:assert/strict'
import { createHash, randomUUID } from 'node:crypto'
import { fileURLToPath } from 'node:url'
import { createServer } from 'vite'
import type { AnalyzeResponse } from '../src/api.ts'
import { chunkContract, mergeAnalyses, runParts } from '../src/chunk.ts'
import { accountingText, failureAccounting, failureText, PartError } from '../src/clientPlain.ts'

const origin = new URL(process.argv[2])
assert.equal(origin.protocol, 'http:')
assert.equal(origin.hostname, '127.0.0.1')
assert.ok(origin.port)
process.env.VITE_API_URL = origin.origin
const vite = await createServer({
  root: fileURLToPath(new URL('..', import.meta.url)),
  configFile: false,
  cacheDir: 'node_modules/.cache/quantify-admission-check',
  optimizeDeps: { noDiscovery: true, include: [] },
  server: { middlewareMode: true, hmr: false, watch: null },
})

try {
  const { ApiError, callApi } = await vite.ssrLoadModule('/src/api.ts') as typeof import('../src/api.ts')
  const original = Array.from({ length: 120 }, (_, i) => (i + 1) + '. ' + 'neutral '.repeat(100) + '\n').join('')
  const dense = Array.from({ length: 33 }, (_, i) => (i + 1) + '. These are neutral words for controlled testing.').join(' ')
  assert.equal(createHash('sha256').update(original).digest('hex'), '1cf48608582b000b59c3316ad50e6e2661198d91d73c7955a66fef54d034774f')
  assert.equal(chunkContract(dense).length, 1)

  await assert.rejects(callApi('/analyze', { text: dense }), (error) => {
    assert.ok(error instanceof ApiError)
    assert.equal(error.status, 413)
    const message = failureText(error)
    assert.equal(message.reference, error.runId)
    assert.equal(message.headline, 'This section has too many clauses')
    assert.match(message.text, /33 clauses.*up to 32.*We checked none of this section\./)
    assert.match(message.next, /Split this section at complete clause boundaries/)
    return true
  })

  async function checkParts(parts: string[], contract_id: string) {
    return runParts(parts, async (text, index) => {
      try {
        return await callApi<AnalyzeResponse>('/analyze', {
          text, contract_id, part: index + 1, parts: parts.length,
        })
      } catch (error) {
        throw new PartError(index + 1, parts.length, error)
      }
    }, undefined, 4)
  }

  await assert.rejects(checkParts([dense], randomUUID()), (error) => {
    assert.ok(error instanceof PartError && error.cause instanceof ApiError)
    assert.equal(failureText(error).reference, error.cause.runId)
    assert.equal(accountingText(failureAccounting(error)), 'Known provider cost at response time was $0.00.')
    return true
  })

  await assert.rejects(checkParts(['1. Neutral words for a separate sibling part.', dense], randomUUID()), (error) => {
    assert.ok(error instanceof PartError && error.cause instanceof ApiError)
    assert.equal(error.cause.status, 413)
    const message = failureText(error)
    assert.equal(message.reference, error.cause.runId)
    assert.equal(message.headline, 'We could not finish checking this contract')
    assert.match(message.text, /section 2 of 2.*show no results.*33 clauses.*up to 32.*We checked none of this section\./)
    assert.match(message.next, /Split this section at complete clause boundaries/)
    assert.equal(accountingText(failureAccounting(error)), 'Provider cost accounting was incomplete or unknown at response time.')
    return true
  })

  const parts = chunkContract(original)
  assert.equal(parts.length, 9)
  assert.equal(Math.max(...parts.map((part) => part.length)), 11282)
  const contract = randomUUID()
  const replies = await checkParts(parts, contract)
  assert.deepEqual(replies.map((r) => r.total_clauses), [14, 14, 14, 14, 14, 14, 14, 14, 8])
  assert.deepEqual(replies.map((r) => r.trace?.contract), parts.map((_, i) => ({
    id: contract, part: i + 1, parts: parts.length,
  })))
  const merged = mergeAnalyses(replies)
  assert.equal(merged.total_clauses, 120)
  assert.deepEqual(merged.clauses.map((c) => c.text), original.trim().split('\n').map((line) => line.trim()))
  assert.deepEqual(merged.clauses.map((c) => c.position), Array.from({ length: 120 }, (_, i) => i))
  assert.equal(new Set(merged.run_ids).size, 9)
  assert.equal(merged.accounting?.knownCost, 0)
  console.log('Analyze admission client check passed: single and multipart 413, 120 ordered clauses across nine admitted parts')
} finally {
  await vite.close()
}
