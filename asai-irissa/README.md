# ASAI–IRISSA Resilience Engine

Streamlit prototype for channel-pillar concentration, traffic mix, graph structure and stress testing.

## Render configuration
- Root directory: `asai-irissa`
- Runtime: Python
- Build command: `pip install -r requirements.txt`
- Start command: `streamlit run app.py --server.address 0.0.0.0 --server.port $PORT`

## CSV schema
Required: `video_id`, `pillar`, `views`.
Recommended: `title`, `watch_time_minutes`, `subscribers_gained`, `traffic_source`, `date`, `returning_viewers`.

For Jacobian estimation, supply daily aggregated rows for at least 16 dates. Do not mix daily totals with lifetime video totals. Demo figures are illustrative. The app does not connect to YouTube automatically and does not claim a validated IRISSA score.


## Agentic YouTube Analytics connection (read-only)

The Control Room includes an Analytics Agent that can retrieve channel-owner daily metrics and traffic-source reports from YouTube Analytics API v2. It is read-only and never publishes videos, edits playlists or changes channel settings.

Configure these as **private environment variables on the separate ASAI–IRISSA Render service** (not in GitHub and never in chat):

- `GOOGLE_CLIENT_ID`
- `GOOGLE_CLIENT_SECRET`
- `GOOGLE_REFRESH_TOKEN`

The refresh token must be authorized by the channel owner with the OAuth scope `https://www.googleapis.com/auth/yt-analytics.readonly`. Existing playlist-management refresh tokens may not include this scope; if the agent reports 403/insufficient permissions, complete a new owner-consent flow that includes the Analytics read-only scope and update the Render environment variable. Redeploy after changing environment variables.

In the Control room tab, select **Run Analytics Agent · retrieve last 90 days**. The agent reports observed daily views, watch time, subscriber gains/losses and traffic-source distribution. Derived comparisons are labeled as agent findings; missing values are not imputed. The raw report and retrieval result are recorded in the local audit ledger.

This service currently uses local SQLite and session storage. For durable production audit history and multi-user concurrency, attach a persistent Render disk or move the ledger to managed PostgreSQL before relying on it as a compliance record.


## IRISSA Evolution Engine

The Control Room includes a bounded self-improvement workbench. It analyzes incident and audit history, proposes policy/workflow improvements when minimum evidence thresholds are met, and validates candidates against safety invariants in shadow mode.

Current capabilities:
- Learn from event dispositions and audit-operation patterns.
- Generate versioned evolution proposals with evidence and limitations.
- Run deterministic sandbox safety checks.
- Record owner approval for a separate engineering implementation review.
- Preserve an audit trail of proposal, validation and approval.

Current limitations and safety boundaries:
- It does not rewrite its own source code, train or deploy a model, change active metric thresholds, or promote a candidate automatically.
- Event dismissal is not assumed to mean a false positive; correlation is not causation.
- Safety validation does not establish statistical efficacy or business benefit.
- Any code or active-policy change must be implemented as a reviewed change set, tested in CI/staging, explicitly approved, deployed with canary/rollback controls, and evaluated against post-deployment outcomes.
- SQLite remains local to the service filesystem unless persistent storage is configured.


## Autonomous Channel Organism (v1)

A separate Streamlit page is available at **Channel Organism** in the Streamlit multipage navigation. It implements a bounded operating loop:

1. **Sense:** retrieve the last 90 days of channel-owner analytics through the existing read-only OAuth adapter.
2. **Diagnose:** evaluate discovery, retention, subscriber conversion and loyalty; compare recent and earlier halves of the reporting window.
3. **Prioritize:** generate an evidence-linked action queue with severity and explicit unknowns.
4. **Learn:** accept owner feedback (helpful / neutral / not helpful). After at least five feedback records for an agent, internal prioritization weight can adapt within 0.90–1.10.
5. **Repeat:** subsequent sensing cycles use the updated prioritization weights.

The organism does not rewrite its code, tune metric thresholds, publish content, edit metadata, modify playlists, or change channel settings. External actions remain owner-approved. The first version is an observe-and-recommend organism, not an unsupervised publisher.

Set `IRISSA_DB_PATH` to a durable SQLite location. On Render, attach a persistent disk and point this variable to its mount path before relying on cycle history and feedback as long-term memory. Without a persistent disk, local filesystem data may be lost on redeploy/restart.
