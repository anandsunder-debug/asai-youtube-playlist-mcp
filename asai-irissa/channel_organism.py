"""ASAI-IRISSA Channel Organism.

A bounded closed-loop controller: sense -> interpret -> prioritize -> propose ->
observe outcome -> learn. It only produces internal plans; it has no YouTube write
adapter and cannot publish, edit metadata, alter playlists, or change channel settings.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any, Dict, Optional

VERSION = "1.0.0"
DEFAULT_WEIGHTS = {"discovery": 1.0, "retention": 1.0, "conversion": 1.0, "loyalty": 1.0}
MAX_WEIGHT_DRIFT = 0.10


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.row_factory = sqlite3.Row
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS organism_cycles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at TEXT NOT NULL,
        source TEXT NOT NULL,
        period_json TEXT,
        signals_json TEXT NOT NULL,
        diagnosis_json TEXT NOT NULL,
        plan_json TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS organism_feedback (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at TEXT NOT NULL,
        cycle_id INTEGER,
        agent TEXT NOT NULL,
        outcome TEXT NOT NULL CHECK(outcome IN ('helpful','neutral','not_helpful')),
        note TEXT
    );
    CREATE TABLE IF NOT EXISTS organism_policy (
        key TEXT PRIMARY KEY,
        value_json TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );
    """)
    for key, value in DEFAULT_WEIGHTS.items():
        conn.execute(
            "INSERT OR IGNORE INTO organism_policy(key,value_json,updated_at) VALUES(?,?,?)",
            (key, json.dumps(value), _now()),
        )
    conn.commit()


def _metric(report: Dict[str, Any], name: str) -> Optional[float]:
    headers = report.get("daily_headers") or []
    rows = report.get("daily_rows") or []
    try:
        idx = headers.index(name)
    except ValueError:
        return None
    values = []
    for row in rows:
        if idx < len(row) and row[idx] is not None:
            try:
                values.append(float(row[idx]))
            except (TypeError, ValueError):
                pass
    return sum(values) if values else None


def _mean_metric(report: Dict[str, Any], name: str) -> Optional[float]:
    headers = report.get("daily_headers") or []
    rows = report.get("daily_rows") or []
    try:
        idx = headers.index(name)
    except ValueError:
        return None
    values = []
    for row in rows:
        if idx < len(row) and row[idx] is not None:
            try:
                values.append(float(row[idx]))
            except (TypeError, ValueError):
                pass
    return sum(values) / len(values) if values else None


def _change(a: Optional[float], b: Optional[float]) -> Optional[float]:
    if a is None or b is None or b == 0:
        return None
    return round((a - b) / abs(b) * 100, 2)


def _weights(conn: sqlite3.Connection) -> Dict[str, float]:
    return {r["key"]: float(json.loads(r["value_json"]))
            for r in conn.execute("SELECT key,value_json FROM organism_policy")}


def _learn(conn: sqlite3.Connection) -> Dict[str, Any]:
    """Small bounded prioritization adaptation; never changes metric thresholds."""
    weights = _weights(conn)
    counts = {}
    for agent in DEFAULT_WEIGHTS:
        rows = conn.execute(
            "SELECT outcome,COUNT(*) n FROM organism_feedback WHERE agent=? GROUP BY outcome",
            (agent,),
        ).fetchall()
        counts[agent] = {r["outcome"]: int(r["n"]) for r in rows}
        total = sum(counts[agent].values())
        if total >= 5:
            helpful = counts[agent].get("helpful", 0)
            unhelpful = counts[agent].get("not_helpful", 0)
            delta = max(-MAX_WEIGHT_DRIFT, min(MAX_WEIGHT_DRIFT, (helpful-unhelpful)/total * 0.10))
            weights[agent] = round(max(0.90, min(1.10, 1.0 + delta)), 3)
            conn.execute(
                "UPDATE organism_policy SET value_json=?,updated_at=? WHERE key=?",
                (json.dumps(weights[agent]), _now(), agent),
            )
    conn.commit()
    return {"weights": weights, "feedback_counts": counts,
            "learning_mode": "bounded_priority_adaptation",
            "minimum_feedback_per_agent": 5}


def run_cycle(conn: sqlite3.Connection, report: Dict[str, Any]) -> Dict[str, Any]:
    """Sense current report, compare recent/earlier halves, and create a safe action plan."""
    ensure_schema(conn)
    rows = report.get("daily_rows") or []
    if len(rows) < 4:
        result = {
            "status": "insufficient_data", "version": VERSION,
            "diagnoses": [], "plan": [],
            "limitations": ["At least four daily observations are required for a two-window comparison."],
            "learning": _learn(conn),
        }
        return result

    mid = len(rows) // 2
    earlier = dict(report, daily_rows=rows[:mid])
    recent = dict(report, daily_rows=rows[mid:])
    views_earlier = _metric(earlier, "views")
    views_recent = _metric(recent, "views")
    views_change = _change(views_recent, views_earlier)
    gained = _metric(report, "subscribersGained")
    lost = _metric(report, "subscribersLost")
    recent_lost = _metric(recent, "subscribersLost")
    earlier_lost = _metric(earlier, "subscribersLost")
    loss_change = _change(recent_lost, earlier_lost)
    avg_pct = _mean_metric(report, "averageViewPercentage")
    avg_duration = _mean_metric(report, "averageViewDuration")
    impressions = _metric(report, "impressions")
    ctr = _mean_metric(report, "impressionsClickThroughRate")
    returning = _metric(report, "returningViewers")
    views = _metric(report, "views")
    conversion = (gained / views * 1000) if gained is not None and views else None

    signals = {
        "discovery": {"views_recent_vs_earlier_pct": views_change, "impressions": impressions, "ctr_pct": ctr},
        "retention": {"average_view_percentage": avg_pct, "average_view_duration_seconds": avg_duration},
        "conversion": {"subscribers_gained": gained, "subscribers_lost": lost,
                       "net_subscribers": gained-lost if gained is not None and lost is not None else None,
                       "gained_per_1000_views": round(conversion, 3) if conversion is not None else None},
        "loyalty": {"returning_viewers": returning},
    }
    diagnoses, plan = [], []
    def propose(agent, severity, diagnosis, action, evidence):
        diagnoses.append({"agent": agent, "severity": severity, "diagnosis": diagnosis, "evidence": evidence})
        plan.append({"agent": agent, "priority": severity, "action": action,
                     "status": "draft_for_owner_review", "evidence": evidence})

    if views_change is not None and views_change <= -20:
        propose("discovery", "high", "Views are weakening in the recent half of the reporting window.",
                "Compare traffic-source and video-level winners; draft two title/thumbnail hypotheses for owner review.",
                {"views_change_pct": views_change})
    elif views_change is not None and views_change >= 20:
        propose("discovery", "medium", "Discovery is accelerating.",
                "Identify the strongest recent topic/format cluster and draft a sequenced follow-up episode.",
                {"views_change_pct": views_change})
    if ctr is not None and impressions is not None and impressions >= 1000 and ctr < 3:
        propose("discovery", "medium", "Packaging may be under-converting available impressions.",
                "Prepare alternate title and thumbnail concepts; do not apply them without approval.",
                {"ctr_pct": ctr, "impressions": impressions})
    if avg_pct is not None and avg_pct < 35:
        propose("retention", "high", "Average view percentage is weak against the controller's review threshold.",
                "Inspect video-level retention curves; rewrite the opening to deliver the premise and payoff earlier.",
                {"average_view_percentage": avg_pct})
    if conversion is not None and conversion < 0.5:
        propose("conversion", "medium", "Subscriber acquisition per view is low.",
                "Draft a clearer recurring-series promise and a non-intrusive subscribe prompt.",
                {"gained_per_1000_views": round(conversion, 3)})
    if loss_change is not None and loss_change >= 25 and recent_lost is not None and recent_lost >= 3:
        propose("loyalty", "high", "Subscriber losses increased in the recent reporting half.",
                "Review topic/audience fit and comments around affected uploads; treat this as correlation, not causation.",
                {"subscriber_losses_change_pct": loss_change, "recent_losses": recent_lost})
    if returning is None:
        diagnoses.append({"agent": "loyalty", "severity": "unknown",
                          "diagnosis": "Returning-viewer metric unavailable; loyalty cannot be scored."})
    if not plan:
        plan.append({"agent": "organism", "priority": "low",
                     "action": "No threshold breach detected. Maintain current editorial mix and continue sensing.",
                     "status": "monitor"})
    learning = _learn(conn)
    plan.sort(key=lambda x: ({"high": 0, "medium": 1, "low": 2}.get(x["priority"], 3),
                             -learning["weights"].get(x["agent"], 1.0)))
    result = {
        "status": "ok", "version": VERSION, "source": report.get("source", "unknown"),
        "period": report.get("period"), "signals": signals, "diagnoses": diagnoses,
        "plan": plan, "learning": learning,
        "safety": {"youtube_writes": False, "publishing": False, "metadata_edits": False,
                   "playlist_edits": False, "channel_settings_edits": False,
                   "approval_required_for_external_action": True},
        "limitations": [
            "Channel aggregates do not identify causal video-level drivers.",
            "Subscriber losses are not viewer churn.",
            "Unavailable metrics remain unknown and are never treated as zero.",
            "Priority adaptation is bounded to 0.90–1.10 and requires at least five feedback records per agent.",
            "The organism cannot modify its own source code, thresholds, or external channel state.",
        ],
    }
    cur = conn.execute(
        "INSERT INTO organism_cycles(created_at,source,period_json,signals_json,diagnosis_json,plan_json) VALUES(?,?,?,?,?,?)",
        (_now(), str(result["source"]), json.dumps(result["period"]),
         json.dumps(signals), json.dumps(diagnoses), json.dumps(plan)),
    )
    conn.commit()
    result["cycle_id"] = cur.lastrowid
    return result


def record_feedback(conn: sqlite3.Connection, cycle_id: Optional[int], agent: str,
                    outcome: str, note: str = "") -> Dict[str, Any]:
    ensure_schema(conn)
    if agent not in DEFAULT_WEIGHTS:
        raise ValueError("Unknown organism agent.")
    if outcome not in {"helpful", "neutral", "not_helpful"}:
        raise ValueError("Outcome must be helpful, neutral, or not_helpful.")
    conn.execute(
        "INSERT INTO organism_feedback(created_at,cycle_id,agent,outcome,note) VALUES(?,?,?,?,?)",
        (_now(), cycle_id, agent, outcome, (note or "")[:500]),
    )
    conn.commit()
    return _learn(conn)


def organism_status(conn: sqlite3.Connection) -> Dict[str, Any]:
    ensure_schema(conn)
    cycles = conn.execute("SELECT COUNT(*) n FROM organism_cycles").fetchone()["n"]
    feedback = conn.execute("SELECT COUNT(*) n FROM organism_feedback").fetchone()["n"]
    latest = conn.execute("SELECT id,created_at,source FROM organism_cycles ORDER BY id DESC LIMIT 1").fetchone()
    return {"version": VERSION, "cycles_completed": int(cycles), "feedback_records": int(feedback),
            "latest_cycle": dict(latest) if latest else None, "weights": _weights(conn),
            "mode": "observe_and_recommend", "external_actions_enabled": False}
