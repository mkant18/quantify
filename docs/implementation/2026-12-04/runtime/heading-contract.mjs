// Structural short-heading check via the actual full-contract entry point.
import { mkdir, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { pathToFileURL } from 'node:url'
const root = process.cwd()
const { chromium } = await import(pathToFileURL(path.join(root, 'web/node_modules/@playwright/test/index.mjs')))
const out = path.join(root, 'docs/implementation/2026-12-04/runtime/browser-heading-contract-01')
await mkdir(out)
await writeFile(path.join(out, 'plan.json'), JSON.stringify({ input: '1.', route: '/analyze', purpose: 'structural short-heading coverage only', server_manifest: 'runtime-frozen-01' }, null, 2), { flag: 'wx' })
const browser = await chromium.launch({ headless: true })
const report = {}
try {
 const page = await browser.newPage()
 await page.goto('http://127.0.0.1:5176')
 await page.getByRole('button', { name: 'Full contract draft' }).click()
 await page.locator('#clause').fill('1.')
 const pending = page.waitForResponse(r => new URL(r.url()).pathname === '/analyze', { timeout: 180000 })
 await page.getByRole('button', { name: 'Analyze full contract', exact: true }).click()
 const response = await pending
 report.status = response.status(); report.body = await response.json()
 await page.locator('[role="status"][aria-busy="false"]').waitFor({ timeout: 180000 })
 report.visible = await page.locator('body').innerText()
 await page.screenshot({ path: path.join(out, 'heading.png'), fullPage: true })
} catch (e) { report.error = String(e) }
finally { await browser.close(); await writeFile(path.join(out, 'report.json'), JSON.stringify(report, null, 2), { flag: 'wx' }) }
console.log(JSON.stringify({ status: report.status, error: report.error, clauses: report.body?.clauses?.map(c => ({ text: c.text, retrieval_status: c.retrieval_status, trace: c.trace?.outcome })) }))
if (report.error) process.exitCode = 1
