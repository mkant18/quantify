import { chromium } from '../../../../web/node_modules/@playwright/test/index.mjs'
import { readFileSync, writeFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { spawnSync } from 'node:child_process'
import path from 'node:path'

const root = process.cwd()
const out = path.resolve(process.argv[2])
const sha = b => createHash('sha256').update(b).digest('hex')
const helper = sha(readFileSync(new URL(import.meta.url)))
const plan = JSON.parse(readFileSync(path.join(out, 'plan.json'), 'utf8'))
if (helper !== plan.helper_sha256) throw Error('helper differs from predeclared plan')
const manifestPath = path.resolve(plan.manifest_path)
const receiptPath = path.resolve(plan.receipt_path)
const manifest = readFileSync(manifestPath)
const source = readFileSync(plan.natural_path)
const provenance = readFileSync(plan.provenance_path)
const corpus = readFileSync('eval/manifest.json')
const input = JSON.parse(corpus).examples.find(x => x.id === 'ex_101' && x.split === 'dev').input.text
const dense = Array.from({ length: 33 }, (_, i) => `${i+1}. ${'neutral '.repeat(8)}\n`).join('')
for (const [actual, expected] of [[sha(manifest),plan.manifest_sha256],[sha(source),plan.natural_sha256],
  [sha(provenance),plan.provenance_sha256],[sha(corpus),plan.corpus_sha256],[sha(input),plan.ex101_sha256],
  [sha(dense),plan.dense_sha256]]) if (actual !== expected) throw Error('plan input identity mismatch')
const verifier = `import hashlib,json,psutil,sys\nfrom pathlib import Path\nfrom eval import preflight as pf\nm=Path(sys.argv[1]).resolve(); r=Path(sys.argv[2]).resolve(); p=psutil.Process(int(sys.argv[3])); x=pf.verify(m); receipt=json.loads(r.read_text(encoding='utf-8-sig')); c=p.cmdline(); assert receipt['manifest_sha256']==hashlib.sha256(m.read_bytes()).hexdigest() and receipt['policy']=='frozen' and x['policy']=='frozen'; assert 'eval.implementation_server' in c and str(m).lower() in [i.lower() for i in c] and str(r).lower() in [i.lower() for i in c]; assert any(i.status==psutil.CONN_LISTEN and i.laddr.ip=='127.0.0.1' and i.laddr.port==8877 for i in p.net_connections(kind='tcp')); print(json.dumps({'receipt':receipt,'command':c}))`
const verified = spawnSync('M:/Coding_Projects/quantify/.venv/Scripts/python.exe', ['-B','-c',verifier,manifestPath,receiptPath,String(plan.api_pid)], { cwd: root, encoding: 'utf8' })
if (verified.status !== 0) throw Error(`identity check failed: ${verified.stderr}`)
const report = { scope: 'headless real UI and local API; natural agreement runtime only, semantics unknown', plan_sha256:sha(readFileSync(path.join(out,'plan.json'))), helper_sha256:helper, identity:JSON.parse(verified.stdout), journeys:[] }
const browser = await chromium.launch({ headless: true })
try {
  for (const viewport of [{ name:'desktop',width:1440,height:1000 },{ name:'mobile',width:375,height:812 }]) {
    const context = await browser.newContext({ viewport: { width:viewport.width,height:viewport.height } })
    const page = await context.newPage()
    page.setDefaultTimeout(180000)
    for (const scenario of ['check','heading','dense','natural']) {
      const row = { viewport, scenario, responses:[], console:[], page_errors:[], request_failures:[], assertions:[] }
      report.journeys.push(row)
      const pending = []
      const onConsole = m => row.console.push({type:m.type(),text:m.text()})
      const onPageError = e => row.page_errors.push(String(e))
      const onRequestFailed = r => row.request_failures.push({url:r.url(),failure:r.failure()?.errorText??null})
      page.on('console',onConsole); page.on('pageerror',onPageError); page.on('requestfailed',onRequestFailed)
      const listener = response => {
        const u = new URL(response.url())
        if (u.origin !== 'http://127.0.0.1:8877' || !['/score','/analyze'].includes(u.pathname)) return
        pending.push((async () => {
          const posted = response.request().postDataJSON()
          let body
          try { body = await response.json() } catch { body = null }
          row.responses.push({ path:u.pathname, status:response.status(), request:{ part:posted.part??null,parts:posted.parts??null,contract_id:posted.contract_id??null,text_sha256:sha(posted.text) },body })
        })())
      }
      page.on('response',listener)
      try {
        await page.goto('http://127.0.0.1:5176', {waitUntil:'domcontentloaded'})
        await page.getByRole('heading',{name:'Draft Analyzer'}).waitFor()
        const contract = scenario === 'dense' || scenario === 'natural'
        await page.getByRole('button',{name:contract?'Full contract draft':'Single clause',exact:true}).click()
        await page.locator('#clause').fill(scenario==='check'?input:scenario==='heading'?'1.':scenario==='dense'?dense:source.toString('utf8'))
        const button = page.getByRole('button',{name:contract?'Analyze full contract':'Check',exact:true})
        const wait = page.waitForResponse(r => new URL(r.url()).origin==='http://127.0.0.1:8877' && new URL(r.url()).pathname===(contract?'/analyze':'/score'),{timeout:180000})
        const start=performance.now()
        await button.click(); await wait
        await page.locator('[role="status"][aria-busy="false"]').waitFor({timeout:180000})
        await button.waitFor({state:'visible',timeout:180000})
        await Promise.all(pending)
        row.wall_ms=Math.round(performance.now()-start)
        for (const summary of await page.locator('details.layer-detail > summary, .precedents-block details > summary').all()) {
          if (!await summary.evaluate(e=>e.parentElement.open)) await summary.click()
        }
        row.text=await page.locator('body').innerText()
        row.reference_text=await page.locator('.precedents-block').allInnerTexts()
        row.source_links=await page.locator('.precedents-block a[href^="http"]').evaluateAll(xs=>xs.map(x=>({href:x.href,text:x.innerText})))
        row.alerts=await page.locator('[role="alert"]').allInnerTexts()
        row.fits=await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)
        row.screenshot=`${viewport.name}-${scenario}.png`
        await page.screenshot({path:path.join(out,row.screenshot),fullPage:true})
        if (scenario==='check' && row.source_links.length) {
          const link=page.locator('.precedents-block a[href^="http"]').first()
          const navigations=[]
          const onResponse=r=>{if(r.request().isNavigationRequest()) navigations.push(r)}
          context.on('response',onResponse)
          try {
            const pop=page.waitForEvent('popup',{timeout:15000}); await link.click(); const popup=await pop
            await popup.waitForLoadState('domcontentloaded',{timeout:20000}).catch(()=>{})
            row.source_navigation={ requested:row.source_links[0].href, final_url:popup.url(), title:await popup.title().catch(()=>''), status:null }
            row.source_navigation.status=navigations.filter(r=>r.frame().page()===popup).at(-1)?.status()??null
            await popup.close()
          } catch(e) {row.source_navigation={requested:row.source_links[0].href,error:String(e)}}
          finally {context.off('response',onResponse)}
        }
      } catch(e) {row.error=String(e); await page.screenshot({path:path.join(out,`${viewport.name}-${scenario}-failure.png`),fullPage:true}).catch(()=>{})}
      finally {page.off('response',listener); page.off('console',onConsole); page.off('pageerror',onPageError); page.off('requestfailed',onRequestFailed)}
    }
    await context.close()
  }
} finally {
  await browser.close()
  writeFileSync(path.join(out,'browser.json'),JSON.stringify(report,null,2)+'\n',{flag:'wx'})
}
