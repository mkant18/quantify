import { chromium } from '../../../../../web/node_modules/@playwright/test/index.mjs'
import { readFileSync, writeFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { spawnSync } from 'node:child_process'
import path from 'node:path'
const root=process.cwd(), out=path.resolve(process.argv[2]), phase=process.argv[3], apiPid=Number(process.argv[4])
if (!Number.isInteger(apiPid) || apiPid < 1 || !['wording','multicase'].includes(phase)) throw Error('invalid phase')
const sha=x=>createHash('sha256').update(x).digest('hex')
const plan=JSON.parse(readFileSync(path.join(out,'plan.json'),'utf8')), spec=plan.phases[phase]
if (sha(readFileSync(new URL(import.meta.url)))!==plan.helper_sha256) throw Error('helper identity mismatch')
const manifestPath=path.resolve(spec.manifest), receiptPath=path.resolve(spec.receipt)
if (sha(readFileSync(manifestPath))!==spec.manifest_sha256) throw Error('manifest identity mismatch')
for(const [p,h] of Object.entries(plan.sources)) if(sha(readFileSync(p))!==h) throw Error(`source identity mismatch: ${p}`)
const verifier=`import hashlib,json,psutil,sys\nfrom pathlib import Path\nfrom eval import preflight as pf\nm=Path(sys.argv[1]).resolve(); r=Path(sys.argv[2]).resolve(); p=psutil.Process(int(sys.argv[3])); x=pf.verify(m); z=json.loads(r.read_text(encoding='utf-8-sig')); c=p.cmdline(); assert z['manifest_sha256']==hashlib.sha256(m.read_bytes()).hexdigest() and z['policy']=='span_relation' and x['policy']=='span_relation'; assert 'eval.implementation_server' in c and str(m).lower() in [i.lower() for i in c] and str(r).lower() in [i.lower() for i in c]; assert any(i.status==psutil.CONN_LISTEN and i.laddr.ip=='127.0.0.1' and i.laddr.port==8877 for i in p.net_connections(kind='tcp')); print(json.dumps({'receipt':z,'command':c}))`
const verified=spawnSync('M:/Coding_Projects/quantify/.venv/Scripts/python.exe',['-B','-c',verifier,manifestPath,receiptPath,String(apiPid)],{cwd:root,encoding:'utf8'})
if(verified.status!==0) throw Error(`identity check failed: ${verified.stderr}`)
const wording=JSON.parse(readFileSync('eval/wording_dev.json')).queries
const examples=JSON.parse(readFileSync('eval/manifest.json')).examples
const scenarios=phase==='wording'?['wd_001','wd_002']:['ex_113']
const report={phase,plan_sha256:sha(readFileSync(path.join(out,'plan.json'))),identity:JSON.parse(verified.stdout),journeys:[],viewport_note:'One real request per scenario; same response rendered at desktop and mobile widths.'}
const browser=await chromium.launch({headless:true})
try {
 for(const id of scenarios){
  const row={id,responses:[],console:[],page_errors:[],request_failures:[],captures:[]};report.journeys.push(row)
  const context=await browser.newContext({viewport:{width:1440,height:1000}}),page=await context.newPage();page.setDefaultTimeout(180000)
  page.on('console',m=>row.console.push({type:m.type(),text:m.text()}));page.on('pageerror',e=>row.page_errors.push(String(e)));page.on('requestfailed',r=>row.request_failures.push({url:r.url(),failure:r.failure()?.errorText??null}))
  const pending=[];page.on('response',r=>{const u=new URL(r.url());if(u.origin!=='http://127.0.0.1:8877'||!['/score','/analyze'].includes(u.pathname))return;pending.push((async()=>{const posted=r.request().postDataJSON();let body;try{body=await r.json()}catch{body=null}row.responses.push({path:u.pathname,status:r.status(),request:{part:posted.part??null,parts:posted.parts??null,contract_id:posted.contract_id??null,text_sha256:sha(posted.text)},body})})())})
  try{
   const input=id==='ex_113'?examples.find(x=>x.id===id&&x.split==='dev').input.text:wording.find(x=>x.id===id).text
   if(sha(input)!==spec.input_sha256[id])throw Error('input identity mismatch')
   await page.goto('http://127.0.0.1:5176',{waitUntil:'domcontentloaded'});await page.getByRole('heading',{name:'Draft Analyzer'}).waitFor()
   const contract=id==='ex_113';await page.getByRole('button',{name:contract?'Full contract draft':'Single clause',exact:true}).click();await page.locator('#clause').fill(input)
   const button=page.getByRole('button',{name:contract?'Analyze full contract':'Check',exact:true}), wait=page.waitForResponse(r=>new URL(r.url()).origin==='http://127.0.0.1:8877'&&new URL(r.url()).pathname===(contract?'/analyze':'/score'),{timeout:180000})
   const start=performance.now();await button.click();await wait;await page.locator('[role="status"][aria-busy="false"]').waitFor({timeout:180000});await button.waitFor({state:'visible',timeout:180000});await Promise.all(pending);row.wall_ms=Math.round(performance.now()-start)
   for(const summary of await page.locator('details.layer-detail > summary, .precedents-block details > summary').all())if(!await summary.evaluate(e=>e.parentElement.open))await summary.click()
   row.text=await page.locator('body').innerText();row.reference_text=await page.locator('.precedents-block').allInnerTexts();row.alerts=await page.locator('[role="alert"]').allInnerTexts()
   for(const v of [{name:'desktop',width:1440,height:1000},{name:'mobile',width:375,height:812}]){await page.setViewportSize({width:v.width,height:v.height});const fit=await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1);const screenshot=`${id}-${v.name}.png`;await page.screenshot({path:path.join(out,screenshot),fullPage:true});row.captures.push({viewport:v,fit,screenshot})}
  }catch(e){row.error=String(e);await page.screenshot({path:path.join(out,`${id}-failure.png`),fullPage:true}).catch(()=>{})}finally{await context.close()}
 }
}finally{await browser.close();writeFileSync(path.join(out,`${phase}-browser.json`),JSON.stringify(report,null,2)+'\n',{flag:'wx'})}