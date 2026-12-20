"""ASAI-IRISSA closed-loop policy core.

This module is deliberately side-effect free at import time. It stores metric
snapshots, evaluates configurable signals, and creates auditable action events.
External adapters (YouTube Analytics, generation provider, notifications) are
separate integrations and must supply authenticated data.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DATA_DIR = Path(os.getenv("DATA_DIR", "./data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "control_loop.sqlite3"

METRICS = (
    "engaged_views",
    "average_percentage_viewed",
    "subscribers_per_1000_engaged_views",
    "engagement_per_1000_engaged_views",
)

def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()

def connect() -> sqlite3.Connection:
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    c.execute("""CREATE TABLE IF NOT EXISTS snapshots (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        channel_id TEXT NOT NULL,
        content_key TEXT NOT NULL,
        captured_at TEXT NOT NULL,
        metrics_json TEXT NOT NULL
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS events (
        event_id TEXT PRIMARY KEY,
        channel_id TEXT NOT NULL,
        content_key TEXT NOT NULL,
        metric TEXT NOT NULL,
        event_type TEXT NOT NULL,
        observed REAL NOT NULL,
        baseline REAL NOT NULL,
        status TEXT NOT NULL,
        created_at TEXT NOT NULL,
        evidence_json TEXT NOT NULL
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS action_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        event_id TEXT NOT NULL,
        action TEXT NOT NULL,
        outcome TEXT NOT NULL,
        detail_json TEXT NOT NULL,
        created_at TEXT NOT NULL
    )""")
    c.commit()
    return c

def _event_id(channel_id: str, content_key: str, metric: str,
              event_type: str, bucket: str) -> str:
    raw = "|".join((channel_id, content_key, metric, event_type, bucket))
    return hashlib.sha256(raw.encode()).hexdigest()

def ingest_snapshot(channel_id: str, content_key: str,
                    metrics: dict[str, Any], captured_at: str | None = None) -> dict:
    """Persist a telemetry snapshot and evaluate it against prior observations.

    Values must be numeric and sourced from an authorized analytics adapter.
    Missing metrics are ignored; they are never treated as zero.
    """
    if not channel_id or not content_key:
        raise ValueError("channel_id and content_key are required")
    valid = {}
    for key in METRICS:
        value = metrics.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            valid[key] = float(value)
    if not valid:
        raise ValueError("No supported numeric metrics supplied")

    c = connect()
    stamp = captured_at or utcnow()
    c.execute(
        "INSERT INTO snapshots(channel_id,content_key,captured_at,metrics_json) VALUES(?,?,?,?)",
        (channel_id, content_key, stamp, json.dumps(valid, sort_keys=True)),
    )
    created = []
    for metric, observed in valid.items():
        rows = c.execute(
            "SELECT metrics_json FROM snapshots WHERE channel_id=? AND content_key=? "
            "ORDER BY id DESC LIMIT 8 OFFSET 1",
            (channel_id, content_key),
        ).fetchall()
        history = []
        for row in rows:
            value = json.loads(row["metrics_json"]).get(metric)
            if isinstance(value, (int, float)):
                history.append(float(value))
        if len(history) < 3:
            continue
        baseline = sorted(history)[len(history) // 2]
        if baseline <= 0:
            continue
        event_type = None
        if observed >= 2.5 * baseline:
            event_type = "breakout"
        elif observed < 0.5 * baseline:
            event_type = "decline"
        if not event_type:
            continue
        # Daily bucket prevents repeated identical alerts on every poll.
        bucket = stamp[:10]
        eid = _event_id(channel_id, content_key, metric, event_type, bucket)
        evidence = {
            "observed": observed,
            "baseline_median": baseline,
            "ratio": observed / baseline,
            "history_points": len(history),
            "captured_at": stamp,
            "telemetry_source_required": "authorized YouTube Analytics adapter",
        }
        cur = c.execute(
            "INSERT OR IGNORE INTO events(event_id,channel_id,content_key,metric,event_type,"
            "observed,baseline,status,created_at,evidence_json) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (eid, channel_id, content_key, metric, event_type, observed, baseline,
             "queued", stamp, json.dumps(evidence, sort_keys=True)),
        )
        if cur.rowcount:
            created.append({"event_id": eid, "type": event_type, "metric": metric,
                            "status": "queued", "evidence": evidence})
    c.commit()
    c.close()
    return {"stored": True, "metrics": valid, "events_created": created}

def list_events(status: str | None = None, limit: int = 100) -> list[dict]:
    c = connect()
    if status:
        rows = c.execute("SELECT * FROM events WHERE status=? ORDER BY created_at DESC LIMIT ?",
                         (status, max(1, min(limit, 500)))).fetchall()
    else:
        rows = c.execute("SELECT * FROM events ORDER BY created_at DESC LIMIT ?",
                         (max(1, min(limit, 500)),)).fetchall()
    c.close()
    return [{**dict(r), "evidence": json.loads(r["evidence_json"])} for r in rows]

def record_action(event_id: str, action: str, outcome: str,
                  detail: dict | None = None) -> None:
    """Append an immutable action outcome; caller owns authorization and policy."""
    c = connect()
    if not c.execute("SELECT 1 FROM events WHERE event_id=?", (event_id,)).fetchone():
        c.close()
        raise KeyError("Unknown event_id")
    c.execute("INSERT INTO action_log(event_id,action,outcome,detail_json,created_at) "
              "VALUES(?,?,?,?,?)",
              (event_id, action, outcome, json.dumps(detail or {}, sort_keys=True), utcnow()))
    c.commit()
    c.close()
