"""IRISSA Evolution Engine v1: deterministic, explainable discovery primitives."""
from __future__ import annotations
from collections import Counter, defaultdict
from itertools import combinations
from math import log1p
from typing import Any, Iterable


def _tags(items: Iterable[str]) -> tuple[str, ...]:
    return tuple(sorted({str(x).strip().lower() for x in items if str(x).strip()}))


def build_universe(records: Iterable[dict[str, Any]]) -> dict[str, Any]:
    nodes, edges = [], Counter()
    tag_counts, tag_engaged = Counter(), defaultdict(float)
    formats, languages = Counter(), Counter()
    seen = set()
    for raw in records:
        cid = str(raw.get("content_id", "")).strip()
        if not cid or cid in seen:
            continue
        seen.add(cid)
        tags = _tags(raw.get("tags", ()))
        engaged = max(0.0, float(raw.get("engaged_views") or 0))
        language = str(raw.get("language") or "unknown").lower()
        fmt = str(raw.get("format") or "unknown").lower()
        nodes.append({"content_id": cid, "title": str(raw.get("title") or cid),
                      "tags": list(tags), "language": language, "format": fmt,
                      "views": max(0.0, float(raw.get("views") or 0)),
                      "engaged_views": engaged,
                      "avg_viewed_pct": max(0.0, float(raw.get("avg_viewed_pct") or 0)),
                      "subscribers": max(0.0, float(raw.get("subscribers") or 0))})
        tag_counts.update(tags)
        formats[fmt] += 1
        languages[language] += 1
        for tag in tags:
            tag_engaged[tag] += engaged
        for a, b in combinations(tags, 2):
            edges[(a, b)] += 1
    return {"nodes": nodes,
            "tag_nodes": [{"tag": t, "content_count": n, "engaged_views": round(tag_engaged[t], 2)}
                          for t, n in sorted(tag_counts.items())],
            "edges": [{"source": a, "target": b, "weight": w}
                      for (a, b), w in sorted(edges.items())],
            "formats": dict(formats), "languages": dict(languages),
            "content_count": len(nodes)}


def four_signal_fitness(records: Iterable[dict[str, Any]]) -> dict[str, Any]:
    rows = list(records)
    if not rows:
        return {"status": "insufficient_data", "signals": {}}
    views = sum(max(0.0, float(r.get("views") or 0)) for r in rows)
    engaged = sum(max(0.0, float(r.get("engaged_views") or 0)) for r in rows)
    subs = sum(max(0.0, float(r.get("subscribers") or 0)) for r in rows)
    avg = [float(r["avg_viewed_pct"]) for r in rows
           if isinstance(r.get("avg_viewed_pct"), (int, float))]
    return {"status": "descriptive_not_causal", "signals": {
        "vitality": {"views": views, "engaged_views": engaged},
        "resonance": {"mean_avg_viewed_pct": sum(avg) / len(avg) if avg else None},
        "growth": {"subscribers_per_1000_engaged": subs * 1000 / engaged if engaged else None},
        "adaptation": {"content_observations": len(rows),
                       "distinct_tags": len({t for r in rows for t in _tags(r.get("tags", ()))})}},
        "limitations": ["No impressions denominator or audience demographics.",
                        "Adaptation is a coverage proxy until experiments are linked."]}


def discover_opportunities(records: Iterable[dict[str, Any]],
                           minimum_cluster_size: int = 2) -> list[dict[str, Any]]:
    rows = list(records)
    graph = build_universe(rows)
    total = max(1, graph["content_count"])
    output = []
    for item in graph["tag_nodes"]:
        support = item["content_count"]
        if support < minimum_cluster_size:
            continue
        mean_engaged = item["engaged_views"] / support
        rarity = 1.0 / (1.0 + support)
        coverage = support / total
        score = round(0.45 * log1p(mean_engaged) + 0.35 * rarity + 0.20 * coverage, 4)
        evidence = [n["content_id"] for n in graph["nodes"] if item["tag"] in n["tags"]]
        output.append({"hypothesis_id": "theme:" + item["tag"], "theme": item["tag"],
                       "hypothesis": "Explore a new ASAI format or narrative around '" + item["tag"] + "'.",
                       "score": score, "supporting_content_ids": evidence,
                       "support_count": support, "mean_engaged_views": round(mean_engaged, 2),
                       "coverage_fraction": round(coverage, 4),
                       "confidence": "low" if support < 4 else "moderate",
                       "status": "candidate_for_human_review",
                       "score_explanation": {"momentum_proxy_weight": 0.45,
                         "corpus_rarity_weight": 0.35, "coverage_weight": 0.20,
                         "warning": "Exploratory ranking, not a forecast or causal finding."}})
    return sorted(output, key=lambda x: (-x["score"], x["theme"]))


def evaluate(records: Iterable[dict[str, Any]]) -> dict[str, Any]:
    rows = list(records)
    return {"engine": "IRISSA Evolution Engine", "version": "1.0.0",
            "universe": build_universe(rows), "fitness": four_signal_fitness(rows),
            "opportunities": discover_opportunities(rows),
            "execution_policy": {"mode": "shadow", "may_create_hypotheses": True,
              "may_generate_paid_media": False, "may_publish_or_modify_channel": False,
              "requires_founder_approval_for": ["experiment_budget",
                "production_code_or_policy_deployment", "public_upload",
                "scheduling", "channel_identity_changes"]}}
