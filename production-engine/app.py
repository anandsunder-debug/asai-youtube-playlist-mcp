import os, json, sqlite3, uuid, subprocess, shutil, time, hmac, hashlib, base64, html
from pathlib import Path
from datetime import datetime, timezone
from fastapi import FastAPI, UploadFile, File, Form, Header, HTTPException
from fastapi.responses import HTMLResponse, FileResponse, RedirectResponse
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
import control_loop as irissa
import evolution_engine as evolution
import youtube_readonly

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
def job_or_404(c,jid):
 r=c.execute("SELECT * FROM jobs WHERE id=?",(jid,)).fetchone()
 if not r: raise HTTPException(404,"Job not found")
 return r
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
def evaluate_irissa_evolution(payload:dict, authorization:str|None=Header(default=None)):
    auth(authorization)
    records = payload.get('records')
    if not isinstance(records, list):
        raise HTTPException(400, 'records must be an array')
    if len(records) > 10000:
        raise HTTPException(413, 'Dataset exceeds 10,000 content records')
    try:
        return evolution.evaluate(records)
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(400, str(exc))


def _oauth_state():
    nonce = uuid.uuid4().hex
    stamp = str(int(time.time()))
    payload = stamp + ":" + nonce
    sig = hmac.new(os.environ["ENGINE_ADMIN_TOKEN"].encode(), payload.encode(), hashlib.sha256).hexdigest()
    return base64.urlsafe_b64encode((payload + ":" + sig).encode()).decode().rstrip("=")

def _valid_oauth_state(state):
    try:
        decoded = base64.urlsafe_b64decode(state + "=" * (-len(state) % 4)).decode()
        stamp, nonce, sig = decoded.split(":")
        payload = stamp + ":" + nonce
        expected = hmac.new(os.environ["ENGINE_ADMIN_TOKEN"].encode(), payload.encode(), hashlib.sha256).hexdigest()
        return abs(int(time.time()) - int(stamp)) <= 600 and hmac.compare_digest(sig, expected)
    except Exception:
        return False

@app.get("/api/irissa/youtube/oauth/start")
def youtube_oauth_start(authorization:str|None=Header(default=None)):
    auth(authorization)
    required = ["YOUTUBE_READONLY_CLIENT_ID", "YOUTUBE_READONLY_CLIENT_SECRET", "YOUTUBE_OAUTH_REDIRECT_URI", "ENGINE_ADMIN_TOKEN"]
    missing = [key for key in required if not os.getenv(key)]
    if missing:
        raise HTTPException(503, "Configure these Render environment variables first: " + ", ".join(missing))
    from google_auth_oauthlib.flow import Flow
    flow = Flow.from_client_config(
        {"web":{"client_id":os.environ["YOUTUBE_READONLY_CLIENT_ID"],"client_secret":os.environ["YOUTUBE_READONLY_CLIENT_SECRET"],
                "auth_uri":"https://accounts.google.com/o/oauth2/auth",
                "token_uri":"https://oauth2.googleapis.com/token"}},
        scopes=youtube_readonly.SCOPES, redirect_uri=os.environ["YOUTUBE_OAUTH_REDIRECT_URI"])
    state = _oauth_state()
    url, _ = flow.authorization_url(state=state, access_type="offline", prompt="consent",
                                    include_granted_scopes="true")
    return {"authorization_url":url,"state_expires_in_seconds":600,
            "scopes":youtube_readonly.SCOPES,"note":"Owner authorization only; read-only scopes."}

@app.get("/api/irissa/youtube/oauth/callback", response_class=HTMLResponse)
def youtube_oauth_callback(code:str|None=None,state:str|None=None,error:str|None=None):
    if error:
        raise HTTPException(400, "Google authorization was not completed: " + error)
    if not code or not state or not _valid_oauth_state(state):
        raise HTTPException(400, "Invalid or expired OAuth state. Start the connection again from the authenticated control room.")
    from google_auth_oauthlib.flow import Flow
    flow = Flow.from_client_config(
        {"web":{"client_id":os.environ["YOUTUBE_READONLY_CLIENT_ID"],"client_secret":os.environ["YOUTUBE_READONLY_CLIENT_SECRET"],
                "auth_uri":"https://accounts.google.com/o/oauth2/auth",
                "token_uri":"https://oauth2.googleapis.com/token"}},
        scopes=youtube_readonly.SCOPES, state=state, redirect_uri=os.environ["YOUTUBE_OAUTH_REDIRECT_URI"])
    flow.fetch_token(code=code)
    token = flow.credentials.refresh_token
    if not token:
        raise HTTPException(400, "Google did not return a refresh token. Revoke this app's access in your Google account and retry with consent.")
    safe_token = html.escape(token, quote=True)
    return HTMLResponse("""<!doctype html><meta name=viewport content='width=device-width,initial-scale=1'>
<title>ASAI YouTube authorization</title><main style='font:16px system-ui;max-width:720px;margin:35px auto;padding:16px'>
<h1>ASAI read-only authorization complete</h1>
<p>Google granted the requested YouTube read-only scopes. Copy the refresh token below directly into the Render environment variable <b>YOUTUBE_READONLY_REFRESH_TOKEN</b>. Do not send it in chat or save it in GitHub.</p>
<textarea id=t readonly style='width:100%;height:100px'>""" + safe_token + """</textarea>
<button onclick="navigator.clipboard.writeText(document.querySelector('#t').value)">Copy refresh token</button>
<p>In Render, add the environment variable, save changes and restart the existing production-engine service. Then return to the control room and run Sync from YouTube.</p>
<p>This page does not store the token on the server. Close it after copying.</p></main>""")

@app.get("/api/irissa/youtube/status")
def youtube_status(authorization:str|None=Header(default=None)):
    auth(authorization)
    keys = ["YOUTUBE_READONLY_CLIENT_ID","YOUTUBE_READONLY_CLIENT_SECRET","YOUTUBE_READONLY_REFRESH_TOKEN","EXPECTED_CHANNEL_ID"]
    configured = [key for key in keys if bool(os.getenv(key))]
    missing = [key for key in keys if not os.getenv(key)]
    return {"connected":not missing,"configured":configured,"missing":missing,
            "scopes":youtube_readonly.SCOPES,"mode":"read_only",
            "note":"Status checks configuration only; ownership is verified on snapshot."}

@app.post("/api/irissa/youtube/snapshot")
def youtube_snapshot(payload:dict|None=None,authorization:str|None=Header(default=None)):
    auth(authorization)
    try:
        days = int((payload or {}).get("days",90))
        limit = int((payload or {}).get("max_videos",1000))
        if days < 1 or days > 365 or limit < 1 or limit > 1000:
            raise HTTPException(400,"days must be 1–365 and max_videos 1–1000")
        expected = os.getenv("EXPECTED_CHANNEL_ID","UCcVTqiJwpRyEkHDGUTv0hhg")
        return youtube_readonly.fetch_snapshot(expected,days,limit)
    except HTTPException:
        raise
    except PermissionError as exc:
        raise HTTPException(403,str(exc))
    except RuntimeError as exc:
        raise HTTPException(503,str(exc))
    except Exception as exc:
        raise HTTPException(502,"YouTube read-only retrieval failed: "+str(exc)[:400])
