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
