// Execute the production chunker, scheduler and merge against the isolated HTTP server.
import { readFileSync, writeFileSync } from 'node:fs'
import { createHash, randomUUID } from 'node:crypto'
import { spawnSync } from 'node:child_process'
import { performance } from 'node:perf_hooks'
import { chunkContract, runParts, mergeAnalyses, summarizeChecks } from '../../../../../web/src/chunk.ts'

const [manifestPath, receiptPath, pid, kind, outputPath] = process.argv.slice(2)
if (!manifestPath || !receiptPath || !pid || !['structural', 'natural'].includes(kind) || !outputPath) throw Error('invalid arguments')
const sha = x => createHash('sha256').update(x).digest('hex')
const helperHash = sha(readFileSync(new URL(import.meta.url)))
const root = process.cwd()
const verifier = `import hashlib,json,psutil,sys\nfrom pathlib import Path\nfrom eval import preflight as pf\nm=Path(sys.argv[1]).resolve(); r=Path(sys.argv[2]).resolve(); p=psutil.Process(int(sys.argv[3])); x=pf.verify(m); receipt=json.loads(r.read_text(encoding='utf-8-sig')); c=p.cmdline(); assert receipt['manifest_sha256']==hashlib.sha256(m.read_bytes()).hexdigest() and receipt['policy']==x['policy'] and receipt['port']==8877; assert 'eval.implementation_server' in c and str(m).lower() in [i.lower() for i in c] and str(r).lower() in [i.lower() for i in c]; assert any(i.status==psutil.CONN_LISTEN and i.laddr.ip=='127.0.0.1' and i.laddr.port==8877 for i in p.net_connections(kind='tcp')); print(json.dumps({'receipt':receipt,'command':c,'rss_before':p.memory_info().rss,'available_before':psutil.virtual_memory().available}))`
const check = spawnSync('M:/Coding_Projects/quantify/.venv/Scripts/python.exe', ['-B', '-c', verifier, manifestPath, receiptPath, pid], { cwd: root, encoding: 'utf8' })
if (check.status !== 0) throw Error(`server verification failed: ${check.stderr}`)
const identity = JSON.parse(check.stdout)
const manifestHash = sha(readFileSync(manifestPath))
const plan = JSON.parse(readFileSync('docs/implementation/2026-12-04/runtime/admission-helpers-01/plan.json', 'utf8'))
if (!plan.manifests.includes(manifestHash) || plan.multipart_helper_sha256 !== helperHash) throw Error('helper or manifest not bound by plan')
const fixture = Array.from({ length: 120 }, (_, i) => `${i + 1}. ${'neutral '.repeat(100)}\n`).join('')
const natural = readFileSync('docs/implementation/2026-12-04/runtime/source-agreement-v1.txt', 'utf8')
const provenance = readFileSync('docs/implementation/2026-12-04/runtime/source-agreement-v1.provenance.json')
if (sha(fixture) !== plan.structural_sha256 || sha(natural) !== plan.natural_sha256 || sha(provenance) !== plan.provenance_sha256) throw Error('input identity mismatch')
const input = kind === 'structural' ? fixture : natural
const parts = chunkContract(input)
const contractId = randomUUID()
const requests = []
const pending = []
let active = 0
let peak = 0
const started = performance.now()
let merged = null
let failure = null
try {
  const responses = await runParts(parts, (part, i) => {
    const task = (async () => {
      const begin = performance.now()
      active++
      peak = Math.max(peak, active)
      const row = { part: i + 1, parts: parts.length, contract_id: contractId, chars: part.length, input_sha256: sha(part) }
      try {
        const response = await fetch('http://127.0.0.1:8877/analyze', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ text: part, contract_id: contractId, part: i + 1, parts: parts.length }),
          signal: AbortSignal.timeout(80000),
        })
        row.status = response.status
        row.body = await response.json()
        if (!response.ok) throw Error(`HTTP ${response.status}`)
        return row.body
      } catch (e) {
        row.error = String(e)
        throw e
      } finally {
        row.elapsed_ms = Math.round((performance.now() - begin) * 1000) / 1000
        requests.push(row)
        active--
      }
    })()
    pending.push(task)
    return task
  }, undefined, 4)
  merged = mergeAnalyses(responses)
} catch (e) {
  failure = String(e)
  await Promise.allSettled(pending)
}
requests.sort((a, b) => a.part - b.part)
const result = { scope: kind === 'natural' ? 'runtime-only, semantics unknown; not accuracy or tuning' : 'neutral structural fixture',
  manifest_sha256: manifestHash, helper_sha256: helperHash, identity,
  input_sha256: sha(input), provenance_sha256: sha(provenance), contract_id: contractId,
  part_count: parts.length, peak_concurrency: peak, wall_ms: Math.round((performance.now()-started)*1000)/1000,
  failure, requests, merged, summary: merged ? summarizeChecks(merged.clauses) : null,
  merged_positions_contiguous: merged ? merged.clauses.every((c, i) => c.position === i) : false,
  merged_preserves_part_order: merged ? JSON.stringify(merged.clauses.map(c => c.text)) === JSON.stringify(requests.flatMap(r => (r.body?.clauses || []).map(c => c.text))) : false }
writeFileSync(outputPath, JSON.stringify(result, null, 2) + '\n', { flag: 'wx' })
if (failure) process.exitCode = 1
