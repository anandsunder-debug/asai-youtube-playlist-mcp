"""Automated free-first production orchestration for ASAI–IRISSA.

This API creates a production job and queues scene tasks for the self-hosted worker.
The renderer remains explicitly text-led/silent unless a separately reviewed worker
adapter is installed. Public publishing is never performed by this module.
"""
from __future__ import annotations
import json, os, sqlite3, uuid
from datetime import datetime, timezone
from pathlib import Path
from fastapi import APIRouter, Header, HTTPException

def router_factory(admin_auth, db_path, media_dir):
    router = APIRouter()

    def connect():
        c = sqlite3.connect(db_path)
        c.row_factory = sqlite3.Row
        c.execute("""CREATE TABLE IF NOT EXISTS automated_production_jobs (
            id TEXT PRIMARY KEY, title TEXT NOT NULL, description TEXT NOT NULL,
            language TEXT NOT NULL, script TEXT NOT NULL, character_bible TEXT NOT NULL,
            target_seconds INTEGER NOT NULL, status TEXT NOT NULL,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            final_path TEXT, final_sha256 TEXT, qa_json TEXT, approved_at TEXT,
            approval_sha256 TEXT, uploaded_video_id TEXT)""")
        c.commit()
        return c

    def stamp():
        return datetime.now(timezone.utc).isoformat()

    def require_job(c, job_id):
        row = c.execute("SELECT * FROM automated_production_jobs WHERE id=?", (job_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Production job not found")
        return row

    @router.post("/api/automated-production/jobs")
    def create_job(payload: dict, authorization: str | None = Header(default=None)):
        admin_auth(authorization)
        script = payload.get("script")
        if not isinstance(script, str) or not script.strip() or len(script) > 12000:
            raise HTTPException(400, "script must contain 1–12,000 characters")
        scenes = [line.strip() for line in script.splitlines() if line.strip()]
        if not scenes or len(scenes) > 12:
            raise HTTPException(400, "Provide 1–12 non-empty scene/dialogue lines")
        if any(len(line) > 1200 for line in scenes):
            raise HTTPException(400, "Each scene must be 1,200 characters or fewer")
        title = str(payload.get("title") or "ASAI video").strip()[:100]
        description = str(payload.get("description") or "").strip()[:5000]
        language = str(payload.get("language") or "Telugu").strip()[:40]
        bible = str(payload.get("character_bible") or "").strip()[:4000]
        seconds = payload.get("target_seconds", len(scenes) * 4)
        if not isinstance(seconds, int) or seconds < len(scenes) * 3 or seconds > len(scenes) * 15:
            raise HTTPException(400, "target_seconds must allocate 3–15 seconds per scene")
        job_id, now = str(uuid.uuid4()), stamp()
        c = connect()
        c.execute("""INSERT INTO automated_production_jobs
            (id,title,description,language,script,character_bible,target_seconds,status,
             created_at,updated_at,final_path,final_sha256,qa_json,approved_at,
             approval_sha256,uploaded_video_id)
            VALUES(?,?,?,?,?,?,?,'queued',?,?,NULL,NULL,NULL,NULL,NULL,NULL)""",
            (job_id,title,description,language,script,bible,seconds,now,now))
        c.execute("""CREATE TABLE IF NOT EXISTS free_worker_tasks (
            id TEXT PRIMARY KEY, job_id TEXT NOT NULL, scene INTEGER NOT NULL,
            prompt TEXT NOT NULL, status TEXT NOT NULL, worker_id TEXT,
            output_path TEXT, error TEXT, created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL, UNIQUE(job_id, scene))""")
        task_ids = []
        for index, line in enumerate(scenes, 1):
            prompt = (
                f"ASAI {language} scene {index}/{len(scenes)}. Character continuity: "
                f"{bible or 'Maintain the same lead character and wardrobe throughout.'} "
                f"Dialogue/caption: {line}. Portrait 9:16. "
                "Current free CPU renderer displays this prompt as a text-led motion card; "
                "do not imply generated character animation or spoken audio."
            )
            task_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{job_id}:{index}:{prompt}"))
            c.execute("""INSERT INTO free_worker_tasks
                (id,job_id,scene,prompt,status,worker_id,output_path,error,created_at,updated_at)
                VALUES(?,?,?,?,'queued',NULL,NULL,NULL,?,?)""",
                (task_id,job_id,index,prompt,now,now))
            task_ids.append(task_id)
        c.commit()
        c.close()
        return {"job_id":job_id,"status":"queued","scene_count":len(scenes),
                "task_ids":task_ids,"renderer":"self_hosted_cpu_text_cards",
                "audio":"silent","paid_generation":False,
                "next":"Worker polls /api/free-worker/claim; final assembly and QA follow after all scenes complete.",
                "publishing":"disabled_until_explicit_per_video_approval"}

    @router.get("/api/automated-production/jobs/{job_id}")
    def get_job(job_id: str, authorization: str | None = Header(default=None)):
        admin_auth(authorization)
        c = connect()
        job = require_job(c, job_id)
        tasks = c.execute("""SELECT scene,status,worker_id,error,updated_at
            FROM free_worker_tasks WHERE job_id=? ORDER BY scene""", (job_id,)).fetchall()
        c.close()
        states = [dict(x) for x in tasks]
        completed = bool(states) and all(x["status"] == "completed" for x in states)
        failed = any(x["status"] == "failed" for x in states)
        return {"job_id":job_id,"title":job["title"],"status":job["status"],
                "scenes":states,"completed_scenes":sum(x["status"]=="completed" for x in states),
                "scene_count":len(states),"all_scenes_complete":completed,
                "failed":failed,"final_video_ready":bool(job["final_path"]),
                "qa":json.loads(job["qa_json"]) if job["qa_json"] else None,
                "approval_required":True,"uploaded_video_id":job["uploaded_video_id"]}

    @router.post("/api/automated-production/jobs/{job_id}/approve")
    def approve_job(job_id: str, payload: dict, authorization: str | None = Header(default=None)):
        admin_auth(authorization)
        c = connect()
        job = require_job(c, job_id)
        if not job["final_path"] or not Path(job["final_path"]).is_file() or not job["final_sha256"]:
            c.close()
            raise HTTPException(409, "Final video must be assembled and QA-validated first")
        if payload.get("sha256") != job["final_sha256"]:
            c.close()
            raise HTTPException(409, "Approval must reference the exact final video SHA-256")
        approved = stamp()
        c.execute("""UPDATE automated_production_jobs SET status='approved',approved_at=?,
            approval_sha256=?,updated_at=? WHERE id=?""",
            (approved,job["final_sha256"],approved,job_id))
        c.commit()
        c.close()
        return {"status":"approved","approved_at":approved,"sha256":job["final_sha256"],
                "note":"Approval is bound to this exact render. Any replacement requires new approval."}

    return router
