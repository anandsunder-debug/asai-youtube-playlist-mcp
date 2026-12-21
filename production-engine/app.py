import os, json, sqlite3, uuid, subprocess, shutil
from pathlib import Path
from datetime import datetime, timezone
from fastapi import FastAPI, UploadFile, File, Form, Header, HTTPException
from fastapi.responses import HTMLResponse, FileResponse
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
import control_loop as irissa
import evolution_engine as evolution

ROOT=Path(os.getenv("DATA_DIR","./data")).resolve(); ROOT.mkdir(parents=True,exist_ok=True)
DB=ROOT/"engine.sqlite3"; MEDIA=ROOT/"media"; MEDIA.mkdir(exist_ok=True)
app=FastAPI(title="ASAI–IRISSA Production Engine",version="0.1.0")
def db():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row
 c.execute("""CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, title TEXT, description TEXT, status TEXT, created_at TEXT, approved_at TEXT, youtube_id TEXT)""")
 c.execute("""CREATE TABLE IF NOT EXISTS clips(id INTEGER PRIMARY KEY AUTOINCREMENT, job_id TEXT, scene INTEGER, filename TEXT, path TEXT, UNIQUE(job_id,scene))""")
 c.commit(); return c
def auth(value):
 token=os.getenv("ENGINE_ADMIN_TOKEN","")
 if not token or not value or not value.startswith("Bearer ") or value[7:]!=token: raise HTTPException(401,"Unauthorized")

from gemini_script_video import router_factory as gemini_router_factory
app.include_router(gemini_router_factory(auth, DB, MEDIA))
from free_worker import router_factory as free_worker_router_factory
app.include_router(free_worker_router_factory(auth, DB, MEDIA))
from automated_pipeline import router_factory as automated_pipeline_router_factory
app.include_router(automated_pipeline_router_factory(auth, DB, MEDIA))
from irissa_script import router_factory as irissa_script_router_factory
app.include_router(irissa_script_router_factory(auth, DB))
def job_or_404(c,jid):
 r=c.execute("SELECT * FROM jobs WHERE id=?",(jid,)).fetchone()
 if not r: raise HTTPException(404,"Job not found")
 return r
@app.get("/manual-gemini",response_class=HTMLResponse)
def manual_gemini_page():
 return """<!doctype html><meta name=viewport content='width=device-width,initial-scale=1'><title>ASAI Free Gemini Studio</title>
<style>body{font:16px system-ui;max-width:760px;margin:20px auto;padding:0 14px;background:#fafafa;color:#171717}section{background:white;border:1px solid #ddd;border-radius:12px;padding:14px;margin:12px 0}input,textarea,button{box-sizing:border-box;width:100%;font:inherit;padding:11px;margin:5px 0}textarea{min-height:130px}button{background:#161616;color:white;border:0;border-radius:8px}pre{white-space:pre-wrap;overflow-wrap:anywhere}.hint{color:#555;font-size:14px}</style>
<h1>ASAI · Free Gemini Studio</h1><p>Manual Gemini generation. No paid API calls. Upload clips here for automated assembly and QA.</p>
<section><h3>1 · Access</h3><input id=token type=password placeholder='ENGINE_ADMIN_TOKEN'></section>
<section><h3>2 · Create script job</h3><input id=title placeholder='Video title'><input id=lang value='Telugu' placeholder='Language'><input id=duration type=number value=30 min=6 max=180 placeholder='Target seconds'><textarea id=character placeholder='Character continuity bible (Mallanna appearance, wardrobe, location)'></textarea><textarea id=script placeholder='Write one scene/dialogue per line. Keep each scene 3–15 seconds.'></textarea><button onclick=createJob()>Create scene prompts</button><pre id=jobout></pre></section>
<section><h3>3 · Generate manually in Gemini</h3><p class=hint>Copy each scene prompt below into Gemini. Use only an actually available free generation option. If Gemini requests payment/credits or offers no video generation on your account, stop—do not purchase.</p><button onclick=loadPrompts()>Load/copy scene prompts</button><pre id=prompts></pre></section>
<section><h3>4 · Upload generated clips</h3><input id=scene type=number min=1 max=12 value=1><input id=file type=file accept='video/mp4'><button onclick=uploadClip()>Upload selected scene MP4</button><button onclick=status()>Check scene completion</button><pre id=uploadout></pre></section>
<section><h3>5 · Assemble, QA and approve</h3><button onclick=assemble()>Assemble clips and run QA</button><button onclick=preview()>Open final preview</button><button onclick=approve()>Approve final video</button><pre id=qa></pre></section>
<script>
let jobId=null;const H=()=>({'Authorization':'Bearer '+document.querySelector('#token').value});
async function call(url,opts={}){let r=await fetch(url,{...opts,headers:{...H(),...(opts.headers||{})}});let x=await r.json();if(!r.ok)throw Error(x.detail||JSON.stringify(x));return x}
function show(id,x){document.querySelector('#'+id).textContent=JSON.stringify(x,null,2)}
async function createJob(){try{let x=await call('/api/gemini/jobs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:title.value,language:lang.value,target_seconds:Number(duration.value),character_bible:character.value,script:script.value})});jobId=x.id;show('jobout',x);document.querySelector('#prompts').textContent='Job ID: '+jobId+'\nUse Load/copy scene prompts.'}catch(e){jobout.textContent=e.message}}
async function loadPrompts(){try{if(!jobId)throw Error('Create a job first');let x=await call('/api/gemini/jobs/'+jobId+'/prompt-pack');let s=x.scenes.map(a=>'SCENE '+a.scene+' ('+a.duration_seconds+'s)\nDIALOGUE: '+a.dialogue+'\nPROMPT:\n'+a.prompt).join('\n\n---\n\n');prompts.textContent=s;if(navigator.clipboard)await navigator.clipboard.writeText(s)}catch(e){prompts.textContent=e.message}}
async function uploadClip(){try{if(!jobId)throw Error('Create a job first');let d=new FormData();d.append('scene',scene.value);d.append('file',file.files[0]);let x=await call('/api/gemini/jobs/'+jobId+'/manual-upload',{method:'POST',body:d});show('uploadout',x)}catch(e){uploadout.textContent=e.message}}
async function status(){try{show('uploadout',await call('/api/gemini/jobs/'+jobId))}catch(e){uploadout.textContent=e.message}}
async function assemble(){try{show('qa',await call('/api/gemini/jobs/'+jobId+'/assemble',{method:'POST'}))}catch(e){qa.textContent=e.message}}
function preview(){if(!jobId)return;window.open('/api/gemini/jobs/'+jobId+'/preview','_blank')}
async function approve(){try{show('qa',await call('/api/gemini/jobs/'+jobId+'/approve',{method:'POST'}))}catch(e){qa.textContent=e.message}}
</script>"""

def control_db():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row
 c.execute("CREATE TABLE IF NOT EXISTS analytics_snapshots(id INTEGER PRIMARY KEY,source TEXT,period_start TEXT,period_end TEXT,payload TEXT,captured_at TEXT)")
 c.execute("CREATE TABLE IF NOT EXISTS analytics_sync_audit(id INTEGER PRIMARY KEY,source TEXT,channel_id TEXT,period_start TEXT,period_end TEXT,status TEXT,details TEXT,captured_at TEXT)")
 c.commit(); return c

@app.post("/api/control-room/analytics")
def save_analytics_snapshot(payload:dict,authorization:str|None=Header(default=None)):
 auth(authorization)
 if payload.get("channel_id")!="UCcVTqiJwpRyEkHDGUTv0hhg": raise HTTPException(400,"Snapshot must belong to the ASAI channel")
 source=payload.get("source","Metricool MCP")
 if source not in ("Metricool MCP","Metricool"): raise HTTPException(400,"Source must be Metricool MCP")
 period_start=payload.get("period_start"); period_end=payload.get("period_end")
 if not isinstance(period_start,str) or not isinstance(period_end,str) or not period_start or not period_end: raise HTTPException(400,"period_start and period_end are required")
 metrics=payload.get("metrics")
 if not isinstance(metrics,dict) or not metrics: raise HTTPException(400,"metrics object required")
 for k,v in metrics.items():
  if not isinstance(k,str) or not isinstance(v,(int,float,str,list,dict,type(None))): raise HTTPException(400,"Unsupported metric value")
 captured_at=datetime.now(timezone.utc).isoformat()
 c=control_db()
 c.execute("INSERT INTO analytics_snapshots(source,period_start,period_end,payload,captured_at) VALUES(?,?,?,?,?)",(source,period_start,period_end,json.dumps(metrics),captured_at))
 c.execute("INSERT INTO analytics_sync_audit(source,channel_id,period_start,period_end,status,details,captured_at) VALUES(?,?,?,?,?,?,?)",(source,payload["channel_id"],period_start,period_end,"stored",json.dumps({"metric_keys":list(metrics.keys()),"quality":payload.get("quality","unassessed")}),captured_at))
 c.commit(); c.close()
 return {"status":"stored","source":source,"channel_id":payload["channel_id"],"period":{"from":period_start,"to":period_end},"metric_count":len(metrics),"captured_at":captured_at,"quality":payload.get("quality","unassessed")}

@app.get("/api/control-room/summary")
def control_room_summary(authorization:str|None=Header(default=None)):
 auth(authorization); c=control_db()
 latest=c.execute("SELECT * FROM analytics_snapshots ORDER BY id DESC LIMIT 1").fetchone()
 try:
  jobs=[dict(x) for x in c.execute("SELECT id,title,status,created_at,youtube_id FROM jobs ORDER BY created_at DESC LIMIT 30").fetchall()]
 except sqlite3.OperationalError: jobs=[]
 try:
  gemini=[dict(x) for x in c.execute("SELECT id,title,status,created_at FROM gemini_jobs ORDER BY created_at DESC LIMIT 30").fetchall()]
 except sqlite3.OperationalError: gemini=[]
 try: events=[dict(x) for x in c.execute("SELECT event,details,at FROM gemini_audit ORDER BY id DESC LIMIT 15").fetchall()]
 except sqlite3.OperationalError: events=[]
 try: irissa_events=irissa.list_events(limit=15)
 except Exception: irissa_events=[]
 c.close()
 return {"channel":{"name":"ASAI Infotainment","id":"UCcVTqiJwpRyEkHDGUTv0hhg"},"analytics":{"connected_in_chat_workspace":True,"runtime_sync":"chatgpt_mcp_handoff","last_snapshot":json.loads(latest["payload"]) if latest else None,"captured_at":latest["captured_at"] if latest else None,"period":{"from":latest["period_start"],"to":latest["period_end"]} if latest else None},"pipeline":{"production_jobs":jobs,"gemini_jobs":gemini,"recent_audit":events,"irissa_events":irissa_events},"policy":{"video_generation":"manual_free_only","paid_api_calls":False,"public_publish_requires_per_video_approval":True}}

@app.get("/control-room",response_class=HTMLResponse)
def unified_control_room():
 return """<!doctype html><meta name=viewport content='width=device-width,initial-scale=1'><title>ASAI IRISSA Control Room</title>
<style>body{font:15px system-ui;max-width:900px;margin:20px auto;padding:0 14px;background:#f7f7f8;color:#171717}h1{font-size:25px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px}.card{background:white;border:1px solid #ddd;border-radius:12px;padding:14px;margin:10px 0}input,button{font:inherit;padding:11px;width:100%;box-sizing:border-box;margin:5px 0}button{background:#171717;color:white;border:0;border-radius:8px}.muted{color:#666;font-size:13px}pre{white-space:pre-wrap;overflow-wrap:anywhere}.stage{border-left:4px solid #777;padding:8px 12px;margin:7px 0;background:white;border-radius:5px}</style>
<h1>ASAI · IRISSA Control Room</h1><p class=muted>Analytics → intelligence → editorial → production → QA → approval → publishing → learning</p>
<div class=card><b>Secure access</b><input id=token type=password placeholder='ENGINE_ADMIN_TOKEN'><button onclick=refresh()>Refresh pipeline</button><pre id=state>Enter the engine token and refresh.</pre></div>
<div class=grid><div class=card><b>1 · Analytics</b><p id=analytics>Waiting for analytics snapshot</p><a href='https://app.metricool.com/' target=_blank>Open Metricool</a></div><div class=card><b>2 · Intelligence</b><p>IRISSA event stream and content signals</p><a href='/evolution'>Open evolution map</a></div><div class=card><b>3 · Editorial</b><p>Prepare scripts and scene plans.</p><a href='/manual-gemini'>Open free Gemini Studio</a></div><div class=card><b>4 · Production</b><p>Manual free Gemini clips, uploads and assembly.</p><a href='/manual-gemini'>Open production studio</a></div><div class=card><b>5 · QA & approval</b><p>Inspect assembled output and approve each video.</p></div><div class=card><b>6 · Publishing</b><p>Approved videos upload privately through the existing YouTube route.</p><a href='https://studio.youtube.com/' target=_blank>Open YouTube Studio</a></div></div>
<div class=card><b>Pipeline queue</b><pre id=queue>No jobs loaded.</pre></div>
<div class=card><b>Analytics sync · Metricool MCP</b><p class=muted>Run Metricool analytics in ChatGPT, then paste the verified ASAI snapshot JSON below. This ChatGPT-mediated handoff stores the snapshot in IRISSA; it is not an unattended Render-to-Metricool connection.</p><textarea id=syncpayload placeholder='Paste snapshot JSON: channel_id, source, period_start, period_end, metrics'></textarea><button onclick=syncAnalytics()>Sync verified snapshot to IRISSA</button><pre id=syncresult></pre></div>
<script>
const H=()=>({'Authorization':'Bearer '+token.value});
async function syncAnalytics(){try{let p=JSON.parse(document.getElementById('syncpayload').value);if(p.channel_id!=='UCcVTqiJwpRyEkHDGUTv0hhg'||!p.metrics)throw Error('Snapshot must include the ASAI channel_id and metrics.');p.source='Metricool MCP';let r=await fetch('/api/control-room/analytics',{method:'POST',headers:{...H(),'Content-Type':'application/json'},body:JSON.stringify(p)}),j=await r.json();if(!r.ok)throw Error(j.detail||'Sync failed');document.getElementById('syncresult').textContent=JSON.stringify(j,null,2);await refresh()}catch(e){document.getElementById('syncresult').textContent=e.message}}\nasync function refresh(){try{let r=await fetch('/api/control-room/summary',{headers:H()}),j=await r.json();if(!r.ok)throw Error(j.detail||'Request failed');analytics.textContent=j.analytics.last_snapshot?('Snapshot captured '+j.analytics.captured_at+' · Period '+JSON.stringify(j.analytics.period)+' · '+JSON.stringify(j.analytics.last_snapshot)): 'No imported snapshot yet. Run Metricool MCP in ChatGPT and paste the verified snapshot below.';queue.textContent=JSON.stringify({policy:j.policy,production_jobs:j.pipeline.production_jobs,gemini_jobs:j.pipeline.gemini_jobs,recent_audit:j.pipeline.recent_audit,irissa_events:j.pipeline.irissa_events},null,2);state.textContent='Control room connected · Analytics sync: '+j.analytics.runtime_sync}catch(e){state.textContent=e.message}}
</script>"""
@app.get("/control-room",response_class=HTMLResponse)
def control_room():
 return """<!doctype html><meta name=viewport content='width=device-width,initial-scale=1'><title>ASAI IRISSA Control Room</title>
<style>
:root{color-scheme:light}body{font:15px system-ui;max-width:900px;margin:18px auto;padding:0 14px;background:#f5f6f8;color:#161616}
header,.panel{background:white;border:1px solid #ddd;border-radius:14px;padding:16px;margin:12px 0}
h1{margin:0 0 4px}.muted{color:#666;font-size:13px}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:9px}
.kpi{background:#f4f6fa;border-radius:10px;padding:12px}.kpi b{font-size:23px;display:block}
input,textarea,button,select{box-sizing:border-box;width:100%;font:inherit;padding:11px;margin:5px 0;border:1px solid #ccc;border-radius:8px}
button{background:#171717;color:white;border:0;font-weight:600}.secondary{background:#e9edf3;color:#171717}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f5f6f8;padding:10px;border-radius:8px;max-height:280px;overflow:auto}
.stage{display:flex;flex-wrap:wrap;gap:6px}.pill{padding:6px 9px;border-radius:20px;background:#edf0f4;font-size:12px}
@media(min-width:650px){.grid{grid-template-columns:repeat(4,minmax(0,1fr))}}
</style>
<header><h1>ASAI · IRISSA Control Room</h1><div class=muted>Analytics → editorial → production → QA → approval → YouTube</div><p class=stage><span class=pill>Free Gemini mode</span><span class=pill>Human release approval</span><span class=pill>Asia/Kolkata</span></p></header>
<section class=panel><h3>Secure access</h3><input id=token type=password autocomplete=off placeholder='ENGINE_ADMIN_TOKEN'><p class=muted>Token is held in this page session only. Do not share it.</p></section>
<section class=panel><h3>1 · Channel analytics</h3><div class=grid><div class=kpi>Views (period)<b id=views>—</b></div><div class=kpi>Subscribers<b id=subs>—</b></div><div class=kpi>Published videos<b id=videos>—</b></div><div class=kpi>Net subscribers<b id=net>—</b></div></div><p class=muted id=analytics-note>Analytics connector is external; enter a verified Metricool snapshot to attach it to this editorial cycle.</p><textarea id=metrics placeholder='Paste full Metricool MCP snapshot JSON: channel_id, source, period_start, period_end, metrics'></textarea><button onclick=applyMetrics()>Apply verified analytics snapshot</button><pre id=metricout></pre></section>
<section class=panel><h3>2 · Editorial workbench</h3><input id=title placeholder='Video title'><input id=language value='Telugu' placeholder='Language'><input id=duration type=number value=30 min=6 max=180><textarea id=character placeholder='Character bible: Mallanna appearance, wardrobe, voice, setting'></textarea><textarea id=script placeholder='One scene/dialogue per line. Build the next script from the analytics insights.'></textarea><button onclick=createGemini()>Create production job and scene prompts</button><pre id=jobout></pre><button class=secondary onclick=loadPrompts()>Load/copy Gemini scene prompts</button><pre id=prompts></pre></section>
<section class=panel><h3>3 · Production and QA</h3><p class=muted>Generate manually in Gemini only if free video generation is available. Never buy credits from this workflow.</p><input id=scene type=number min=1 max=12 value=1><input id=file type=file accept=video/mp4><button onclick=uploadClip()>Upload MP4 scene</button><button class=secondary onclick=checkJob()>Check production status</button><button onclick=assemble()>Assemble and run technical QA</button><button class=secondary onclick=preview()>Open final preview</button><pre id=qa></pre></section>
<section class=panel><h3>4 · Release approval and YouTube</h3><p class=muted>Approve only after watching the preview. Existing engine uploads privately first; public release is a separate YouTube Studio step.</p><button onclick=approve()>Approve final video</button><button onclick=publish()>Upload approved video to YouTube (private)</button><pre id=release></pre></section>
<section class=panel><h3>5 · Feedback loop</h3><button class=secondary onclick=events()>Refresh IRISSA events</button><pre id=eventout></pre><p class=muted>After publication, refresh analytics and compare the new video against the channel baseline. The current Metricool connector is not callable directly from this Render page; no fabricated live sync is shown.</p></section>
<script>
let jobId=null;const el=id=>document.getElementById(id);const H=()=>({'Authorization':'Bearer '+el('token').value});
async function api(url,opt={}){let r=await fetch(url,{...opt,headers:{...H(),...(opt.headers||{})}});let j=await r.json();if(!r.ok)throw Error(j.detail||JSON.stringify(j));return j}
function show(id,x){el(id).textContent=JSON.stringify(x,null,2)}
function err(id,e){el(id).textContent=e.message||String(e)}
async function applyMetrics(){try{let p=JSON.parse(el('metrics').value);if(p.channel_id!=='UCcVTqiJwpRyEkHDGUTv0hhg'||!p.metrics)throw Error('Paste a complete ASAI Metricool MCP snapshot (channel_id, source, period_start, period_end, metrics).');let x=await api('/api/control-room/analytics',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(p)});let m=p.metrics;el('views').textContent=m.views??'—';el('subs').textContent=m.subscribers??'—';el('videos').textContent=m.videos??'—';el('net').textContent=m.gained==null||m.lost==null?'—':m.gained-m.lost;show('metricout',{status:'snapshot stored in IRISSA',result:x,period:{from:p.period_start,to:p.period_end},metrics:m})}catch(e){err('metricout',e)}}
async function createGemini(){try{let x=await api('/api/gemini/jobs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:el('title').value,language:el('language').value,target_seconds:Number(el('duration').value),character_bible:el('character').value,script:el('script').value})});jobId=x.id;show('jobout',x)}catch(e){err('jobout',e)}}
async function loadPrompts(){try{if(!jobId)throw Error('Create a job first');let x=await api('/api/gemini/jobs/'+jobId+'/prompt-pack');let t=x.scenes.map(s=>'SCENE '+s.scene+' ('+s.duration_seconds+' sec)\n'+s.prompt+'\nDIALOGUE: '+s.dialogue).join('\n\n---\n\n');el('prompts').textContent=t;if(navigator.clipboard)await navigator.clipboard.writeText(t)}catch(e){err('prompts',e)}}
async function uploadClip(){try{if(!jobId)throw Error('Create a job first');let d=new FormData();d.append('scene',el('scene').value);d.append('file',el('file').files[0]);show('qa',await api('/api/gemini/jobs/'+jobId+'/manual-upload',{method:'POST',body:d}))}catch(e){err('qa',e)}}
async function checkJob(){try{show('qa',await api('/api/gemini/jobs/'+jobId))}catch(e){err('qa',e)}}
async function assemble(){try{show('qa',await api('/api/gemini/jobs/'+jobId+'/assemble',{method:'POST'}))}catch(e){err('qa',e)}}
function preview(){if(jobId)window.open('/api/gemini/jobs/'+jobId+'/preview','_blank')}
async function approve(){try{show('release',await api('/api/gemini/jobs/'+jobId+'/approve',{method:'POST'}))}catch(e){err('release',e)}}
async function publish(){if(!confirm('Upload the individually approved video to ASAI as PRIVATE?'))return;try{show('release',await api('/api/gemini/jobs/'+jobId+'/publish',{method:'POST'}))}catch(e){err('release',e)}}
async function events(){try{show('eventout',await api('/api/irissa/events'))}catch(e){err('eventout',e)}}
</script>"""

@app.get("/health")
def health(): return {"status":"ok","engine":"ASAI-IRISSA Production Engine","version":"0.1.0"}
@app.get("/",response_class=HTMLResponse)
def home():
 return """<!doctype html><meta name=viewport content='width=device-width,initial-scale=1'><title>ASAI IRISSA Engine</title>
<style>body{font:16px system-ui;max-width:780px;margin:25px auto;padding:0 14px}input,textarea,button{font:inherit;padding:10px;margin:5px 0;width:100%;box-sizing:border-box}button{background:#171717;color:white;border:0;border-radius:8px}.card{border:1px solid #ddd;padding:14px;border-radius:12px;margin:12px 0}small{color:#555}</style>
<h1>ASAI–IRISSA Control Room</h1><p>One concept decision. Automated execution. One final release decision.</p><div class=card><h3>IRISSA signals</h3><button onclick=loadEvents()>Refresh signals</button><pre id=events>Load signal history</pre></div><div class=card><h3>Authorized telemetry</h3><small>Trusted adapter only; missing metrics are never invented.</small><pre>POST /api/irissa/telemetry</pre></div>
<div class=card><label>Admin token</label><input id=t type=password placeholder='ENGINE_ADMIN_TOKEN'></div>
<div class=card><h3>Create production job</h3><input id=title placeholder='Video title'><textarea id=desc placeholder='Description and hashtags'></textarea><button onclick=createJob()>Create job</button></div>
<div class=card><h3>Upload scene clips</h3><input id=jid placeholder='Job ID'><input id=scene type=number min=1 max=12 value=1><input id=file type=file accept=video/mp4,video/quicktime><button onclick=upload()>Upload clip</button><button onclick=assemble()>Assemble scenes in order</button></div>
<div class=card><h3>Review and approval</h3><button onclick=inspect()>Refresh job status</button><pre id=out></pre><button onclick=approve()>Approve this video for upload</button><button onclick=publish()>Upload approved video to YouTube</button></div>
<script>
const headers=()=>({'Authorization':'Bearer '+document.querySelector('#t').value});
async function req(path,opts={}){let r=await fetch(path,{...opts,headers:{...headers(),...(opts.headers||{})}});let j=await r.json();if(!r.ok)throw Error(j.detail||'Request failed');return j}
async function loadEvents(){try{let j=await req('/api/irissa/events');events.textContent=JSON.stringify(j,null,2)}catch(e){events.textContent=e.message}}
async function createJob(){try{let j=await req('/api/jobs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:title.value,description:desc.value})});jid.value=j.id;out.textContent=JSON.stringify(j,null,2)}catch(e){out.textContent=e.message}}
async function upload(){try{let f=file.files[0],d=new FormData();d.append('scene',scene.value);d.append('file',f);let j=await req('/api/jobs/'+jid.value+'/clips',{method:'POST',body:d});out.textContent=JSON.stringify(j,null,2)}catch(e){out.textContent=e.message}}
async function assemble(){try{let j=await req('/api/jobs/'+jid.value+'/assemble',{method:'POST'});out.textContent=JSON.stringify(j,null,2)}catch(e){out.textContent=e.message}}
async function inspect(){try{let j=await req('/api/jobs/'+jid.value);out.textContent=JSON.stringify(j,null,2)}catch(e){out.textContent=e.message}}
async function approve(){try{let j=await req('/api/jobs/'+jid.value+'/approve',{method:'POST'});out.textContent=JSON.stringify(j,null,2)}catch(e){out.textContent=e.message}}
async function publish(){if(!confirm('Upload this individually approved video to the configured YouTube channel?'))return;try{let j=await req('/api/jobs/'+jid.value+'/publish',{method:'POST'});out.textContent=JSON.stringify(j,null,2)}catch(e){out.textContent=e.message}}
</script>"""
@app.post("/api/jobs")
def create_job(payload:dict,authorization:str|None=Header(default=None)):
 auth(authorization)
 title=(payload.get("title") or "").strip()
 if not title: raise HTTPException(400,"Title is required")
 jid=str(uuid.uuid4()); c=db()
 c.execute("INSERT INTO jobs VALUES(?,?,?,?,?,?,?)",(jid,title,payload.get("description",""),"collecting",datetime.now(timezone.utc).isoformat(),None,None)); c.commit(); c.close()
 return {"id":jid,"status":"collecting","approval_required":True}
@app.post("/api/jobs/{jid}/clips")
async def upload_clip(jid:str,scene:int=Form(...),file:UploadFile=File(...),authorization:str|None=Header(default=None)):
 auth(authorization)
 if scene<1 or scene>12: raise HTTPException(400,"Scene must be 1–12")
 if file.content_type not in ("video/mp4","video/quicktime","application/octet-stream"): raise HTTPException(400,"Upload MP4 or MOV")
 c=db(); job_or_404(c,jid); folder=MEDIA/jid; folder.mkdir(exist_ok=True)
 suffix=".mov" if file.filename.lower().endswith(".mov") else ".mp4"; path=folder/f"scene_{scene:02d}{suffix}"
 data=await file.read()
 if len(data)>300*1024*1024: raise HTTPException(413,"Clip exceeds 300 MB")
 path.write_bytes(data)
 c.execute("INSERT INTO clips(job_id,scene,filename,path) VALUES(?,?,?,?) ON CONFLICT(job_id,scene) DO UPDATE SET filename=excluded.filename,path=excluded.path",(jid,scene,file.filename,str(path)))
 c.execute("UPDATE jobs SET status='collecting',approved_at=NULL,youtube_id=NULL WHERE id=?",(jid,)); c.commit(); c.close()
 return {"scene":scene,"filename":file.filename,"bytes":len(data),"status":"stored"}
@app.post("/api/jobs/{jid}/assemble")
def assemble(jid:str,authorization:str|None=Header(default=None)):
 auth(authorization)
 if not shutil.which("ffmpeg"): raise HTTPException(503,"FFmpeg is not installed on this host")
 c=db(); job=job_or_404(c,jid); clips=c.execute("SELECT * FROM clips WHERE job_id=? ORDER BY scene",(jid,)).fetchall()
 if not clips: raise HTTPException(400,"Upload scene clips first")
 scenes=[r["scene"] for r in clips]
 if scenes!=list(range(1,max(scenes)+1)): raise HTTPException(400,"Scene sequence must start at 1 and contain no gaps")
 folder=MEDIA/jid; listing=folder/"concat.txt"
 listing.write_text("\n".join("file '"+Path(r["path"]).name+"'" for r in clips),encoding="utf-8")
 output=folder/"final.mp4"
 p=subprocess.run(["ffmpeg","-y","-f","concat","-safe","0","-i",str(listing),"-c","copy","-movflags","+faststart",str(output)],capture_output=True,text=True)
 if p.returncode: raise HTTPException(400,"Assembly failed; clips may have incompatible codecs. "+p.stderr[-900:])
 c.execute("UPDATE jobs SET status='assembled',approved_at=NULL,youtube_id=NULL WHERE id=?",(jid,)); c.commit(); c.close()
 return {"status":"assembled","scene_count":len(clips),"preview_url":f"/api/jobs/{jid}/preview","approval_required":True}
@app.get("/api/jobs/{jid}/preview")
def preview(jid:str,authorization:str|None=Header(default=None)):
 auth(authorization); path=MEDIA/jid/"final.mp4"
 if not path.exists(): raise HTTPException(404,"Assembled video not found")
 return FileResponse(path,media_type="video/mp4",filename="ASAI-preview.mp4")
@app.get("/api/jobs/{jid}")
def get_job(jid:str,authorization:str|None=Header(default=None)):
 auth(authorization); c=db(); j=job_or_404(c,jid); clips=c.execute("SELECT scene,filename FROM clips WHERE job_id=? ORDER BY scene",(jid,)).fetchall(); c.close()
 return {**dict(j),"clips":[dict(x) for x in clips],"assembled":(MEDIA/jid/"final.mp4").exists(),"approval_required":True}
@app.post("/api/jobs/{jid}/approve")
def approve(jid:str,authorization:str|None=Header(default=None)):
 auth(authorization); c=db(); j=job_or_404(c,jid)
 if j["status"]!="assembled" or not (MEDIA/jid/"final.mp4").exists(): raise HTTPException(409,"Assemble and review the final video before approval")
 now=datetime.now(timezone.utc).isoformat()
 c.execute("UPDATE jobs SET status='approved',approved_at=? WHERE id=?",(now,jid)); c.commit(); c.close()
 return {"status":"approved","approved_at":now,"note":"Approval applies only to this exact assembled file. Any new clip or reassembly revokes approval."}
@app.post("/api/jobs/{jid}/publish")
def publish(jid:str,authorization:str|None=Header(default=None)):
 auth(authorization); c=db(); j=job_or_404(c,jid)
 if j["status"]!="approved" or not j["approved_at"]: raise HTTPException(403,"Per-video approval is required")
 required=["YOUTUBE_READONLY_CLIENT_ID","YOUTUBE_READONLY_CLIENT_SECRET","GOOGLE_REFRESH_TOKEN"]
 if any(not os.getenv(k) for k in required): raise HTTPException(503,"YouTube OAuth is not configured")
 scopes=["https://www.googleapis.com/auth/youtube.upload"]
 creds=Credentials(None,refresh_token=os.environ["GOOGLE_REFRESH_TOKEN"],token_uri="https://oauth2.googleapis.com/token",client_id=os.environ["YOUTUBE_READONLY_CLIENT_ID"],client_secret=os.environ["YOUTUBE_READONLY_CLIENT_SECRET"],scopes=scopes)
 api=build("youtube","v3",credentials=creds,cache_discovery=False)
 channels=api.channels().list(part="id",mine=True).execute().get("items",[])
 expected=os.getenv("EXPECTED_CHANNEL_ID","UCcVTqiJwpRyEkHDGUTv0hhg")
 if not channels or channels[0]["id"]!=expected: raise HTTPException(403,"Authenticated channel does not match ASAI channel")
 media=MediaFileUpload(str(MEDIA/jid/"final.mp4"),mimetype="video/mp4",resumable=True)
 body={"snippet":{"title":j["title"][:100],"description":j["description"][:5000],"categoryId":"23"},"status":{"privacyStatus":"private"}}
 result=api.videos().insert(part="snippet,status",body=body,media_body=media).execute()
 c.execute("UPDATE jobs SET status='uploaded_private',youtube_id=? WHERE id=?",(result["id"],jid)); c.commit(); c.close()
 return {"status":"uploaded_private","video_id":result["id"],"url":"https://youtube.com/watch?v="+result["id"],"note":"Private upload only; public release/scheduling is a separate approval step."}

@app.post('/api/irissa/telemetry')
def ingest_irissa_telemetry(payload:dict,authorization:str|None=Header(default=None)):
    auth(authorization)
    channel_id=(payload.get('channel_id') or os.getenv('EXPECTED_CHANNEL_ID') or '').strip()
    content_key=(payload.get('content_key') or '').strip()
    metrics=payload.get('metrics')
    if not isinstance(metrics,dict):
        raise HTTPException(400,'metrics must be an object of supported numeric values')
    try:
        return irissa.ingest_snapshot(channel_id,content_key,metrics,payload.get('captured_at'))
    except (ValueError,TypeError) as exc:
        raise HTTPException(400,str(exc))

@app.get('/api/irissa/events')
def get_irissa_events(status:str|None=None,limit:int=100,authorization:str|None=Header(default=None)):
    auth(authorization)
    return {'events':irissa.list_events(status=status,limit=limit),
            'metrics_supported':list(irissa.METRICS),
            'automation_status':'policy core connected; analytics scheduler and generation adapter not configured'}


@app.get('/evolution', response_class=HTMLResponse)
def evolution_map():
    page = Path(__file__).with_name('evolution_map.html')
    if not page.exists():
        raise HTTPException(404, 'Evolution map UI is not installed')
    return HTMLResponse(page.read_text(encoding='utf-8'))

@app.post('/api/irissa/evolution/evaluate')
def evaluate_irissa_evolution(payload:dict):
    # Read-only, bounded analysis endpoint; no data is persisted or acted upon.
    records = payload.get('records')
    if not isinstance(records, list):
        raise HTTPException(400, 'records must be an array')
    if len(records) > 1000:
        raise HTTPException(413, 'Dataset exceeds 1,000 content records')
    try:
        return evolution.evaluate(records)
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(400, str(exc))
