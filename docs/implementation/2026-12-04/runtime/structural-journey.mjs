// Structural presentation checks only; the injected 503 is not relevance evidence.
import { readFile, mkdir, writeFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import path from 'node:path'
import { pathToFileURL } from 'node:url'
const root = process.cwd()
const { chromium } = await import(pathToFileURL(path.join(root, 'web/node_modules/@playwright/test/index.mjs')))
const out = path.join(root, 'docs/implementation/2026-12-04/runtime/browser-structural-01')
const input = '1.'
const manifest = await readFile(path.join(root, 'docs/implementation/2026-12-04/runs/runtime-frozen-01/manifest.json'))
await mkdir(out)
await writeFile(path.join(out, 'plan.json'), JSON.stringify({ input, purpose: 'structural heading and injected transport failure only', manifest_sha256: createHash('sha256').update(manifest).digest('hex'), cases: ['real_short_heading', 'intercepted_503'] }, null, 2), { flag: 'wx' })
const results = []
const browser = await chromium.launch({ headless: true })
try {
  for (const mode of ['real_short_heading', 'intercepted_503']) {
    const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
    if (mode === 'intercepted_503') await page.route('**/score', route => route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'structural injected failure' }) }))
    await page.goto('http://127.0.0.1:5176')
    await page.locator('#clause').fill(input)
    const pending = page.waitForResponse(r => new URL(r.url()).pathname === '/score', { timeout: 180000 })
    await page.getByRole('button', { name: 'Check', exact: true }).click()
    const response = await pending
    const body = await response.json()
    await page.locator('[role="status"][aria-busy="false"]').waitFor({ timeout: 180000 })
    const text = await page.locator('body').innerText()
    await page.screenshot({ path: path.join(out, `${mode}.png`), fullPage: true })
    results.push({ mode, status: response.status(), body, visible: text, alert: await page.getByRole('alert').count() })
    await page.close()
  }
} catch (error) { results.push({ error: String(error) }) }
finally { await browser.close(); await writeFile(path.join(out, 'report.json'), JSON.stringify(results, null, 2), { flag: 'wx' }) }
console.log(JSON.stringify({ output: out, results: results.map(({ mode, status, alert, error }) => ({ mode, status, alert, error })) }))
if (results.length !== 2 || results.some(x => x.error)) process.exitCode = 1
