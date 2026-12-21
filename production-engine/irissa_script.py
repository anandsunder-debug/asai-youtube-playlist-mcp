"""IRISSA deterministic script-first stage; no LLM/API/video generation is invoked."""
import json, sqlite3, uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import HTMLResponse

def compose(payload):
    def field(name, default="", limit=1200, required=False):
        value=payload.get(name, default)
        if not isinstance(value,str): raise HTTPException(400,f"{name} must be text")
        value=value.strip()
        if required and not value: raise HTTPException(400,f"{name} is required")
        if len(value)>limit: raise HTTPException(400,f"{name} exceeds {limit} characters")
        return value
    title=field("title","Mallanna & Friends — Office Comedy",100) or "Mallanna & Friends — Office Comedy"
    premise=field("premise",limit=1200,required=True)
    conflict=field("conflict","The plan sounds easier than it really is.",800)
    twist=field("twist","A small detail exposes the flaw in the plan.",800)
    punchline=field("punchline",limit=500,required=True)
    lead=field("lead_character","Mallanna",60) or "Mallanna"
    foil=field("foil_character","Boss",60) or "Boss"
    language=field("language","Telangana Telugu",40) or "Telangana Telugu"
    seconds=payload.get("target_seconds",50)
    if not isinstance(seconds,int) or isinstance(seconds,bool) or not 20<=seconds<=90:
        raise HTTPException(400,"target_seconds must be an integer from 20 to 90")
    marks=[(0,7),(7,20),(20,38),(38,seconds)]
    beats=[
      ("Hook",f"{foil} walks in with an urgent request.",[(foil,f"{lead}! Oka important pani undi."),(lead,"Cheppandi saar, em ayindi?"),(foil,premise)]),
      ("Escalation",f"{lead} confidently explains the plan; {foil} is unconvinced.",[(lead,conflict),(foil,"Mari idi nijanga work avuthundaa?")]),
      ("Reversal","A close-up reveals the unexpected catch; hold for reaction.",[(foil,"Aagu... indulo edo twist undi kada?"),(lead,twist)]),
      ("Punchline",f"{lead} looks into camera after a comic pause.",[(foil,"Mari final ga em chepthav?"),(lead,punchline)])
    ]
    scenes=[]; lines=[]
    for i,(name,visual,dialogue) in enumerate(beats):
        start,end=marks[i]
        scenes.append({"scene":i+1,"name":name,"start_seconds":start,"end_seconds":end,"visual":visual,
                       "dialogue":[{"character":c,"line":t} for c,t in dialogue]})
        lines += [f"SCENE {i+1} — {name} ({start}–{end}s)",f"VISUAL: {visual}"]
        lines += [f"{c}: {t}" for c,t in dialogue]
        lines += [""]
    return {"title":title,"language":language,"format":"YouTube Short · 9:16","target_seconds":seconds,
      "scenes":scenes,"script_text":"\n".join(lines).strip(),
      "production_notes":["Maintain character, wardrobe and location continuity.","Use natural delivery and reaction pauses.",
       "Add readable subtitles.","Written script only: no video or audio has been generated."],
      "generator":"irissa_template_composer_v1","generation_mode":"deterministic_template"}

def router_factory(admin_auth, db_path):
    router=APIRouter()
    def connect():
        c=sqlite3.connect(db_path); c.row_factory=sqlite3.Row
        c.execute("CREATE TABLE IF NOT EXISTS irissa_scripts(id TEXT PRIMARY KEY,title TEXT,language TEXT,status TEXT,payload TEXT,created_at TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS irissa_script_audit(id INTEGER PRIMARY KEY,script_id TEXT,event TEXT,details TEXT,at TEXT)")
        c.commit(); return c
    @router.get("/script-studio",response_class=HTMLResponse)
    def script_studio():
        return """<!doctype html><meta name=viewport content='width=device-width,initial-scale=1'>
<title>IRISSA Script Studio</title><style>body{font:16px system-ui;max-width:760px;margin:18px auto;padding:0 14px;background:#f6f7f9;color:#171717}section{background:white;border:1px solid #ddd;border-radius:12px;padding:14px;margin:12px 0}input,textarea,button{box-sizing:border-box;width:100%;font:inherit;padding:11px;margin:5px 0;border:1px solid #ccc;border-radius:8px}button{background:#171717;color:white;border:0}button:disabled{opacity:.5}textarea{min-height:90px}pre{white-space:pre-wrap;overflow-wrap:anywhere}.hint{color:#555;font-size:13px}</style>
<h2>ASAI · IRISSA Script Studio</h2><p>Compose and save a written 4-scene draft. This stage does not render video or call a paid AI API.</p>
<section><label for=token>Engine admin token</label><input id=token type=password placeholder='ENGINE_ADMIN_TOKEN' autocomplete=off>
<input id=title placeholder='Video title' value='Mallanna Automate Chesindu!'>
<input id=lead value='Mallanna' placeholder='Lead character'><input id=foil value='Boss' placeholder='Second character'>
<input id=language value='Telangana Telugu' placeholder='Language'>
<input id=seconds type=number min=20 max=90 value=50 placeholder='Duration seconds'>
<textarea id=premise placeholder='Premise / opening situation'></textarea>
<textarea id=conflict placeholder='Conflict / escalation'></textarea>
<textarea id=twist placeholder='Unexpected reversal'></textarea>
<textarea id=punchline placeholder='Final punchline'></textarea>
<button id=generateBtn type=button>Generate and save script</button><p class=hint id=studioStatus role=status>Enter your engine token and complete the brief.</p></section>
<section><b>Saved script</b><pre id=out>Complete the brief to generate a draft.</pre><button id=queuebtn type=button disabled>Send this script to production queue</button><pre id=queueout></pre></section>
<script>
(function(){
  const el=(id)=>document.getElementById(id);
  let currentScriptId=null;
  const headers=()=>({'Content-Type':'application/json','Authorization':'Bearer '+el('token').value.trim()});
  const showError=(target,error)=>{el(target).textContent=(error&&error.message)?error.message:String(error);};
  async function generate(){
    const p={title:el('title').value,lead_character:el('lead').value,foil_character:el('foil').value,language:el('language').value,target_seconds:Number(el('seconds').value),premise:el('premise').value,conflict:el('conflict').value,twist:el('twist').value,punchline:el('punchline').value};
    el('queuebtn').disabled=true;el('queueout').textContent='';el('studioStatus').textContent='Generating script…';
    try{
      const r=await fetch('/api/irissa/scripts/generate',{method:'POST',headers:headers(),body:JSON.stringify(p)});
      const j=await r.json();if(!r.ok)throw new Error(j.detail||JSON.stringify(j));
      currentScriptId=j.id;el('queuebtn').disabled=false;
      el('out').textContent=j.script_text+'\\n\\nSTATUS: '+j.status+'\\nSCRIPT ID: '+j.id+'\\n\\n'+JSON.stringify(j.production_notes,null,2);
      el('studioStatus').textContent='Script saved successfully.';
      if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(j.script_text).catch(()=>{});}
    }catch(e){showError('out',e);el('studioStatus').textContent='Could not generate script. Check token and required fields.';}
  }
  async function sendToProduction(){
    if(!currentScriptId){el('queueout').textContent='Generate and save a script first.';return;}
    el('queuebtn').disabled=true;el('queueout').textContent='Submitting to production queue…';
    try{
      const r=await fetch('/api/irissa/scripts/'+encodeURIComponent(currentScriptId)+'/send-to-production',{method:'POST',headers:headers(),body:'{}'});
      const j=await r.json();if(!r.ok)throw new Error(j.detail||JSON.stringify(j));
      el('queueout').textContent=JSON.stringify(j,null,2)+'\\n\\nCurrent renderer: silent CPU text cards, not character animation. Human review is required.';
    }catch(e){showError('queueout',e);el('queuebtn').disabled=false;}
  }
  el('generateBtn').addEventListener('click',generate);
  el('queuebtn').addEventListener('click',sendToProduction);
})();
</script>"""
    @router.post("/api/irissa/scripts/generate")
    def generate(payload:dict,authorization:str|None=Header(default=None)):
        admin_auth(authorization); result=compose(payload); sid=str(uuid.uuid4())
        now=datetime.now(timezone.utc).isoformat()
        record={**result,"id":sid,"status":"SCRIPT_READY","created_at":now}
        c=connect()
        c.execute("INSERT INTO irissa_scripts VALUES(?,?,?,?,?,?)",(sid,result["title"],result["language"],"SCRIPT_READY",json.dumps(record,ensure_ascii=False),now))
        c.execute("INSERT INTO irissa_script_audit(script_id,event,details,at) VALUES(?,?,?,?)",
          (sid,"script_generated",json.dumps({"generator":result["generator"],"scene_count":len(result["scenes"])}),now))
        c.commit(); c.close(); return record
    @router.post("/api/irissa/scripts/{script_id}/send-to-production")
    def send_to_production(script_id:str,authorization:str|None=Header(default=None)):
        """Idempotently bridge a saved IRISSA script into the existing free worker queue."""
        admin_auth(authorization)
        c=connect()
        row=c.execute("SELECT payload FROM irissa_scripts WHERE id=?",(script_id,)).fetchone()
        if not row:
            c.close()
            raise HTTPException(404,"Script not found")
        script=json.loads(row["payload"])
        existing=c.execute("SELECT details FROM irissa_script_audit WHERE script_id=? AND event='production_queued' ORDER BY id DESC LIMIT 1",(script_id,)).fetchone()
        if existing:
            details=json.loads(existing["details"])
            c.close()
            return {**details,"status":"already_queued","idempotent":True}
        c.execute("""CREATE TABLE IF NOT EXISTS automated_production_jobs (
            id TEXT PRIMARY KEY, title TEXT NOT NULL, description TEXT NOT NULL,
            language TEXT NOT NULL, script TEXT NOT NULL, character_bible TEXT NOT NULL,
            target_seconds INTEGER NOT NULL, status TEXT NOT NULL,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            final_path TEXT, final_sha256 TEXT, qa_json TEXT, approved_at TEXT,
            approval_sha256 TEXT, uploaded_video_id TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS free_worker_tasks (
            id TEXT PRIMARY KEY, job_id TEXT NOT NULL, scene INTEGER NOT NULL,
            prompt TEXT NOT NULL, status TEXT NOT NULL, worker_id TEXT,
            output_path TEXT, error TEXT, created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL, UNIQUE(job_id, scene))""")
        job_id=str(uuid.uuid4())
        now=datetime.now(timezone.utc).isoformat()
        scenes=script.get("scenes",[])
        if not scenes or len(scenes)>12:
            c.close()
            raise HTTPException(409,"Script has no valid scene plan")
        normalized=[]
        lines=[]
        for index,scene in enumerate(scenes,1):
            if not isinstance(scene,dict) or scene.get("scene") != index:
                c.close()
                raise HTTPException(409,"Scene plan must contain ordered scene objects numbered from 1")
            dialogue_items=scene.get("dialogue",[])
            if not isinstance(dialogue_items,list):
                c.close()
                raise HTTPException(409,"Scene dialogue must be a list")
            dialogue="\n".join(
                f"{str(item.get('character','')).strip()}: {str(item.get('line','')).strip()}"
                for item in dialogue_items
                if isinstance(item,dict) and str(item.get("line","")).strip()
            )
            # The CPU renderer displays this text directly; keep it concise and scene-specific.
            prompt="\n".join(part for part in (
                f"SCENE {index}: {str(scene.get('name','Scene')).strip()}",
                f"VISUAL: {str(scene.get('visual','')).strip()}",
                f"DIALOGUE:\n{dialogue}" if dialogue else ""
            ) if part)
            if len(prompt)>1200:
                c.close()
                raise HTTPException(409,f"Scene {index} exceeds the 1,200-character renderer limit")
            normalized.append((index,prompt))
            lines.append(prompt)
        script_text="\n\n".join(lines)
        first_dialogue=scenes[0].get("dialogue",[])
        lead_name=first_dialogue[0].get("character","Mallanna") if first_dialogue and isinstance(first_dialogue[0],dict) else "Mallanna"
        character_bible=f"Lead: {lead_name}; maintain consistent characters and wardrobe."
        requested_seconds=int(script.get("target_seconds",24))
        # Current free worker renders a fixed 6-second silent text-card per scene.
        render_seconds=6*len(scenes)
        description=(f"IRISSA script {script_id}. Requested duration: {requested_seconds}s. "
                     f"Current renderer output: {render_seconds}s of silent text-led cards.")
        c.execute("""INSERT INTO automated_production_jobs
            (id,title,description,language,script,character_bible,target_seconds,status,
             created_at,updated_at,final_path,final_sha256,qa_json,approved_at,approval_sha256,uploaded_video_id)
            VALUES(?,?,?,?,?,?,?,'queued',?,?,NULL,NULL,NULL,NULL,NULL,NULL)""",
            (job_id,script.get("title","ASAI video"),description,script.get("language","Telugu"),
             script_text,character_bible,render_seconds,now,now))
        task_ids=[]
        for scene_number,prompt in normalized:
            task_id=str(uuid.uuid5(uuid.NAMESPACE_URL,f"{job_id}:{scene_number}:{prompt}"))
            c.execute("""INSERT INTO free_worker_tasks
                (id,job_id,scene,prompt,status,worker_id,output_path,error,created_at,updated_at)
                VALUES(?,?,?,?,'queued',NULL,NULL,NULL,?,?)""",
                (task_id,job_id,scene_number,prompt,now,now))
            task_ids.append(task_id)
        details={"job_id":job_id,"script_id":script_id,"scene_count":len(scenes),
                 "task_ids":task_ids,"renderer":"self_hosted_cpu_text_cards",
                 "expected_duration_seconds":render_seconds,"audio":"silent",
                 "status":"queued","approval_required":True}
        c.execute("UPDATE irissa_scripts SET status='PRODUCTION_QUEUED' WHERE id=?",(script_id,))
        c.execute("INSERT INTO irissa_script_audit(script_id,event,details,at) VALUES(?,?,?,?)",
                  (script_id,"production_queued",json.dumps(details),now))
        c.commit()
        c.close()
        return details

    @router.get("/api/irissa/scripts")
    def list_scripts(limit:int=20,authorization:str|None=Header(default=None)):
        admin_auth(authorization)
        if not 1<=limit<=100: raise HTTPException(400,"limit must be 1–100")
        c=connect(); rows=c.execute("SELECT id,title,language,status,created_at FROM irissa_scripts ORDER BY created_at DESC LIMIT ?",(limit,)).fetchall(); c.close()
        return {"scripts":[dict(r) for r in rows]}
    @router.get("/api/irissa/scripts/{script_id}")
    def get_script(script_id:str,authorization:str|None=Header(default=None)):
        admin_auth(authorization); c=connect()
        row=c.execute("SELECT payload FROM irissa_scripts WHERE id=?",(script_id,)).fetchone()
        if not row: c.close(); raise HTTPException(404,"Script not found")
        audit=c.execute("SELECT event,details,at FROM irissa_script_audit WHERE script_id=? ORDER BY id",(script_id,)).fetchall(); c.close()
        return {"script":json.loads(row["payload"]),"audit":[{**dict(x),"details":json.loads(x["details"])} for x in audit]}
    return router
