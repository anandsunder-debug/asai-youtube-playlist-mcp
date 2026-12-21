# ASAI–IRISSA Production Engine (MVP)

Mobile-first workflow: create job → upload Gemini-generated scene clips → validate ordered scenes → FFmpeg assembly → preview → explicit per-video approval → YouTube private upload.

## Important generation boundary
The current workflow does **not** remotely control the Gemini Android app. Gemini clip generation remains a manual mobile step until an authorized, supported video-generation API/provider is configured. This engine automates the workflow after clips are exported and uploaded.

## Deploy
Deploy this repository as a separate Render Web Service:
- Root directory: `production-engine`
- Build: `pip install -r requirements.txt`
- Start: `uvicorn app:app --host 0.0.0.0 --port $PORT`
- Runtime needs FFmpeg installed. Add an apt build step / Docker image with FFmpeg before enabling assembly.
- Use a persistent disk mounted at `/opt/render/project/src/production-engine/data`; set `DATA_DIR` to that path. Without persistent storage, jobs and media may be lost on restart/redeploy.
- Set a long random `ENGINE_ADMIN_TOKEN` in Render secrets.
- YouTube OAuth must be authorized by the channel owner with `youtube.upload` scope. Configure the OAuth client, refresh token, and expected channel ID only in Render environment variables.

## Safety
- Per-video approval is required after assembly and before upload.
- Any changed/replaced clip resets approval.
- Uploads are private by default; public visibility/scheduling is not implemented.
- Channel ID is checked before upload.
- No automatic public publishing, scheduling, playlist changes, or metadata edits.
- Treat this MVP as a workflow engine, not a finished hardened production system. Add durable object storage, audit log, malware scanning, rate limits, CSRF protection, and operational monitoring before broad use.


## Free-only self-hosted video worker gateway

The engine now exposes a provider-neutral worker queue. It does not call Vertex AI,
Gemini paid APIs, or any hosted paid generation service.

Configure `FREE_WORKER_TOKEN` as a long random secret in the Render service. Keep
`GEMINI_VIDEO_ENABLED=false`. The gateway endpoints are:

- `GET /api/free-worker/capability` — reports whether a worker token is configured.
- `POST /api/free-worker/tasks` — admin-authenticated enqueue of scene prompts for a job.
- `POST /api/free-worker/claim` — worker-authenticated lease of the next scene task.
- `POST /api/free-worker/tasks/{task_id}/complete` — worker returns a portrait MP4; ffprobe validates it.
- `GET /api/free-worker/jobs/{job_id}` — admin-authenticated task status.

The worker initiates outbound HTTPS polling; no inbound port or tunnel to a home
computer is required. It must be run on a machine with a compatible open-source
video model and adequate GPU/VRAM. The gateway is only the queue and validation
boundary; it does not itself generate video. A worker implementation must be
installed and tested before unattended production can be enabled.

Render's free web-service filesystem is ephemeral. Do not treat local MP4 outputs
or SQLite records on that service as durable storage. Do not enable public
publishing or any paid provider as a fallback.
