# ASAI–IRISSA Production Engine (MVP)

Free-only workflow: discover and draft content → queue scenes → self-hosted CPU renderer → FFmpeg MP4 validation → preview → explicit per-video approval → YouTube private upload.

## Generation policy
- vidIQ is analytics/SEO research only. It is never called for script, image, voice, clip, or video generation.
- Hosted paid video-generation APIs are hard-disabled in the Gemini integration.
- Manual scene generation and manual clip uploads are retired.
- The included CPU renderer creates portrait, text-led motion cards with Pillow and FFmpeg. It does not create photorealistic characters, lip-sync, or spoken dialogue; its audio track is silent. Do not describe these outputs as AI-generated character videos.
- No paid credits, paid APIs, or external stock assets are used by this renderer.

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
- `POST /api/free-worker/render-script` — split a script into 1–12 queued text-card scenes.
- `POST /api/free-worker/jobs/{job_id}/assemble` — assemble completed scenes and run portrait/audio-stream QA.
- `GET /api/free-worker/jobs/{job_id}/preview` — inspect the assembled MP4.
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


## Self-hosted free CPU worker

Install dependencies from requirements.txt and ensure FFmpeg is installed. Run the worker on a machine you control:

```bash
export IRISSA_API_URL="https://YOUR-IRISSA-HOST"
export FREE_WORKER_TOKEN="YOUR_WORKER_SECRET"
python free_cpu_worker.py
```

Submit scene lines to `/api/free-worker/render-script`; the worker polls the authenticated queue, renders each scene as a 9:16 text card, adds a silent AAC track, and returns an MP4 for server-side ffprobe validation. Then call the assemble endpoint and inspect the preview. Use `python free_cpu_worker.py --once` for a one-task smoke test. Keep tokens in environment variables or a secret manager; never commit them.

The Render free web service does not provide a persistent worker process or durable filesystem guarantee. A worker must be run on an always-on machine you control for unattended operation. Do not claim the production pipeline is live until the capability endpoint reports a configured worker and an end-to-end render test succeeds.

## Release safeguards

- Per-video approval is required after previewing the exact rendered asset.
- Upload remains private by default and checks the authenticated ASAI channel.
- Public visibility, scheduling, playlist edits, and channel settings remain separate approvals.
- Render free-tier storage is ephemeral; treat local jobs/media as temporary until durable storage is configured.
