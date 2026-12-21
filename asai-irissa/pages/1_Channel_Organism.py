"""IRISSA's closed-loop channel sustainment page."""
import json
import os
import sqlite3
from pathlib import Path

import streamlit as st

from channel_organism import run_cycle, organism_status, record_feedback
from youtube_analytics_agent import fetch_channel_reports

st.set_page_config(page_title="ASAI · Channel Organism", page_icon="🌱", layout="wide")
st.title("🌱 ASAI–IRISSA · Channel Organism")
st.caption("A bounded sense → diagnose → prioritize → learn loop for long-term channel health.")

db_path = os.getenv("IRISSA_DB_PATH", str(Path(__file__).resolve().parents[1] / "irissa_organism.sqlite"))
conn = sqlite3.connect(db_path, check_same_thread=False)
conn.row_factory = sqlite3.Row

status = organism_status(conn)
a, b, c = st.columns(3)
a.metric("Cycles completed", status["cycles_completed"])
b.metric("Feedback records", status["feedback_records"])
c.metric("Operating mode", status["mode"])
st.info("The organism can analyze and learn from feedback. It cannot publish, edit titles/thumbnails, change playlists, or alter channel settings.")

if st.button("Run sensing cycle · last 90 days", type="primary"):
    with st.spinner("Retrieving read-only YouTube Analytics and evaluating channel health…"):
        report = fetch_channel_reports(days=90)
        if not report.get("connected"):
            st.error(report.get("error", "Analytics connection unavailable."))
        else:
            result = run_cycle(conn, report)
            st.session_state["organism_latest"] = result

result = st.session_state.get("organism_latest")
if result:
    st.subheader("Latest organism cycle")
    if result["status"] != "ok":
        st.warning("Insufficient data for a reliable cycle.")
    else:
        st.caption(f"Cycle #{result.get('cycle_id')} · {result.get('source')} · {result.get('period')}")
        signals = result["signals"]
        cols = st.columns(4)
        cols[0].metric("Discovery · views change", "Unknown" if signals["discovery"]["views_recent_vs_earlier_pct"] is None else f'{signals["discovery"]["views_recent_vs_earlier_pct"]:+.1f}%')
        cols[1].metric("Retention · avg viewed", "Unknown" if signals["retention"]["average_view_percentage"] is None else f'{signals["retention"]["average_view_percentage"]:.1f}%')
        cols[2].metric("Conversion · subs/1k", "Unknown" if signals["conversion"]["gained_per_1000_views"] is None else f'{signals["conversion"]["gained_per_1000_views"]:.2f}')
        cols[3].metric("Loyalty · returning", "Unknown" if signals["loyalty"]["returning_viewers"] is None else f'{signals["loyalty"]["returning_viewers"]:,.0f}')
        st.subheader("Diagnosis")
        if result["diagnoses"]:
            st.dataframe(result["diagnoses"], use_container_width=True, hide_index=True)
        else:
            st.write("No material diagnosis was triggered by available metrics.")
        st.subheader("Adaptive action queue")
        st.dataframe(result["plan"], use_container_width=True, hide_index=True)
        st.subheader("Learning feedback")
        st.caption("Feedback tunes internal agent prioritization only after five records per agent. It never changes metric thresholds or channel state.")
        with st.form("organism_feedback"):
            agent = st.selectbox("Agent", ["discovery", "retention", "conversion", "loyalty"])
            outcome = st.selectbox("Was this diagnosis/action useful?", ["helpful", "neutral", "not_helpful"])
            note = st.text_input("Optional outcome note")
            submitted = st.form_submit_button("Record feedback")
            if submitted:
                learned = record_feedback(conn, result.get("cycle_id"), agent, outcome, note)
                st.success("Feedback recorded. Internal prioritization updated only if the minimum sample gate is met.")
                st.json(learned)
        with st.expander("Safety and data limitations"):
            st.json({"safety": result["safety"], "limitations": result["limitations"]})

with st.expander("Organism memory and learned priorities"):
    st.json(organism_status(conn))
