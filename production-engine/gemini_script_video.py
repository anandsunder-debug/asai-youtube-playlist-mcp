"""Fail-closed Gemini script-to-video integration. Disabled unless explicitly enabled."""
import os, json, uuid, hashlib, sqlite3, base64, subprocess, shutil
from datetime import datetime, timezone, timedelta
from pathlib import Path
from fastapi import APIRouter, Header, HTTPException, UploadFile, File, Form
import requests
from google.auth import default as google_auth_default
from google.auth.transport.requests import Request as GoogleAuthRequest

MODEL="gemini-omni-1.2-flash"
PRICE_KEY="GEMINI_VIDEO_PRICE_PER_SECOND_USD"
MAX_KEY="GEMINI_VIDEO_MAX_COST_USD"
def now(): return datetime.now(timezone.utc).isoformat()
def digest(x): return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def compile_script(script, language="Telugu", character_bible="", target_seconds=30):
    if not isinstance(script,str) or not script.strip() or len(script)>20000: raise ValueError("script must be 1–20,000 characters")
    paragraphs=[p.strip() for p in script.split("\n") if p.strip()]
    if not paragraphs: raise ValueError("script is empty")
    if not 6<=int(target_seconds)<=180: raise ValueError("target_seconds must be 6–180")
    if len(paragraphs)>12: raise ValueError("maximum 12 scenes; combine dialogue paragraphs")
    if int(target_seconds)<3*len(paragraphs) or int(target_seconds)>15*len(paragraphs): raise ValueError("target duration must allow 3–15 seconds per scene; adjust scene breaks or target duration")
    base,rem=divmod(int(target_seconds),len(paragraphs))
    scenes=[]
    for i,p in enumerate(paragraphs):
        seconds=max(3,min(15,base+(i<rem)))
        prompt=(f"Realistic cinematic Telugu {language} comedy, vertical 9:16. Character continuity: {character_bible or 'same lead character, face and wardrobe throughout'}. "
                f"Scene {i+1}. Perform this exact dialogue with natural expression and accurate lip sync: {p}. "
                "Natural movement, realistic lighting, clear dialogue audio, no extra dialogue, no text overlays.")
        scenes.append({"scene":i+1,"dialogue":p,"duration_seconds":seconds,"prompt":prompt})
    return scenes

def router_factory(auth_fn, db_path, media_dir):
    router=APIRouter()
    def db():
        c=sqlite3.connect(db_path); c.row_factory=sqlite3.Row
        c.execute("""CREATE TABLE IF NOT EXISTS gemini_jobs(id TEXT PRIMARY KEY,title TEXT,script TEXT,scenes TEXT,script_hash TEXT,scene_hash TEXT,status TEXT,quote TEXT,approval_hash TEXT,approved_at TEXT,created_at TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS gemini_scenes(job_id TEXT,scene INTEGER,idem TEXT UNIQUE,status TEXT,interaction_id TEXT,error TEXT,output_path TEXT,PRIMARY KEY(job_id,scene))""")
        c.execute("""CREATE TABLE IF NOT EXISTS gemini_audit(id INTEGER PRIMARY KEY,job_id TEXT,event TEXT,details TEXT,at TEXT)""")
        c.commit(); return c
    def auth(a): auth_fn(a)
    def job(c,j):
        r=c.execute("SELECT * FROM gemini_jobs WHERE id=?",(j,)).fetchone()
        if not r: raise HTTPException(404,"Job not found")
        return r
    def log(c,j,e,d): c.execute("INSERT INTO gemini_audit(job_id,event,details,at) VALUES(?,?,?,?)",(j,e,json.dumps(d),now()))
    @router.post("/api/gemini/jobs")
    def create(p:dict,authorization:str|None=Header(default=None)):
        auth(authorization)
        try: scenes=compile_script(p.get("script"),p.get("language","Telugu"),p.get("character_bible",""),p.get("target_seconds",30))
        except (ValueError,TypeError) as e: raise HTTPException(400,str(e))
        j=str(uuid.uuid4()); sh=digest({"script":p["script"],"language":p.get("language","Telugu"),"character_bible":p.get("character_bible","")}); ch=digest(scenes)
        c=db(); c.execute("INSERT INTO gemini_jobs VALUES(?,?,?,?,?,?,?,?,?,?,?)",(j,(p.get("title") or "ASAI video")[:100],p["script"],json.dumps(scenes,ensure_ascii=False),sh,ch,"awaiting_manual_clips",None,None,None,now()))
        for s in scenes: c.execute("INSERT INTO gemini_scenes(job_id,scene,idem,status,interaction_id,error,output_path) VALUES(?,?,?,'awaiting_manual_clip',NULL,NULL,NULL)",(j,s["scene"],digest({"job":j,"scene":s["scene"],"scene_hash":ch,"mode":"manual"})))
        log(c,j,"script_compiled",{"script_hash":sh,"scene_hash":ch,"mode":"free_manual"}); c.commit(); c.close()
        return {"id":j,"status":"draft","script_hash":sh,"scene_hash":ch,"scenes":scenes}
    @router.post("/api/gemini/jobs/{j}/quote")
    def quote(j:str,authorization:str|None=Header(default=None)):
        auth(authorization); c=db(); r=job(c,j); scenes=json.loads(r["scenes"])
        try: price=float(os.environ[PRICE_KEY]); ceiling=float(os.environ[MAX_KEY])
        except (KeyError,ValueError): raise HTTPException(503,"Quote blocked: operator must configure verified price and hard cost ceiling")
        if price<=0 or ceiling<=0: raise HTTPException(503,"Invalid price or ceiling")
        seconds=sum(s["duration_seconds"] for s in scenes); cost=round(seconds*price,4)
        if cost>ceiling: raise HTTPException(402,"Quote exceeds configured maximum spend")
        q={"model":os.getenv("GEMINI_VIDEO_MODEL",MODEL),"seconds":seconds,"resolution":"720p","aspect_ratio":"9:16","price_per_second_usd":price,"estimated_cost_usd":cost,"max_cost_usd":ceiling,"currency":"USD","expires_at":(datetime.now(timezone.utc)+timedelta(minutes=30)).isoformat()}
        ah=digest({"script_hash":r["script_hash"],"scene_hash":r["scene_hash"],"quote":q}); q["approval_hash"]=ah
        c.execute("UPDATE gemini_jobs SET quote=?,approval_hash=?,approved_at=NULL,status='quoted' WHERE id=?",(json.dumps(q),ah,j)); log(c,j,"quote_created",q); c.commit(); c.close(); return q
    @router.post("/api/gemini/jobs/{j}/approve")
    def approve(j:str,p:dict,authorization:str|None=Header(default=None)):
        auth(authorization); c=db(); r=job(c,j)
        if not r["quote"]: raise HTTPException(409,"Quote first")
        q=json.loads(r["quote"])
        if datetime.fromisoformat(q["expires_at"])<=datetime.now(timezone.utc): raise HTTPException(409,"Quote expired")
        if p.get("approval_hash")!=r["approval_hash"] or p.get("max_cost_usd")!=q["max_cost_usd"]: raise HTTPException(409,"Approval must match exact script, scene plan and ceiling")
        c.execute("UPDATE gemini_jobs SET approved_at=?,status='approved' WHERE id=?",(now(),j)); log(c,j,"cost_approved",{"approval_hash":r["approval_hash"],"max_cost_usd":q["max_cost_usd"]}); c.commit(); c.close()
        return {"status":"approved","approval_hash":r["approval_hash"]}
    @router.get("/api/gemini/jobs/{j}/prompt-pack")
    def prompt_pack(j:str,authorization:str|None=Header(default=None)):
        auth(authorization); c=db(); r=job(c,j); c.close()
        return {"title":r["title"],"scenes":json.loads(r["scenes"]),"instructions":"Generate each scene manually in Gemini using the prompt. Download each clip as MP4, then upload it to the matching scene number. Use only a free tier; do not proceed if Gemini asks for payment or credits."}
    @router.post("/api/gemini/jobs/{j}/manual-upload")
    async def manual_upload(j:str,scene:int=Form(...),file:UploadFile=File(...),authorization:str|None=Header(default=None)):
        auth(authorization)
        if file.content_type not in ("video/mp4","application/octet-stream"): raise HTTPException(400,"Upload MP4 clips only")
        c=db(); r=job(c,j)
        row=c.execute("SELECT status FROM gemini_scenes WHERE job_id=? AND scene=?",(j,scene)).fetchone()
        if not row: c.close(); raise HTTPException(404,"Scene number not found in script")
        data=await file.read()
        if len(data)>300*1024*1024: c.close(); raise HTTPException(413,"Clip exceeds 300 MB")
        if len(data)<12 or data[4:8]!=b"ftyp": c.close(); raise HTTPException(400,"File does not look like a valid MP4")
        folder=Path(media_dir).resolve()/"gemini"/j; folder.mkdir(parents=True,exist_ok=True)
        path=folder/f"scene_{scene:02d}.mp4"; path.write_bytes(data)
        if not shutil.which("ffprobe"): c.close(); raise HTTPException(503,"ffprobe is unavailable")
        probe=subprocess.run(["ffprobe","-v","error","-show_entries","format=duration:stream=codec_type,width,height","-of","json",str(path)],capture_output=True,text=True,timeout=45)
        try:
            meta=json.loads(probe.stdout); streams=meta["streams"]; duration=float(meta["format"]["duration"])
            v=next(x for x in streams if x["codec_type"]=="video")
            if duration<=0 or v["height"]<=v["width"]: raise ValueError("clip must be non-empty portrait video")
        except Exception as e:
            path.unlink(missing_ok=True); c.close(); raise HTTPException(422,"Clip QA failed: "+str(e))
        c.execute("UPDATE gemini_scenes SET status='completed',output_path=?,error=NULL WHERE job_id=? AND scene=?",(str(path),j,scene))
        pending=c.execute("SELECT COUNT(*) FROM gemini_scenes WHERE job_id=? AND status!='completed'",(j,)).fetchone()[0]
        if pending==0: c.execute("UPDATE gemini_jobs SET status='clips_ready' WHERE id=?",(j,))
        log(c,j,"manual_clip_uploaded",{"scene":scene,"bytes":len(data),"duration_seconds":duration,"width":v["width"],"height":v["height"],"mode":"free_manual"})
        c.commit(); c.close()
        return {"scene":scene,"status":"accepted","duration_seconds":duration,"width":v["width"],"height":v["height"],"remaining_scenes":pending}
    @router.post("/api/gemini/jobs/{j}/generate")
    def generate(j:str,authorization:str|None=Header(default=None)):
        auth(authorization)
        if os.getenv("GEMINI_VIDEO_ENABLED","false").lower()!="true": raise HTTPException(423,"Generation disabled; no provider call made")
        project=os.getenv("GEMINI_VERTEX_PROJECT_ID")
        if not project: raise HTTPException(503,"Vertex project ID missing")
        c=db(); r=job(c,j)
        if r["status"]!="approved" or not r["approved_at"]: raise HTTPException(403,"Exact cost approval required")
        q=json.loads(r["quote"])
        if datetime.fromisoformat(q["expires_at"])<=datetime.now(timezone.utc): raise HTTPException(409,"Quote expired")
        if q["model"]!=os.getenv("GEMINI_VIDEO_MODEL",MODEL): raise HTTPException(409,"Model changed after approval")
        try:
            creds,_=google_auth_default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
            if not creds.valid: creds.refresh(GoogleAuthRequest())
        except Exception: raise HTTPException(503,"Google Cloud ADC credentials unavailable")
        output=[]
        for s in json.loads(r["scenes"]):
            idem=digest({"job":j,"scene":s["scene"],"scene_hash":r["scene_hash"],"model":q["model"]})
            old=c.execute("SELECT status,interaction_id FROM gemini_scenes WHERE job_id=? AND scene=?",(j,s["scene"])).fetchone()
            if old:
                output.append({"scene":s["scene"],"status":old["status"],"interaction_id":old["interaction_id"]}); continue
            c.execute("INSERT INTO gemini_scenes(job_id,scene,idem,status,interaction_id,error,output_path) VALUES(?,?,?,'submitting',NULL,NULL,NULL)",(j,s["scene"],idem)); c.commit()
            body={"model":q["model"],"background":True,"store":True,"input":[{"type":"user_input","content":[{"type":"text","text":s["prompt"]}]}],"response_format":[{"type":"video","delivery":"inline","aspect_ratio":"9:16","resolution":"720p","duration":str(s["duration_seconds"])+"s"}],"generation_config":{"video_config":{"task":"text_to_video"}}}
            try:
                resp=requests.post(f"https://aiplatform.googleapis.com/v1beta1/projects/{project}/locations/global/interactions",headers={"Authorization":"Bearer "+creds.token},json=body,timeout=90); resp.raise_for_status(); data=resp.json()
                if not data.get("id"): raise RuntimeError("provider response missing interaction ID")
                c.execute("UPDATE gemini_scenes SET status=?,interaction_id=? WHERE job_id=? AND scene=?",(data.get("status","in_progress"),data["id"],j,s["scene"])); log(c,j,"scene_submitted",{"scene":s["scene"],"interaction_id":data["id"]}); c.commit()
                output.append({"scene":s["scene"],"status":data.get("status"),"interaction_id":data["id"]})
            except Exception as e:
                c.execute("UPDATE gemini_scenes SET status='submission_unknown',error=? WHERE job_id=? AND scene=?",(str(e)[:400],j,s["scene"])); log(c,j,"submission_unknown",{"scene":s["scene"]}); c.commit(); c.close()
                raise HTTPException(502,"Submission outcome unknown. Reconcile with provider before any retry.")
        c.execute("UPDATE gemini_jobs SET status='generating' WHERE id=?",(j,)); c.commit(); c.close()
        return {"status":"generating","scenes":output}
    @router.get("/api/gemini/jobs/{j}")
    def status(j:str,authorization:str|None=Header(default=None)):
        auth(authorization); c=db(); r=job(c,j); ss=c.execute("SELECT scene,status,interaction_id,error FROM gemini_scenes WHERE job_id=? ORDER BY scene",(j,)).fetchall(); c.close()
        return {"id":j,"status":r["status"],"scenes":[dict(x) for x in ss],"assembled":r["status"]=="assembled","preview_url":f"/api/gemini/jobs/{j}/preview" if r["status"]=="assembled" else None}
    @router.post("/api/gemini/jobs/{j}/poll")
    def poll(j:str,authorization:str|None=Header(default=None)):
        auth(authorization); project=os.getenv("GEMINI_VERTEX_PROJECT_ID")
        if not project: raise HTTPException(503,"Vertex project ID missing")
        try:
            creds,_=google_auth_default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
            if not creds.valid: creds.refresh(GoogleAuthRequest())
        except Exception: raise HTTPException(503,"Google Cloud ADC credentials unavailable")
        c=db(); r=job(c,j); rows=c.execute("SELECT * FROM gemini_scenes WHERE job_id=?",(j,)).fetchall()
        results=[]; folder=Path(media_dir).resolve()/"gemini"/j; folder.mkdir(parents=True,exist_ok=True)
        for row in rows:
            if not row["interaction_id"]:
                results.append({"scene":row["scene"],"status":row["status"]}); continue
            try:
                response=requests.get(f"https://aiplatform.googleapis.com/v1beta1/projects/{project}/locations/global/interactions/{row['interaction_id']}",headers={"Authorization":"Bearer "+creds.token},timeout=60)
                response.raise_for_status(); data=response.json(); state=data.get("status","in_progress")
                if state=="completed":
                    video=None
                    for step in data.get("steps",[]):
                        for item in step.get("content",[]):
                            if item.get("type")=="video" and item.get("mime_type")=="video/mp4" and item.get("data"):
                                video=base64.b64decode(item["data"],validate=True)
                    if not video or len(video)<12 or video[4:8]!=b"ftyp":
                        raise ValueError("Completed response did not contain a valid inline MP4")
                    path=folder/f"scene_{row['scene']:02d}.mp4"; path.write_bytes(video)
                    c.execute("UPDATE gemini_scenes SET status='completed',output_path=?,error=NULL WHERE job_id=? AND scene=?",(str(path),j,row["scene"]))
                    results.append({"scene":row["scene"],"status":"completed","bytes":len(video)})
                elif state in ("failed","cancelled"):
                    c.execute("UPDATE gemini_scenes SET status=?,error=? WHERE job_id=? AND scene=?",(state,json.dumps(data.get("error",{}))[:400],j,row["scene"]))
                    results.append({"scene":row["scene"],"status":state})
                else: results.append({"scene":row["scene"],"status":state})
            except Exception as e:
                results.append({"scene":row["scene"],"status":"poll_error","error":str(e)[:200]})
            c.commit()
        remaining=c.execute("SELECT COUNT(*) FROM gemini_scenes WHERE job_id=? AND status!='completed'",(j,)).fetchone()[0]
        if rows and remaining==0: c.execute("UPDATE gemini_jobs SET status='clips_ready' WHERE id=?",(j,)); c.commit()
        log(c,j,"provider_poll",{"scenes":results}); c.commit(); c.close()
        return {"status":"clips_ready" if rows and remaining==0 else "generating","scenes":results}
    @router.get("/api/gemini/jobs/{j}/scenes/{scene}/download")
    def download_scene(j:str,scene:int,authorization:str|None=Header(default=None)):
        auth(authorization); c=db(); row=c.execute("SELECT output_path,status FROM gemini_scenes WHERE job_id=? AND scene=?",(j,scene)).fetchone(); c.close()
        if not row or row["status"]!="completed" or not row["output_path"]: raise HTTPException(404,"Completed scene MP4 not available")
        from fastapi.responses import FileResponse
        path=Path(row["output_path"])
        if not path.exists(): raise HTTPException(404,"Scene file missing from host storage")
        return FileResponse(path,media_type="video/mp4",filename=f"scene_{scene:02d}.mp4")
    @router.post("/api/gemini/jobs/{j}/assemble")
    def assemble(j:str,authorization:str|None=Header(default=None)):
        auth(authorization)
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"): raise HTTPException(503,"FFmpeg/ffprobe unavailable")
        c=db(); r=job(c,j); scenes=c.execute("SELECT * FROM gemini_scenes WHERE job_id=? ORDER BY scene",(j,)).fetchall()
        expected=len(json.loads(r["scenes"]))
        if len(scenes)!=expected or any(x["status"]!="completed" or not x["output_path"] for x in scenes):
            raise HTTPException(409,"All generated scenes must be completed before assembly")
        folder=Path(media_dir).resolve()/"gemini"/j; listing=folder/"concat.txt"
        listing.write_text("\n".join("file '"+Path(x["output_path"]).name+"'" for x in scenes),encoding="utf-8")
        output=folder/"final.mp4"
        p=subprocess.run(["ffmpeg","-y","-f","concat","-safe","0","-i",str(listing),"-c:v","libx264","-c:a","aac","-movflags","+faststart",str(output)],capture_output=True,text=True,timeout=900)
        if p.returncode: raise HTTPException(422,"FFmpeg assembly failed: "+p.stderr[-500:])
        probe=subprocess.run(["ffprobe","-v","error","-show_entries","format=duration:stream=codec_type,width,height","-of","json",str(output)],capture_output=True,text=True,timeout=60)
        try:
            meta=json.loads(probe.stdout); streams=meta["streams"]; duration=float(meta["format"]["duration"])
            video=next(x for x in streams if x["codec_type"]=="video")
            if not (video["height"]>video["width"] and duration>0): raise ValueError("not portrait or zero duration")
            if not any(x["codec_type"]=="audio" for x in streams): raise ValueError("final video has no audio stream")
        except Exception as e: raise HTTPException(422,"Final video QA failed: "+str(e))
        c.execute("UPDATE gemini_jobs SET status='assembled' WHERE id=?",(j,)); log(c,j,"assembled",{"duration_seconds":duration,"width":video["width"],"height":video["height"],"bytes":output.stat().st_size}); c.commit(); c.close()
        return {"status":"assembled","duration_seconds":duration,"width":video["width"],"height":video["height"],"preview_url":f"/api/gemini/jobs/{j}/preview","release_approval_required":True}
    @router.get("/api/gemini/jobs/{j}/preview")
    def preview(j:str,authorization:str|None=Header(default=None)):
        auth(authorization); path=Path(media_dir).resolve()/"gemini"/j/"final.mp4"
        if not path.exists(): raise HTTPException(404,"Assembled preview not found")
        from fastapi.responses import FileResponse
        return FileResponse(path,media_type="video/mp4",filename="ASAI-Gemini-preview.mp4")
    return router
