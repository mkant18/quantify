import { chromium } from '../../../../web/node_modules/@playwright/test/index.mjs'
import { readFileSync, writeFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { spawnSync } from 'node:child_process'
import path from 'node:path'
const out=path.resolve(process.argv[2]); const plan=JSON.parse(readFileSync(path.join(out,'plan.json'),'utf8'))
const sha=b=>createHash('sha256').update(b).digest('hex')
const helper=sha(readFileSync(new URL(import.meta.url)))
const manifest=path.resolve(plan.manifest_path), receipt=path.resolve(plan.receipt_path)
const input=JSON.parse(readFileSync('eval/manifest.json')).examples.find(x=>x.id==='ex_101'&&x.split==='dev').input.text
if(helper!==plan.helper_sha256 || sha(readFileSync(manifest))!==plan.manifest_sha256 || sha(input)!==plan.input_sha256 || sha(readFileSync(plan.fault_helper_path))!==plan.fault_helper_sha256) throw Error('plan mismatch')
const verifier=`import json,psutil,sys,hashlib\nfrom pathlib import Path\nfrom eval import preflight as pf\nm=Path(sys.argv[1]).resolve(); r=Path(sys.argv[2]).resolve(); p=psutil.Process(int(sys.argv[3])); v=psutil.Process(int(sys.argv[4])); x=pf.verify(m); z=json.loads(r.read_text(encoding='utf-8-sig')); c=p.cmdline(); vc=v.cmdline(); assert z['fault']=='missing_index' and z['manifest_sha256']==hashlib.sha256(m.read_bytes()).hexdigest() and x['policy']=='qwen_joint'; assert any(y.endswith('fault_server.py') for y in c) and str(m).lower() in [i.lower() for i in c] and str(r).lower() in [i.lower() for i in c]; assert any(i.status==psutil.CONN_LISTEN and i.laddr.port==8878 and i.laddr.ip=='127.0.0.1' for i in p.net_connections(kind='tcp')); assert any(y.endswith('vite.js') for y in vc) and any(i.status==psutil.CONN_LISTEN and i.laddr.port==5177 and i.laddr.ip=='127.0.0.1' for i in v.net_connections(kind='tcp')); print(json.dumps({'api':c,'vite':vc,'receipt':z}))`
const v=spawnSync('M:/Coding_Projects/quantify/.venv/Scripts/python.exe',['-B','-c',verifier,manifest,receipt,String(plan.api_pid),String(plan.vite_pid)],{encoding:'utf8'})
if(v.status!==0) throw Error(`identity failed ${v.stderr}`)
const report={scope:'test-only qwen opt-in with intentional missing index; no production policy enablement',plan_sha256:sha(readFileSync(path.join(out,'plan.json'))),helper_sha256:helper,identity:JSON.parse(v.stdout),journeys:[]}
const browser=await chromium.launch({headless:true})
try {
 for(const viewport of [{name:'desktop',width:1440,height:1000},{name:'mobile',width:375,height:812}]) {
  const context=await browser.newContext({viewport:{width:viewport.width,height:viewport.height}}); const page=await context.newPage(); page.setDefaultTimeout(180000)
  const row={viewport,console:[],page_errors:[],request_failures:[]}; report.journeys.push(row)
  page.on('console',m=>row.console.push({type:m.type(),text:m.text()})); page.on('pageerror',e=>row.page_errors.push(String(e))); page.on('requestfailed',r=>row.request_failures.push({url:r.url(),failure:r.failure()?.errorText??null}))
  try {
   await page.goto('http://127.0.0.1:5177',{waitUntil:'domcontentloaded'}); await page.getByRole('heading',{name:'Draft Analyzer'}).waitFor(); await page.locator('#clause').fill(input)
   const wait=page.waitForResponse(r=>r.url()==='http://127.0.0.1:8878/score',{timeout:180000}); const start=performance.now(); await page.getByRole('button',{name:'Check',exact:true}).click(); const response=await wait
   row.status=response.status(); row.body=await response.json(); await page.locator('[role="status"][aria-busy="false"]').waitFor({timeout:180000}); row.wall_ms=Math.round(performance.now()-start)
   for(const s of await page.locator('details.layer-detail > summary, .precedents-block details > summary').all()) if(!await s.evaluate(e=>e.parentElement.open)) await s.click()
   row.text=await page.locator('body').innerText(); row.fits=await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1); row.screenshot=`${viewport.name}-partial.png`; await page.screenshot({path:path.join(out,row.screenshot),fullPage:true})
  } catch(e) {row.error=String(e)} finally {await context.close()}
 }
} finally {await browser.close(); writeFileSync(path.join(out,'browser.json'),JSON.stringify(report,null,2)+'\n',{flag:'wx'})}
