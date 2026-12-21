# Gemini script-to-video pipeline (IRISSA)

## Goal
Turn an approved script into scene prompts and Gemini-generated MP4 clips, then reuse the existing FFmpeg assembly, QA, review and private-upload lifecycle. Gemini is the only configured video provider; there is no silent fallback.

## Current state
The production engine currently accepts manually generated clips, assembles them with FFmpeg, requires per-video approval, and uploads privately. It does not invoke Gemini. Render is currently on its free plan; no Gemini API secret or durable media store has been verified.

## Target lifecycle
1. Create a job with title, description, full script, language, duration target, portrait aspect ratio, character bible and reference-image manifest.
2. Compile the script into a structured scene plan: scene number, duration, spoken dialogue, visual action, camera, location, continuity notes, negative prompt and reference image IDs.
3. Run deterministic validation: total duration, per-scene limits, script/dialogue coverage, prohibited content, prompt size, portrait format and asset presence.
4. Return a cost quote before any provider call. Quote must include model, clip count, requested seconds/resolution, price source/version, estimated amount, maximum amount, currency and expiry. If the provider cannot return a reliable quote, block generation.
5. Require explicit concept-and-cost approval for that exact script hash, scene-plan hash, model, settings and maximum spend. Any change invalidates approval.
6. Submit scenes sequentially with idempotency keys. Persist provider operation IDs before polling. Use bounded polling, retry only transient errors, and never retry ambiguous submissions automatically.
7. Extract MP4 outputs, verify MIME/container, duration, resolution, audio stream, file size and checksum. Store each scene with provider metadata and cost record.
8. Assemble scenes in order; run QA for black/silent frames, audio clipping, missing dialogue/captions, scene gaps, aspect ratio and total duration.
9. Present one final preview with QA and actual cost. A second, separate approval is required for release.
10. Upload privately only after release approval. Public visibility and scheduling remain separate, explicit actions.
11. Record metrics and outcomes; only propose policy changes in shadow mode. Never let generated content edit code, credentials, budgets or policies.

## Gemini integration contract
- Provider: Gemini Interactions API, API version `v1beta`.
- Default model: `gemini-omni-1.2-flash`, configurable only by an operator.
- Input: one scene prompt plus approved reference images; target 9:16, 720p, short scene duration.
- Output: MP4 video data; validate the actual response schema and fail closed on unknown content blocks.
- Credential: `GEMINI_API_KEY` in Render secret storage only. Never accept API keys in request bodies or logs.
- API calls are chargeable and availability/quota are project-specific. A free quota is not assumed.
- No paid fallback (Veo, vidIQ, other vendors) and no provider switching without owner approval.

## Required controls
- `GEMINI_VIDEO_ENABLED=false` by default.
- `GEMINI_VIDEO_MODEL=gemini-omni-1.2-flash`.
- `GEMINI_VIDEO_MAX_COST_USD` hard per-job ceiling, plus a daily/monthly spend ceiling.
- `GEMINI_VIDEO_PRICE_PER_SECOND_USD` must be populated from current official pricing before enabling. If absent or stale, quote returns blocked.
- Approval binds to exact script and settings hashes, model and ceiling.
- SQLite transaction/unique constraints for idempotency; provider request ID stored before polling.
- Per-job and per-channel concurrency limits; exponential backoff only for safe transient polling; hard timeouts.
- Redact API key, reference image bytes and generated media from logs.
- Circuit breaker for 401/403/429/5xx and explicit operator kill switch.
- No auto-publish. Existing private upload gate remains separate.
- Audit records include actor, timestamp, hashes, model, estimate, actual usage/cost, operation ID, retries, output checksum and approvals.

## Free-tier and deployment constraints
The existing Render service is free-tier and has no confirmed persistent disk. Generated MP4s, SQLite jobs and audit history must not be considered durable across restarts. Do not enable automatic generation until storage durability and a budget source are configured. Do not create paid infrastructure or attach billing automatically.

## Implementation plan
- Stage A (safe): script schema, scene compiler, validation, hash-bound quote/approval, audit schema, provider interface and tests; Gemini disabled by default.
- Stage B: Gemini Interactions adapter and output parser; integration tests with mocked responses only.
- Stage C: configure a secret and a verified current price ceiling, then run one owner-approved low-cost test.
- Stage D: enable production jobs after storage, rate limits, observability and recovery tests pass.

## Acceptance tests
- No API call when disabled, key missing, price missing/stale, quote expired, budget exceeded or approval hash mismatch.
- Repeated submit with same idempotency key cannot create a second chargeable operation.
- A timeout after submission becomes `submission_unknown`; never resubmit until reconciled.
- Unknown response schema, missing video bytes, invalid MP4 or incomplete scene set fails the job closed.
- Changing script, prompt, reference images, model, duration or output settings invalidates concept approval.
- Reassembly or media changes invalidate release approval.
- Public upload cannot occur through this pipeline.
