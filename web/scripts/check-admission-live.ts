// Wires the fourth check script (check-analyze-admission.ts) into `npm test`. That check needs a live fixture
// API; without one it prints an explicit skip — never a silent pass — and exits 0 so offline `npm test` stays green.
// Usage: node scripts/check-admission-live.ts [http://127.0.0.1:PORT]   (or set QUANTIFY_FIXTURE_URL)
import { spawnSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const url = process.argv[2] ?? process.env.QUANTIFY_FIXTURE_URL
if (!url) {
  console.log('check-analyze-admission: skipped — no fixture API URL (pass http://127.0.0.1:PORT or set QUANTIFY_FIXTURE_URL)')
  process.exit(0)
}
const target = fileURLToPath(new URL('./check-analyze-admission.ts', import.meta.url))
const r = spawnSync(process.execPath, [target, url], { stdio: 'inherit' })
process.exit(r.status ?? 1)
