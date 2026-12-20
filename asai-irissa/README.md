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
