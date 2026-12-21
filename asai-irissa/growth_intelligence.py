"""ASAI-IRISSA growth intelligence agents.

Pure, read-only decision layer over YouTube Analytics API report payloads.
Missing metrics stay unavailable; subscriber losses are not mislabeled as viewer churn.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional


def _index(headers: List[str]) -> Dict[str, int]:
    return {str(name): i for i, name in enumerate(headers or [])}


def _number(row: list, indexes: Dict[str, int], metric: str) -> Optional[float]:
    i = indexes.get(metric)
    if i is None or i >= len(row) or row[i] is None:
        return None
    try:
        return float(row[i])
    except (TypeError, ValueError):
        return None


def _sum(rows: list, indexes: Dict[str, int], metric: str) -> Optional[float]:
    values = [_number(row, indexes, metric) for row in rows]
    values = [v for v in values if v is not None]
    return sum(values) if values else None


def _mean(rows: list, indexes: Dict[str, int], metric: str) -> Optional[float]:
    values = [_number(row, indexes, metric) for row in rows]
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def _pct_change(current: Optional[float], previous: Optional[float]) -> Optional[float]:
    if current is None or previous is None or previous == 0:
        return None
    return round(((current - previous) / abs(previous)) * 100, 2)


def analyze_growth(report: Dict[str, Any]) -> Dict[str, Any]:
    """Return four-signal diagnostics, specialist-agent findings and safe recommendations."""
    headers = report.get("daily_headers") or []
    rows = report.get("daily_rows") or []
    idx = _index(headers)
    if not rows or not idx:
        return {
            "status": "insufficient_data",
            "source": report.get("source", "unknown"),
            "signals": {},
            "agents": [],
            "recommendations": [],
            "limitations": ["No daily analytics rows were supplied; no metrics were inferred."],
        }

    midpoint = max(1, len(rows) // 2)
    earlier, recent = rows[:midpoint], rows[midpoint:]
    if not recent:
        recent = earlier

    views = _sum(rows, idx, "views")
    recent_views = _sum(recent, idx, "views")
    earlier_views = _sum(earlier, idx, "views")
    gained = _sum(rows, idx, "subscribersGained")
    lost = _sum(rows, idx, "subscribersLost")
    recent_lost = _sum(recent, idx, "subscribersLost")
    earlier_lost = _sum(earlier, idx, "subscribersLost")
    watch_minutes = _sum(rows, idx, "estimatedMinutesWatched")
    avg_duration = _mean(rows, idx, "averageViewDuration")
    avg_pct = _mean(rows, idx, "averageViewPercentage")
    unique_viewers = _sum(rows, idx, "uniqueViewers")
    returning_viewers = _sum(rows, idx, "returningViewers")
    impressions = _sum(rows, idx, "impressions")
    ctr = _mean(rows, idx, "impressionsClickThroughRate")

    net_subscribers = None if gained is None or lost is None else gained - lost
    conversion = None if gained is None or not views else round(gained / views * 1000, 3)
    loss_mix = None if gained is None or lost is None or gained + lost == 0 else round(lost / (gained + lost), 4)
    views_change = _pct_change(recent_views, earlier_views)
    loss_change = _pct_change(recent_lost, earlier_lost)

    signals = {
        "discovery": {
            "views": views,
            "views_recent_vs_earlier_pct": views_change,
            "impressions": impressions,
            "impressions_ctr_pct": ctr,
            "unique_viewers": unique_viewers,
            "status": "measured" if views is not None else "unavailable",
        },
        "engagement": {
            "estimated_watch_minutes": watch_minutes,
            "average_view_duration_seconds": avg_duration,
            "average_view_percentage": avg_pct,
            "status": "measured" if watch_minutes is not None or avg_duration is not None or avg_pct is not None else "unavailable",
        },
        "conversion": {
            "subscribers_gained": gained,
            "subscribers_lost": lost,
            "net_subscribers": net_subscribers,
            "subscribers_gained_per_1000_views": conversion,
            "subscriber_loss_mix": loss_mix,
            "status": "measured" if gained is not None or lost is not None else "unavailable",
        },
        "loyalty": {
            "returning_viewers": returning_viewers,
            "status": "measured" if returning_viewers is not None else "unavailable",
            "note": "Returning-viewer data is optional and may not be present in the supplied API report.",
        },
    }

    agents = []
    recommendations = []
    if views_change is not None:
        agents.append({"agent": "discovery", "finding": "Recent-half views changed versus the earlier half of the same report.", "value_pct": views_change})
        if views_change <= -20:
            recommendations.append({"priority": "high", "agent": "discovery", "action": "Review recent traffic-source mix and packaging; prepare title/thumbnail alternatives for owner review.", "evidence": {"views_change_pct": views_change}})
        elif views_change >= 20:
            recommendations.append({"priority": "medium", "agent": "content_strategy", "action": "Identify the content clusters behind the recent lift and draft a follow-up concept.", "evidence": {"views_change_pct": views_change}})

    if ctr is not None and ctr < 3 and impressions is not None:
        recommendations.append({"priority": "medium", "agent": "discovery", "action": "Review thumbnail/title promise against audience intent; test alternatives only after owner approval.", "evidence": {"impressions_ctr_pct": ctr, "impressions": impressions}})

    if avg_pct is not None and avg_pct < 35:
        recommendations.append({"priority": "high", "agent": "retention", "action": "Inspect retention curves and the first 30 seconds; propose a tighter opening and faster payoff.", "evidence": {"average_view_percentage": avg_pct}})
    elif avg_duration is not None:
        agents.append({"agent": "retention", "finding": "Average view duration is available; compare by format and video age before judging performance.", "value_seconds": avg_duration})

    if conversion is not None:
        agents.append({"agent": "conversion", "finding": "Subscriber acquisition efficiency calculated from subscribers gained per 1,000 views.", "value": conversion})
        if conversion < 0.5:
            recommendations.append({"priority": "medium", "agent": "conversion", "action": "Review channel promise, recurring-series identity and end-of-video subscription prompt; draft CTA variants.", "evidence": {"subscribers_gained_per_1000_views": conversion}})

    if loss_change is not None and loss_change >= 25 and recent_lost is not None and recent_lost >= 3:
        recommendations.append({"priority": "high", "agent": "subscriber_health", "action": "Inspect recent upload themes and audience feedback around the period with increased subscriber losses; do not assume causation.", "evidence": {"subscriber_losses_recent_vs_earlier_pct": loss_change, "recent_losses": recent_lost}})

    if returning_viewers is None:
        agents.append({"agent": "loyalty", "finding": "Returning-viewer metric is unavailable; loyalty trend cannot yet be evaluated."})
    else:
        agents.append({"agent": "loyalty", "finding": "Returning viewers are available; trend them across comparable reporting windows.", "value": returning_viewers})

    if gained is not None and lost is not None:
        agents.append({"agent": "subscriber_health", "finding": "Subscriber gains, losses and net change are reported separately; subscriber loss is not viewer churn.", "net_subscribers": net_subscribers})

    traffic_headers = report.get("traffic_headers") or []
    traffic_idx = _index(traffic_headers)
    traffic_rows = report.get("traffic_rows") or []
    traffic = []
    for row in traffic_rows:
        source_name = row[traffic_idx["trafficSourceType"]] if "trafficSourceType" in traffic_idx and traffic_idx["trafficSourceType"] < len(row) else "unknown"
        source_views = _number(row, traffic_idx, "views")
        traffic.append({"source": source_name, "views": source_views})

    limitations = [
        "This is diagnostic decision support, not causal attribution or a forecast.",
        "Channel-level aggregates cannot identify which individual video caused a change.",
        "Subscriber losses are not the same as viewer churn; no subscriber-base churn rate is calculated.",
        "CTR and returning viewers are unavailable unless explicitly present in the source report.",
        "Recommendations are drafts only; no channel changes or public actions are performed.",
    ]
    return {
        "status": "ok",
        "period": report.get("period"),
        "source": report.get("source", "unknown"),
        "signals": signals,
        "traffic_sources": traffic,
        "agents": agents,
        "recommendations": recommendations,
        "limitations": limitations,
    }
