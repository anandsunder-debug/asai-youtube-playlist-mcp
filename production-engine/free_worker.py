"""Free-only worker gateway.

This gateway never calls hosted paid generation APIs. A self-hosted worker with
its own open-source model can poll for tasks and return rendered MP4 scenes.
"""
import json, os, sqlite3, uuid, shutil, subprocess, hashlib
from pathlib import Path
from datetime import datetime, timezone
from fastapi import APIRouter, Header, HTTPException, UploadFile, File, Form

def router_factory(admin_auth, db_path, media_dir):
    router = APIRouter()
    worker_token = os.getenv("FREE_WORKER_TOKEN", "")

    def connect():
        c = sqlite3.connect(db_path)
        c.row_factory = sqlite3.Row
        c.execute("""CREATE TABLE IF NOT EXISTS free_worker_tasks (
            id TEXT PRIMARY KEY, job_id TEXT NOT NULL, scene INTEGER NOT NULL,
            prompt TEXT NOT NULL, status TEXT NOT NULL, worker_id TEXT,
            output_path TEXT, error TEXT, created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL, UNIQUE(job_id, scene))""")
        c.commit()
        return c

    def worker_auth(value):
        if not worker_token or not value or not value.startswith("Bearer ") or value[7:] != worker_token:
            raise HTTPException(401, "Free worker authentication failed")

    @router.get("/api/free-worker/capability")
    def capability():
        return {
            "mode": "self_hosted_open_source_only",
            "paid_generation_enabled": False,
            "worker_configured": bool(worker_token),
            "worker_runtime": "external GPU worker required",
            "queue": "available" if worker_token else "disabled_until_FREE_WORKER_TOKEN_is_configured",
            "note": "No video is generated on the Render web service."
        }

    @router.post("/api/free-worker/tasks")
    def enqueue(payload: dict, authorization: str | None = Header(default=None)):
        admin_auth(authorization)
        job_id = str(payload.get("job_id") or "").strip()
        scenes = payload.get("scenes")
        if not job_id or not isinstance(scenes, list) or not scenes or len(scenes) > 12:
            raise HTTPException(400, "job_id and 1–12 scenes are required")
        c = connect()
        created = []
        stamp = datetime.now(timezone.utc).isoformat()
        for scene in scenes:
            number = scene.get("scene") if isinstance(scene, dict) else None
            prompt = scene.get("prompt") if isinstance(scene, dict) else None
            if not isinstance(number, int) or number < 1 or number > 12 or not isinstance(prompt, str) or not prompt.strip():
                c.close()
                raise HTTPException(400, "Each scene needs an integer scene number and non-empty prompt")
            task_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{job_id}:{number}:{prompt}"))
            c.execute("""INSERT OR IGNORE INTO free_worker_tasks
                (id,job_id,scene,prompt,status,worker_id,output_path,error,created_at,updated_at)
                VALUES(?,?,?,?, 'queued',NULL,NULL,NULL,?,?)""",
                (task_id, job_id, number, prompt.strip(), stamp, stamp))
            created.append(task_id)
        c.commit()
        queued = c.execute("SELECT COUNT(*) FROM free_worker_tasks WHERE job_id=? AND status!='completed'", (job_id,)).fetchone()[0]
        c.close()
        return {"job_id": job_id, "tasks": created, "pending": queued, "mode": "self_hosted_open_source_only"}

    @router.post("/api/free-worker/render-script")
    def render_script(payload: dict, authorization: str | None = Header(default=None)):
        """Turn approved script lines into queued free CPU-renderer scene cards."""
        admin_auth(authorization)
        lines = payload.get("scenes")
        if lines is None and isinstance(payload.get("script"), str):
            lines = [line.strip() for line in payload["script"].splitlines() if line.strip()]
        if not isinstance(lines, list) or not lines or len(lines) > 12:
            raise HTTPException(400, "Provide 1–12 scene lines in scenes or script")
        if any(not isinstance(line, str) or not line.strip() or len(line) > 1200 for line in lines):
            raise HTTPException(400, "Each scene must be non-empty text up to 1,200 characters")
        job_id = str(payload.get("job_id") or uuid.uuid4())
        scenes = [{"scene": i + 1, "prompt": line.strip()} for i, line in enumerate(lines)]
        c = connect()
        stamp = datetime.now(timezone.utc).isoformat()
        task_ids = []
        for scene in scenes:
            task_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{job_id}:{scene['scene']}:{scene['prompt']}"))
            c.execute("""INSERT OR IGNORE INTO free_worker_tasks
                (id,job_id,scene,prompt,status,worker_id,output_path,error,created_at,updated_at)
                VALUES(?,?,?,?, 'queued',NULL,NULL,NULL,?,?)""",
                (task_id, job_id, scene["scene"], scene["prompt"], stamp, stamp))
            task_ids.append(task_id)
        c.commit()
        pending = c.execute("SELECT COUNT(*) FROM free_worker_tasks WHERE job_id=? AND status!='completed'", (job_id,)).fetchone()[0]
        c.close()
        return {"job_id": job_id, "tasks": task_ids, "pending": pending,
                "renderer": "self_hosted_cpu_text_cards", "paid_generation": False,
                "audio": "silent", "note": "This produces text-led cards, not character animation or spoken dialogue."}

    @router.post("/api/free-worker/claim")
    def claim(payload: dict, authorization: str | None = Header(default=None)):
        worker_auth(authorization)
        worker_id = str(payload.get("worker_id") or "local-worker")[:100]
        c = connect()
        row = c.execute("SELECT * FROM free_worker_tasks WHERE status='queued' ORDER BY created_at,scene LIMIT 1").fetchone()
        if not row:
            c.close()
            return {"task": None, "queue_empty": True}
        stamp = datetime.now(timezone.utc).isoformat()
        changed = c.execute("UPDATE free_worker_tasks SET status='running',worker_id=?,updated_at=? WHERE id=? AND status='queued'",
                            (worker_id, stamp, row["id"])).rowcount
        c.commit()
        result = dict(row) if changed else None
        c.close()
        if result:
            result.update({"status": "running", "worker_id": worker_id})
        return {"task": result, "queue_empty": False}

    @router.post("/api/free-worker/tasks/{task_id}/complete")
    async def complete(task_id: str, file: UploadFile = File(...),
                       authorization: str | None = Header(default=None)):
        worker_auth(authorization)
        if file.content_type not in ("video/mp4", "application/octet-stream"):
            raise HTTPException(400, "Worker must return an MP4")
        c = connect()
        row = c.execute("SELECT * FROM free_worker_tasks WHERE id=?", (task_id,)).fetchone()
        if not row:
            c.close()
            raise HTTPException(404, "Task not found")
        if row["status"] != "running":
            c.close()
            raise HTTPException(409, "Task is not leased to a worker")
        data = await file.read()
        if len(data) < 12 or len(data) > 300 * 1024 * 1024 or data[4:8] != b"ftyp":
            c.close()
            raise HTTPException(400, "Invalid MP4 or file exceeds 300 MB")
        folder = Path(media_dir).resolve() / "free-worker" / row["job_id"]
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"scene_{row['scene']:02d}.mp4"
        path.write_bytes(data)
        if not shutil.which("ffprobe"):
            path.unlink(missing_ok=True)
            c.close()
            raise HTTPException(503, "ffprobe is unavailable")
        probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
            "format=duration:stream=codec_type,width,height", "-of", "json", str(path)],
            capture_output=True, text=True, timeout=45)
        try:
            meta = json.loads(probe.stdout)
            video = next(x for x in meta["streams"] if x["codec_type"] == "video")
            duration = float(meta["format"]["duration"])
            if duration <= 0 or video["height"] <= video["width"]:
                raise ValueError("Output must be a non-empty portrait video")
        except Exception as exc:
            path.unlink(missing_ok=True)
            c.close()
            raise HTTPException(422, f"Worker output QA failed: {exc}")
        stamp = datetime.now(timezone.utc).isoformat()
        c.execute("UPDATE free_worker_tasks SET status='completed',output_path=?,updated_at=? WHERE id=?",
                  (str(path), stamp, task_id))
        c.commit()
        remaining = c.execute("SELECT COUNT(*) FROM free_worker_tasks WHERE job_id=? AND status!='completed'",
                              (row["job_id"],)).fetchone()[0]
        auto_assembly = None
        is_automated = c.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='automated_production_jobs'"
        ).fetchone() and c.execute(
            "SELECT 1 FROM automated_production_jobs WHERE id=?", (row["job_id"],)
        ).fetchone()
        if remaining == 0 and is_automated:
            # The final worker completion automatically triggers ordered assembly + QA.
            ordered = c.execute("SELECT scene,output_path FROM free_worker_tasks WHERE job_id=? ORDER BY scene",
                                (row["job_id"],)).fetchall()
            expected = list(range(1, len(ordered) + 1))
            if [item["scene"] for item in ordered] != expected:
                c.close()
                raise HTTPException(409, "Scene sequence is incomplete; automatic assembly stopped")
            folder = Path(media_dir).resolve() / "free-worker" / row["job_id"]
            listing = folder / "concat.txt"
            listing.write_text("\n".join("file '" + Path(item["output_path"]).name + "'" for item in ordered),
                               encoding="utf-8")
            output = folder / "final.mp4"
            assembled = subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
                                         "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                                         "-c:a", "aac", "-movflags", "+faststart", str(output)],
                                        capture_output=True, text=True, timeout=600)
            if assembled.returncode:
                c.close()
                raise HTTPException(422, "Automatic FFmpeg assembly failed: " + assembled.stderr[-500:])
            final_probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                "format=duration:stream=codec_type,width,height", "-of", "json", str(output)],
                capture_output=True, text=True, timeout=45)
            try:
                final_meta = json.loads(final_probe.stdout)
                final_video = next(x for x in final_meta["streams"] if x["codec_type"] == "video")
                final_duration = float(final_meta["format"]["duration"])
                has_audio = any(x["codec_type"] == "audio" for x in final_meta["streams"])
                if final_duration <= 0 or final_video["width"] != 1080 or final_video["height"] != 1920 or not has_audio:
                    raise ValueError("Expected 1080x1920 portrait video with audio stream and positive duration")
                digest = hashlib.sha256(output.read_bytes()).hexdigest()
                qa = {"passed": True, "duration_seconds": final_duration, "width": final_video["width"],
                      "height": final_video["height"], "audio_stream": has_audio,
                      "sha256": digest, "scene_count": len(ordered), "renderer": "self_hosted_cpu_text_cards",
                      "audio_content": "silent"}
                c.execute("""UPDATE automated_production_jobs SET status='ready_for_review',
                    final_path=?,final_sha256=?,qa_json=?,updated_at=? WHERE id=?""",
                    (str(output), digest, json.dumps(qa), stamp, row["job_id"]))
                auto_assembly = {"status": "assembled", **qa}
            except Exception as exc:
                output.unlink(missing_ok=True)
                c.close()
                raise HTTPException(422, "Automatic final QA failed: " + str(exc))
        c.commit()
        c.close()
        return {"task_id": task_id, "status": "completed", "duration_seconds": duration,
                "width": video["width"], "height": video["height"], "pending": remaining,
                "automatic_assembly": auto_assembly}

    @router.get("/api/free-worker/jobs/{job_id}")
    def job_status(job_id: str, authorization: str | None = Header(default=None)):
        admin_auth(authorization)
        c = connect()
        rows = c.execute("SELECT scene,status,worker_id,error,updated_at FROM free_worker_tasks WHERE job_id=? ORDER BY scene",
                         (job_id,)).fetchall()
        c.close()
        return {"job_id": job_id, "scenes": [dict(x) for x in rows],
                "complete": bool(rows) and all(x["status"] == "completed" for x in rows)}

    @router.post("/api/free-worker/jobs/{job_id}/assemble")
    def assemble_job(job_id: str, authorization: str | None = Header(default=None)):
        admin_auth(authorization)
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            raise HTTPException(503, "FFmpeg and ffprobe are required")
        c = connect()
        rows = c.execute("SELECT scene,status,output_path FROM free_worker_tasks WHERE job_id=? ORDER BY scene", (job_id,)).fetchall()
        if not rows or any(row["status"] != "completed" or not row["output_path"] for row in rows):
            c.close()
            raise HTTPException(409, "All scenes must be rendered and validated before assembly")
        if [row["scene"] for row in rows] != list(range(1, len(rows) + 1)):
            c.close()
            raise HTTPException(409, "Scene sequence must be continuous from 1")
        folder = Path(media_dir).resolve() / "free-worker" / job_id
        listing = folder / "concat.txt"
        listing.write_text("\n".join("file '" + Path(row["output_path"]).name + "'" for row in rows), encoding="utf-8")
        output = folder / "final.mp4"
        proc = subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
                               "-c:v", "libx264", "-c:a", "aac", "-movflags", "+faststart", str(output)],
                              capture_output=True, text=True, timeout=300)
        if proc.returncode:
            c.close()
            raise HTTPException(422, "FFmpeg assembly failed: " + proc.stderr[-500:])
        probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height",
                                "-of", "json", str(output)], capture_output=True, text=True, timeout=45)
        try:
            meta = json.loads(probe.stdout)
            video = next(item for item in meta["streams"] if item["codec_type"] == "video")
            duration = float(meta["format"]["duration"])
            if duration <= 0 or video["height"] <= video["width"]:
                raise ValueError("Output must be a non-empty portrait video")
            if not any(item["codec_type"] == "audio" for item in meta["streams"]):
                raise ValueError("Silent AAC track is missing")
        except Exception as exc:
            output.unlink(missing_ok=True)
            c.close()
            raise HTTPException(422, "Final render QA failed: " + str(exc))
        c.close()
        return {"job_id": job_id, "status": "assembled", "scene_count": len(rows),
                "duration_seconds": duration, "width": video["width"], "height": video["height"],
                "audio": "silent", "renderer": "self_hosted_cpu_text_cards",
                "preview_url": f"/api/free-worker/jobs/{job_id}/preview",
                "release_approval_required": True}

    @router.get("/api/free-worker/jobs/{job_id}/preview")
    def preview_job(job_id: str, authorization: str | None = Header(default=None)):
        admin_auth(authorization)
        path = Path(media_dir).resolve() / "free-worker" / job_id / "final.mp4"
        if not path.exists():
            raise HTTPException(404, "Assembled render not found")
        from fastapi.responses import FileResponse
        return FileResponse(path, media_type="video/mp4", filename="ASAI-free-render.mp4")

    return router
