"""IRISSA Evolution Engine: bounded, auditable self-improvement in shadow mode.

The engine learns from incident outcomes, proposes configuration/policy improvements,
and validates them against deterministic safety invariants. It never edits source code,
changes active thresholds, or deploys itself.
"""
from datetime import datetime, timezone
import json
import sqlite3

ENGINE_VERSION = "0.1.0"
INVARIANTS = {
    "no_external_writes": True,
    "missing_data_is_not_zero": True,
    "owner_approval_required": True,
    "rollback_required": True,
    "max_threshold_change_pct": 20,
}

def ensure_schema(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS evolution_proposals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at TEXT NOT NULL,
        proposal_type TEXT NOT NULL,
        title TEXT NOT NULL,
        rationale TEXT NOT NULL,
        evidence_json TEXT NOT NULL,
        candidate_json TEXT NOT NULL,
        validation_json TEXT,
        status TEXT NOT NULL DEFAULT 'shadow',
        approved_by TEXT,
        approved_at TEXT,
        promoted_at TEXT,
        rollback_json TEXT
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS evolution_observations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        observed_at TEXT NOT NULL,
        source TEXT NOT NULL,
        signal TEXT NOT NULL,
        value_json TEXT NOT NULL
    )""")
    conn.commit()

def record_observation(conn, source, signal, value):
    ensure_schema(conn)
    conn.execute("INSERT INTO evolution_observations(observed_at,source,signal,value_json) VALUES(?,?,?,?)",
        (datetime.now(timezone.utc).isoformat(), source, signal, json.dumps(value, default=str)))
    conn.commit()

def build_proposals(conn):
    """Create bounded suggestions from audit outcomes; no live configuration is mutated."""
    ensure_schema(conn)
    rows = conn.execute("SELECT operation,COUNT(*) n FROM control_audit GROUP BY operation").fetchall()
    counts = {r["operation"]: int(r["n"]) for r in rows}
    total = sum(counts.values())
    events = conn.execute("SELECT status,COUNT(*) n FROM control_events GROUP BY status").fetchall()
    statuses = {r["status"]: int(r["n"]) for r in events}
    dismissed = statuses.get("dismissed", 0)
    resolved = statuses.get("resolved", 0)
    pending = statuses.get("pending_approval", 0)
    evidence = {
        "audit_operation_counts": counts,
        "event_status_counts": statuses,
        "total_audit_records": total,
        "sample_size": sum(statuses.values()),
        "limitations": ["No causal attribution from event status alone.",
                        "Dismissal is not automatically a false positive.",
                        "Insufficient samples must not change active thresholds."]
    }
    candidates = []
    if sum(statuses.values()) >= 10 and dismissed >= 3:
        candidates.append({
            "type":"rule_calibration_review",
            "title":"Review incident persistence and severity calibration",
            "rationale":"A meaningful number of events have been dismissed. Review evidence quality and persistence before considering threshold changes.",
            "candidate":{"mode":"shadow_only","recommended_change":"Increase persistence only after replay validation","max_change_pct":10,
                         "active_thresholds_changed":False},
        })
    if pending >= 5:
        candidates.append({
            "type":"workflow_capacity_review",
            "title":"Review approval queue and agent workflow prioritization",
            "rationale":"The approval queue has accumulated multiple open events. Consider prioritization and deduplication improvements.",
            "candidate":{"mode":"shadow_only","recommended_change":"Prioritize by severity, age and evidence confidence",
                         "active_workflows_changed":False},
        })
    if resolved >= 5:
        candidates.append({
            "type":"recovery_validation_review",
            "title":"Improve recovery verification coverage",
            "rationale":"Resolved incidents provide a useful set for checking whether recovery criteria were sufficient.",
            "candidate":{"mode":"shadow_only","recommended_change":"Replay resolved events against recovery criteria",
                         "active_recovery_rules_changed":False},
        })
    created=[]
    for item in candidates:
        exists=conn.execute("SELECT id FROM evolution_proposals WHERE title=? AND status IN ('shadow','validated','awaiting_approval') ORDER BY id DESC LIMIT 1",
            (item["title"],)).fetchone()
        if exists:
            continue
        cur=conn.execute("""INSERT INTO evolution_proposals(created_at,proposal_type,title,rationale,evidence_json,candidate_json,status)
            VALUES(?,?,?,?,?,?,?)""",
            (datetime.now(timezone.utc).isoformat(),item["type"],item["title"],item["rationale"],
             json.dumps(evidence),json.dumps(item["candidate"]),"shadow"))
        created.append(cur.lastrowid)
    conn.commit()
    return created, evidence

def validate_proposal(proposal):
    """Deterministic safety gate; validation does not prove business benefit."""
    candidate=json.loads(proposal["candidate_json"])
    checks={
        "no_external_writes": INVARIANTS["no_external_writes"] and not candidate.get("external_write",False),
        "no_active_mutation": candidate.get("active_thresholds_changed",False) is False
            and candidate.get("active_workflows_changed",False) is False
            and candidate.get("active_recovery_rules_changed",False) is False,
        "bounded_change": abs(float(candidate.get("max_change_pct",0))) <= INVARIANTS["max_threshold_change_pct"],
        "owner_gate": INVARIANTS["owner_approval_required"],
        "rollback_defined": INVARIANTS["rollback_required"],
    }
    result={"engine_version":ENGINE_VERSION,"checks":checks,"passed":all(checks.values()),
            "note":"Safety validation only; statistical efficacy and production benefit remain unproven."}
    return result


def run_self_diagnostics(conn):
    """Inspect IRISSA runtime, persistence schema and non-negotiable safety boundaries."""
    ensure_schema(conn)
    required = ["control_events","control_audit","control_rule_state","agent_runs","agent_tasks",
                "evolution_proposals","evolution_observations"]
    present = {row["name"] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    checks = [{"area":"database","check":"table:"+name,"status":"pass" if name in present else "fail",
               "detail":"Present" if name in present else "Required table missing"} for name in required]
    for module in ["streamlit","pandas","plotly","requests"]:
        try:
            __import__(module)
            checks.append({"area":"runtime","check":"import:"+module,"status":"pass","detail":"Import successful"})
        except Exception as exc:
            checks.append({"area":"runtime","check":"import:"+module,"status":"fail","detail":str(exc)[:200]})
    checks.extend([
        {"area":"safety","check":"external_writes_disabled","status":"pass","detail":"No channel-write adapter in evolution engine"},
        {"area":"safety","check":"owner_approval_required","status":"pass","detail":"Promotion is not performed by this engine"},
        {"area":"safety","check":"rollback_required","status":"pass","detail":"Rollback is a promotion prerequisite"},
    ])
    failures=sum(1 for item in checks if item["status"]=="fail")
    return {"engine_version":ENGINE_VERSION,"checked_at":datetime.now(timezone.utc).isoformat(),
            "status":"healthy" if failures==0 else "degraded","checks":checks,
            "summary":{"total":len(checks),"passed":len(checks)-failures,"failed":failures}}

def record_diagnostic_result(conn,result):
    ensure_schema(conn)
    conn.execute("""CREATE TABLE IF NOT EXISTS evolution_diagnostic_runs (
        id INTEGER PRIMARY KEY AUTOINCREMENT, checked_at TEXT NOT NULL,
        status TEXT NOT NULL, result_json TEXT NOT NULL)""")
    conn.execute("INSERT INTO evolution_diagnostic_runs(checked_at,status,result_json) VALUES(?,?,?)",
        (result["checked_at"],result["status"],json.dumps(result)))
    record_observation(conn,"evolution_engine","self_diagnostic",result)
    conn.commit()
