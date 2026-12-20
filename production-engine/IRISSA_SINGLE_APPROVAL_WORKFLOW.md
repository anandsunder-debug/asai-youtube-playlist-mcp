# IRISSA single-approval production workflow

## Product objective
ASAI's owner should make one creative-direction decision per content item and one release decision per finished video. IRISSA, not the owner, coordinates routine production work.

## Target lifecycle
1. **Discover** — ingest authorized channel/video analytics and trend signals on a schedule. Never infer missing metrics as zero.
2. **Decide** — rank candidate topics using audience fit, recent outliers, retention, subscriber conversion, language and production cost. Keep evidence and confidence with each decision.
3. **Draft** — generate a script, storyboard, title, description, captions and thumbnail brief. Present one concise concept card for approval.
4. **Produce** — after concept approval, run the configured generation provider, narration, scene rendering, captions and assembly automatically. Reuse the approved brief; do not ask for intermediate scene approvals.
5. **Quality gate** — automatically check duration, aspect ratio, audio presence, caption coverage, black frames, render completion and policy/safety rules. Retry bounded transient failures; never silently spend beyond the approved cost ceiling.
6. **Review** — deliver one finished preview with title, caption, cost and QA summary. Owner can approve or reject the exact rendered asset.
7. **Release** — only after per-video release approval, upload privately. Public visibility, scheduling and external channel edits remain separate explicit approvals.
8. **Learn** — ingest post-publication metrics, compare against the content's baseline and cohort, log outcomes, and propose policy changes. Test policy changes in shadow mode; require owner approval before activating them.

## Approval contract
- Approval A: the content concept and its maximum generation-credit/cost ceiling.
- Approval B: the exact finished video for release.
- No approval for intermediate technical steps.
- A changed script invalidates Approval A. A changed render invalidates Approval B.
- The system must display a complete cost estimate before starting any chargeable generation. It must not split a job into surprise charges or exceed the approved ceiling.
- Rejection records a reason and returns the item to the decision queue; it does not publish.

## Autonomy and safety boundaries
- No public publishing, scheduling, deletion, playlist changes, metadata edits, or channel-setting changes without item-specific owner approval.
- Never request credentials in chat. Use provider OAuth and secret storage on the hosting platform.
- Use least-privilege OAuth scopes; analytics-read and upload permissions are distinct.
- Every event/action records actor, timestamp, input evidence, policy version, cost estimate/actual cost, result and approval reference.
- Idempotency keys prevent duplicate jobs, uploads and charges.
- Apply bounded retries, rate limits, timeouts, spend ceilings and a kill switch.
- Do not let generated content modify production code, credentials, policies or its own deployment.
- Self-improvement is limited to measured recommendations, offline/shadow evaluation and owner-approved policy releases.

## Implementation status (verified from current repository)
- Present: FastAPI job API, manual scene upload, FFmpeg assembly, preview, per-video approval and private YouTube upload.
- Present but not integrated into the app: SQLite metric snapshot/event/action-log policy core.
- Not yet implemented: scheduled analytics ingestion, automated topic ranking, generation-provider adapter, automated narration/render/QA, approval notifications, cost ledger, durable job storage, public release approval.
- Current engine stores jobs/media in local SQLite/files. Render service is on the free plan with no confirmed persistent disk; data can be lost on restart/redeploy.
- Current YouTube OAuth code checks channel identity and uploads privately. Verify configured scopes and secrets in Render; do not expose secret values.

## Delivery sequence
1. Establish durable, free-tier-compatible job/event storage and an append-only audit trail; explicitly handle ephemeral storage limitations.
2. Add an analytics adapter with read-only scope and scheduled ingestion. Keep vidIQ calls within an explicitly approved credit budget.
3. Add a provider-neutral generation adapter with quote-before-charge, idempotency and a hard per-item ceiling.
4. Add automated render QA and a single owner review card.
5. Add private-upload release gate and post-release analytics feedback.
6. Add shadow-mode policy evaluation and an owner-approved policy promotion mechanism.

## Acceptance criteria
- The owner receives at most two decision requests per content item: concept/cost and final release.
- No paid generation begins before the complete cost is shown and accepted.
- No item can become public without its own release approval.
- Duplicate retries cannot create duplicate uploads or chargeable jobs.
- All metric decisions are reproducible from stored evidence and policy version.
- Existing ASAI playlist and IRISSA resilience services are not modified by this project.
