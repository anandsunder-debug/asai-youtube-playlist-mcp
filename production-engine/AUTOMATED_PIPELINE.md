# ASAI–IRISSA automated production pipeline

## What this branch automates

1. An authenticated operator submits a script, title, description, language, target duration and character-continuity notes.
2. The API creates a job record and one queue task per scene.
3. A self-hosted worker polls the queue over outbound HTTPS and renders each scene.
4. The final worker completion automatically concatenates scenes in order, runs ffprobe checks and records the final SHA-256 plus QA report.
5. The job moves to `ready_for_review`. An operator previews the exact asset and approves that exact SHA-256.
6. Publishing remains a separate operation and is not triggered by this pipeline.

## Endpoints

- `POST /api/automated-production/jobs`
- `GET /api/automated-production/jobs/{job_id}`
- `POST /api/automated-production/jobs/{job_id}/approve` with `{"sha256":"<exact QA SHA-256>"}`
- `POST /api/free-worker/claim` (worker token)
- `POST /api/free-worker/tasks/{task_id}/complete` (worker token; MP4 multipart upload)
- `GET /api/free-worker/jobs/{job_id}/preview` (admin token)

## Example job request

```json
{
  "title": "Mallanna & Friends — Production Down",
  "description": "ASAI Telugu comedy short.",
  "language": "Telugu",
  "target_seconds": 24,
  "character_bible": "Mallanna: expressive Telangana office employee; same outfit and face across scenes.",
  "script": "అరే బాస్! ప్రొడక్షన్ డౌన్ అయిందంట!\nవెంటనే ఫిక్స్ చెయ్యి మల్లన్న!\nఫిక్స్ చేస్తా సార్… కానీ బిర్యానీ అడ్వాన్స్ కావాలి!\nముందు సర్వర్ రికవర్ చెయ్యి!\nబిర్యానీ లేకపోతే నా మైండ్‌కే సర్వర్ ఎర్రర్ వస్తది!\nనాకు కూడా సార్… బిర్యానీ బడ్జెట్ కోసమే కదా!"
}
```

## Required deployment configuration

- Deploy the `production-engine` directory using the Dockerfile (it installs FFmpeg and Noto fonts).
- Configure `ENGINE_ADMIN_TOKEN` and `FREE_WORKER_TOKEN` as independent long random secrets.
- Configure persistent storage for `DATA_DIR` and media files. SQLite and MP4 files on ephemeral web-service disks are not production durable.
- Run one or more self-hosted workers with outbound HTTPS access, Python dependencies, FFmpeg and adequate CPU/RAM. Set `IRISSA_API_URL`, `FREE_WORKER_TOKEN`, `IRISSA_WORKER_ID`, and `IRISSA_POLL_SECONDS`.
- Back up the database and media store; rotate worker credentials if compromised.
- Monitor worker heartbeat, queue age, failed jobs, disk space, render duration, HTTP 5xx and QA failures.

## Explicit capability boundary

The bundled `free_cpu_worker.py` is a Pillow/FFmpeg text-card renderer. It creates silent text-led motion cards with a silent AAC stream. It does **not** create animated Mallanna characters, Telugu speech, lip-sync, generated scenes or music. The orchestration automates queueing, rendering, assembly, technical QA and approval binding, but does not provide a free generative-video model.

A production character-animation adapter must be separately selected, installed and load-tested on suitable hardware. Gemini consumer free access is not an API entitlement and this service does not automate a user's Gemini UI. No paid API/provider is enabled by this branch.

## Release controls

- This branch does not deploy itself.
- No YouTube OAuth or publishing is invoked by the new automated endpoints.
- Approval is bound to the final asset SHA-256. Re-rendering changes the hash and requires new approval.
- Public publishing, scheduling, playlist changes and channel-setting changes remain outside this pipeline and require separate explicit authorization.
- Run tests, a full staging worker render, storage restore test and security review before production use.
