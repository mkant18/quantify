// Review-packet screenshots for the Graph view: assert, then capture. Read-only.
// Needs Postgres (loaded), `npm run dev` on :5173 and an API running the code under test.
// The web app calls :8000; set API_URL to another port (e.g. http://localhost:8001) to test a second API without stopping the demo.
// Run: node scripts/verify-graph.mjs <outdir>
import { chromium, expect } from '@playwright/test'
import fs from 'node:fs'

const out = process.argv[2] ?? 'evidence'
fs.mkdirSync(out, { recursive: true })
const APP = process.env.APP_URL ?? 'http://localhost:5173'
const API = process.env.API_URL ?? 'http://localhost:8000'
let n = 0
const shot = (page, name) => page.screenshot({ path: `${out}/${String(++n).padStart(2, '0')}-${name}.png`, fullPage: true })

const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1280, height: 900 } })
if (API !== 'http://localhost:8000') await page.route('http://localhost:8000/**', r => r.continue({ url: r.request().url().replace('http://localhost:8000', API) }))
const errors = []
page.on('pageerror', e => errors.push(e.message))
try {
  // Similar-wording proposals never masquerade as exact-agreement links.
  const g = await (await page.request.get(`${API}/graph`)).json()
  const kind = Object.fromEntries(g.nodes.map(x => [x.id, x.kind]))
  const count = k => g.nodes.filter(x => x.kind === k).length
  expect(g.edges.every(e => kind[e.source] && kind[e.target])).toBe(true)
  expect(g.edges.filter(e => !['litigation', 'analogy'].includes(e.kind)).some(e => [kind[e.source], kind[e.target]].sort().join() === 'contract,dispute')).toBe(false)
  const actual = g.edges.filter(e => e.kind === 'litigation')
  expect(actual.every(e => kind[e.source] === 'contract' && kind[e.target] === 'dispute' && e.status === 'identity_checked')).toBe(true)
  const analogies = g.edges.filter(e => e.kind === 'analogy')
  expect(analogies.every(e => kind[e.source] === 'contract' && kind[e.target] === 'dispute' && e.status === 'research_reviewed' && Number.isInteger(e.clause_id))).toBe(true)
  const research = [...actual, ...analogies]
  const att = g.edges.filter(e => e.kind === 'attribution')
  expect(count('family')).toBeGreaterThan(100)
  expect(att.length).toBeGreaterThan(0)
  expect(new Set(att.map(e => e.source + e.target)).size).toBe(att.length)

  // 1. Whole map: one cluster title per clause type, one node per family, legend counts from the API.
  await page.goto(APP)
  await page.getByRole('link', { name: 'Graph', exact: true }).click()
  const svg = page.locator('.graph-canvas > svg')
  await expect(svg.locator('.g-title')).toHaveCount(count('type') + (research.length ? 1 : 0))
  await expect(svg.locator('.g-node.g-family')).toHaveCount(count('family'))
  await expect(svg.locator('.g-node.g-dispute')).toHaveCount(count('dispute'))
  await expect(svg.locator('.g-node.g-contract')).toHaveCount(new Set(research.map(e => e.source)).size)
  await expect(page.locator('.graph-legend')).toContainText(`Wording family (${count('family')})`)
  await expect(page.locator('.graph-panel')).toContainText(`${new Set(att.map(e => e.source)).size} of ${g.meta.disputes_total.toLocaleString('en-US')} indexed disputes`)
  await shot(page, 'whole-map')

  // 2. Hover reads out the node under the pointer.
  const fam = g.nodes.find(x => x.id === att[0].target)
  await svg.locator(`[aria-label="Wording family: ${fam.label}"]`).hover()
  await expect(page.locator('.graph-readout')).toContainText(fam.label)
  await shot(page, 'hover-readout')

  // 3. Open that family: it becomes the centre, its contracts and dispute appear, figures are marked SYNTHETIC.
  await svg.locator(`[aria-label="Wording family: ${fam.label}"]`).click()
  const members = g.edges.filter(e => e.kind === 'member' && e.source === fam.id)
  await expect(svg.locator('.g-node.center')).toHaveAttribute('aria-label', `Wording family: ${fam.label}`)
  await expect(svg.locator('.g-node.g-contract')).toHaveCount(Math.min(members.length, 60 - 1 - att.filter(e => e.target === fam.id).length))
  await expect(svg.locator('.g-node.g-dispute')).toHaveCount(att.filter(e => e.target === fam.id).length)
  await expect(svg.locator('.g-node.g-type')).toHaveCount(1)
  await expect(svg.locator('.g-edge-attribution.unreviewed')).toHaveCount(att.filter(e => e.target === fam.id && e.status === 'proposed').length)
  const panel = page.locator('.graph-panel')
  await expect(panel).toContainText('SYNTHETIC')
  await expect(panel).toContainText(`Contract (${members.length})`)
  await expect(panel).toContainText('model-proposed, not reviewed')
  await shot(page, 'family-focus-contracts-and-dispute')

  // 4. Walk on to a contract by keyboard: it becomes the centre and shows every family it has clauses in.
  const hop = members.map(e => e.target).find(c => g.edges.filter(e => e.kind === 'member' && e.target === c).length > 1) ?? members[0].target
  const node = svg.locator(`[aria-label="Contract: ${kind[hop] && g.nodes.find(x => x.id === hop).label}"]`)
  await node.focus()
  await page.keyboard.press('Enter')
  await expect(svg.locator('.g-node.center')).toHaveClass(/g-contract/)
  await expect(svg.locator('.g-node.g-family')).toHaveCount(g.edges.filter(e => e.kind === 'member' && e.target === hop).length)
  await expect(svg.locator('.g-node.g-dispute')).toHaveCount(0)
  await expect(page.locator('.graph-trail button')).toHaveCount(3)
  await shot(page, 'contract-focus-by-keyboard')

  // 5. The path steps back: selecting the family in the trail drops the contract.
  await page.locator('.graph-trail button').nth(1).click()
  await expect(svg.locator('.g-node.center')).toHaveClass(/g-family/)
  await expect(page.locator('.graph-trail button')).toHaveCount(2)

  // 6. Search finds a dispute; its only link goes to a wording family, and the panel says the contracts were not in the dispute.
  const disp = g.nodes.find(x => x.id === att[0].source)
  await page.getByLabel('Find a node').fill(disp.label.slice(0, 11))
  await page.locator('.graph-hits button', { hasText: disp.label }).click()
  await expect(svg.locator('.g-node.center')).toHaveAttribute('aria-label', `Dispute: ${disp.label}`)
  await expect(svg.locator('.g-node.g-contract')).toHaveCount(0)
  await expect(svg.locator('.g-node.g-family')).toHaveCount(att.filter(e => e.source === disp.id).length)
  await expect(panel).toContainText('It does not identify the contracts in that family as parties to this dispute')
  await expect(page.locator('.graph-trail button')).toHaveCount(2) // search starts a new path: the map, then the dispute
  await shot(page, 'search-to-dispute')

  // 7. A clause type with many families, then zoom and back to the map.
  await page.locator('.graph-trail button').first().click()
  await expect(svg.locator('.g-title')).toHaveCount(count('type') + (research.length ? 1 : 0))
  await page.getByRole('button', { name: 'Zoom in' }).click()
  await page.getByRole('button', { name: 'Zoom in' }).click()
  await expect(svg.locator('> g')).toHaveAttribute('transform', /scale\(1\.5625\)/)
  await shot(page, 'map-zoomed')
  await page.getByRole('button', { name: 'Reset' }).click()
  const big = g.nodes.filter(x => x.kind === 'type').map(t => [t, g.edges.filter(e => e.source === t.id).length]).sort((a, b) => b[1] - a[1])[0]
  await svg.locator(`[aria-label="Clause type: ${big[0].label}"]`).click()
  await expect(svg.locator('.g-node.g-family')).toHaveCount(Math.min(big[1], 60))
  await shot(page, 'clause-type-focus')

  // 8. Narrow screen: the panel drops below the canvas and nothing overflows sideways.
  await page.setViewportSize({ width: 390, height: 800 })
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
  await shot(page, 'narrow-screen')

  expect(errors).toEqual([])
  console.log(`ok: ${n} screenshots in ${out}`)
} catch (e) {
  await page.screenshot({ path: `${out}/zz-failure.png`, fullPage: true })
  console.error('FAIL', e.message)
  process.exitCode = 1
} finally {
  await browser.close()
}
