"""IRISSA deterministic script-first stage; no LLM/API/video generation is invoked."""
import json, sqlite3, uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Header, HTTPException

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
