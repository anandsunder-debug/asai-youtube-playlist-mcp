# ASAI–IRISSA Evolution Engine v1

## Purpose
Move ASAI from a publishing queue to an evidence-led content ecosystem that identifies candidate future directions from its own content universe.

## v1 boundary
A deterministic discovery kernel consumes already-authorized content metadata and metrics. It builds a content/tag co-occurrence graph, reports four fitness signals, and ranks candidate theme hypotheses. It does not fetch YouTube data, infer global trends, generate media, spend money, publish, schedule, or deploy itself.

## Organism model
- Perception: authorized adapters provide metadata and metric snapshots.
- Memory: retain versioned observations, experiments, outcomes and provenance. Current Render SQLite may be ephemeral; do not represent it as durable memory.
- World model: content nodes, theme nodes and weighted co-occurrence edges.
- Cognition: opportunity hypotheses with evidence, score decomposition and confidence limits.
- Metabolism: later experiment planner proposes tests; paid production requires complete cost disclosure and explicit founder approval.
- Evolution: compare experiment outcomes against predeclared hypotheses; promote only evidence-backed learnings.
- Governance: public release, channel changes, spending and production policy/code deployment remain founder-approved.

## Four golden signals
1. Vitality: views and engaged views.
2. Resonance: average percentage viewed; later add retention curves, rewatch and qualitative response.
3. Growth: subscribers per 1,000 engaged views.
4. Adaptation: initially a content-coverage proxy; later measured as improvement across controlled experiments.

## Opportunity score
The v1 heuristic is 0.45 times log(1 + mean engaged views), plus 0.35 times corpus rarity, plus 0.20 times corpus coverage. It sorts candidates only inside the supplied dataset. It is not a forecast, causal impact estimate, or comparison against all YouTube content. Calibrate using historical experiments before using it for automated decisions.

## Next milestones
1. Import authorized vidIQ observations through the control-room JSON loader. The ChatGPT vidIQ connector is not callable by the Render service directly; no OAuth or background sync is claimed.
2. Add durable, versioned storage and provenance; do not rely on ephemeral Render filesystem for organism memory.
3. Add cluster evolution over time and experiment records with control/baseline cohorts.
4. Render the evolving content universe as a graph, not merely a KPI dashboard.
5. Add a proposal inbox and one consolidated approval for each experiment's concept and complete cost.
6. After execution, request one final approval for that exact video before public release.

## Safety invariants
- Missing metrics are unavailable, never silently zero.
- Every hypothesis links to evidence and records limitations.
- No paid generation without explicit full-cost approval.
- No public upload, scheduling, or channel mutation without per-item approval.
- No self-modifying production code or policy deployment. Improvements are evaluated in shadow mode and submitted as reviewable changes.
- Never store credentials in source control or chat.
