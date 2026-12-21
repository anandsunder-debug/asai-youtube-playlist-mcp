# ASAI–IRISSA Growth Autopilot v1

This module adds a deterministic, read-only decision layer to the existing YouTube Analytics adapter.

## Four golden signals
- **Discovery:** views, impressions/CTR and unique viewers when available.
- **Engagement:** watch minutes, average view duration and average percentage viewed when available.
- **Conversion:** subscribers gained/lost, net subscriber change and subscribers gained per 1,000 views.
- **Loyalty:** returning viewers when the source report provides the metric.

## Specialist agents
Discovery, retention, conversion, subscriber-health and loyalty agents emit evidence-linked findings and prioritized recommendations. Recommendations are drafts; the module has no YouTube write capability.

## Data contract
Call `analyze_growth(fetch_channel_reports(...))`. It consumes the existing adapter's `daily_headers`, `daily_rows`, `traffic_headers` and `traffic_rows` fields. Optional metrics are only evaluated when present. Missing values remain null/unavailable.

## Important measurement boundaries
- Subscriber losses are not viewer churn. This module reports absolute subscriber losses and net subscriber change; it does not calculate a subscriber churn rate without a valid subscriber-base denominator.
- Aggregate channel reports do not establish video-level causality.
- CTR and returning-viewer findings require those fields to be explicitly supplied by the upstream report.
- Heuristic thresholds are triage triggers, not universal YouTube benchmarks.

## Safety
No publishing, metadata edits, playlist changes, scheduling, deletion, spend or self-deployment. All recommendations require owner review.
