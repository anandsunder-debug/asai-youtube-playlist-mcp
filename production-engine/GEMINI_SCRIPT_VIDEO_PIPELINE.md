# Gemini script-to-video pipeline (IRISSA)

## Implemented on the feature branch
- Script-to-scene compiler (paragraph boundaries become scene boundaries; each scene is 3–15 seconds).
- Hash-bound script/scene plan, cost quote and owner approval.
- Gemini Omni 1.2 Flash Vertex AI Interactions API adapter using Google Application Default Credentials.
- Generation disabled by default; no provider call when disabled.
- Sequential scene submission, persisted idempotency keys, and `submission_unknown` fail-closed handling.
- Polling, inline MP4 extraction, basic MP4 signature check, scene download, FFmpeg assembly, ffprobe portrait/duration QA and preview.
- SQLite audit events for compilation, quote, approval, submissions, polling and assembly.
- Unit tests for deterministic script compilation.
- Docker image copies the new module; requirements include requests.

## API workflow
All endpoints require `Authorization: Bearer ENGINE_ADMIN_TOKEN`.

1. `POST /api/gemini/jobs` JSON: `{title, script, language, character_bible, target_seconds}`.
2. Inspect the returned scene plan and hashes.
3. `POST /api/gemini/jobs/{id}/quote`.
4. Owner reviews exact quote and explicitly approves using `POST /api/gemini/jobs/{id}/approve` with `{approval_hash, max_cost_usd}`.
5. `POST /api/gemini/jobs/{id}/generate` submits scenes sequentially.
6. `POST /api/gemini/jobs/{id}/poll` checks provider operation status and stores completed inline MP4s.
7. `GET /api/gemini/jobs/{id}` inspects job state.
8. `POST /api/gemini/jobs/{id}/assemble` runs FFmpeg and ffprobe QA.
9. `GET /api/gemini/jobs/{id}/preview` streams the assembled preview; individual clips use `GET /api/gemini/jobs/{id}/scenes/{scene}/download`.

## Render environment prerequisites
- `ENGINE_ADMIN_TOKEN` (already present on the current service).
- `GEMINI_VIDEO_ENABLED=false` (must remain false until owner explicitly authorizes paid generation).
- `GEMINI_VERTEX_PROJECT_ID` and Google Cloud Application Default Credentials with Vertex AI permissions. Do not paste service-account keys into chat or commit them.
- `GEMINI_VIDEO_MODEL=gemini-omni-1.2-flash`.
- `GEMINI_VIDEO_PRICE_PER_SECOND_USD` and `GEMINI_VIDEO_MAX_COST_USD`, set only after checking current official pricing and the owner's approved spend ceiling.
- Durable persistent storage for SQLite and MP4 assets. The existing Render free service has no confirmed persistent disk; local files can be lost on restart/redeploy.

## Cost and safety
- Google currently documents Gemini Omni 1.2 Flash at about USD 0.07 per second for 720p video. A 15-second scene is approximately USD 1.05 before other applicable charges. This is not a free-tier workflow.
- Price is operator-configured and quote is blocked if either price or ceiling is absent. Recheck official pricing before setting it.
- No paid fallback, no silent provider switching, and no generation while disabled.
- Approval is tied to exact script/scene hashes, model, settings, quote expiry and maximum spend.
- A timeout or ambiguous submission is marked `submission_unknown`; it must be reconciled before any retry.
- No public publishing or automatic YouTube upload is exposed by these new endpoints. Existing separate private-upload flow remains isolated.
- This is a feature-branch implementation, not yet merged or deployed. Run tests and staging checks before production rollout.

## Known limitations before production
- Scene compiler uses paragraph breaks as scene boundaries; add explicit scene breaks in scripts.
- Inline video payloads can be large; use durable object storage/GCS delivery for larger jobs.
- Current QA checks MP4 signature and final portrait/duration metadata, not full visual quality, dialogue transcription, black-frame detection or audio quality.
- Usage-based actual billing reconciliation, daily/monthly budgets, concurrency control, automated retry policy, notifications and a formal release-approval endpoint remain to be completed.
- SQLite audit is append-only by application convention but not tamper-proof.
- Persistent storage and authenticated Google Cloud workload identity must be configured and tested before enabling generation.
