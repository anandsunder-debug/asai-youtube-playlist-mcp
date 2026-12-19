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
