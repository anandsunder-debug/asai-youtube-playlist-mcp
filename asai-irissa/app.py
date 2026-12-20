import streamlit as st
import pandas as pd
import numpy as np
import networkx as nx
import plotly.graph_objects as go
import plotly.express as px
import requests
from youtube_analytics_agent import fetch_channel_reports
from evolution_engine import ensure_schema as ensure_evolution_schema, build_proposals, validate_proposal, record_observation, run_self_diagnostics, record_diagnostic_result
from datetime import datetime, timezone
from pathlib import Path

st.set_page_config(page_title="ASAI | IRISSA Control Room", page_icon="🛰️", layout="wide")
PILLARS = ["Mallanna & Friends","Hyderabad Diaries","Stories of Bharat","Anbin Kanakku Puththagam","Music & Poetry","Science Lab","Goodwill Economics"]
BASE = Path(__file__).parent
st.title("ASAI · IRISSA Control Room")
st.caption("Channel operations • audience pulse • structural resilience • content-network observability")
st.markdown("""
<style>
[data-testid="stMetric"] {background:#101b2b;border:1px solid #263a52;padding:12px 14px;border-radius:12px}
[data-testid="stMetricLabel"] {color:#a9bdd3}
[data-testid="stMetricValue"] {color:#f4f7fb}
div[data-testid="stTabs"] button {font-weight:650}
.control-banner {background:linear-gradient(110deg,#101b2b,#1b3150);border:1px solid #38516f;border-radius:14px;padding:18px 20px;margin:8px 0 18px}
.control-kicker {color:#8eb8e8;font-size:12px;letter-spacing:1.5px;font-weight:700}
.control-head {color:#f4f7fb;font-size:25px;font-weight:750;margin:4px 0}
.control-sub {color:#c1cfde;font-size:14px}
</style>
<div class="control-banner">
<div class="control-kicker">ASAI NETWORK OPERATIONS</div>
<div class="control-head">Channel Control Room</div>
<div class="control-sub">A single operating view of channel reach, distribution concentration, content structure and evidence gaps.</div>
</div>
""", unsafe_allow_html=True)
st.info("Analytics baseline: 21 Sep–19 Dec 2026. Graph edges between videos and pillars are editorial mappings; traffic-source totals are channel-level observations, not inferred video-to-source links.")

@st.cache_data
def load_baseline():
    p=BASE/"asai_irissa_baseline_90d.csv"
    return pd.read_csv(p) if p.exists() else pd.DataFrame()

# Current 90-day top-video report; all six are Mallanna-led episodes, mapped to flagship pillar.
top_videos = pd.DataFrame([
 ["mrqM9BBVyGI","Mallanna Kaki Biryani","Mallanna & Friends",103634,43060,37],
 ["gH77zOfISgc","Double Masala Biryani","Mallanna & Friends",51334,20813,32],
 ["YWSRmj6674Q","Teda Biryani","Mallanna & Friends",38822,16552,11],
 ["fYyIiTCtU_U","Matcha transformation","Mallanna & Friends",38262,13137,6],
 ["4-tIcVlZ8R4","Mallanna OG spicy-food dance","Mallanna & Friends",37384,16729,17],
 ["hl9gpC7IW_g","Natukodi Pulusu","Mallanna & Friends",33787,14554,9],
],columns=["video_id","title","pillar","views","engaged_views","subscribers_gained"])
traffic_default = pd.DataFrame([
 ["Shorts feed",355268],["YouTube Search",16072],["Channel pages",8672],["External",925],
 ["Notifications",781],["Other YouTube pages",330],["Sound page",131],["Playlists",155],
 ["Hashtags",71],["Subscriber",234],["Other / unknown",157]
],columns=["source","views"])

with st.sidebar:
    st.header("Data status")
    st.success("YouTube Studio daily analytics and traffic-source data are preloaded.")
    st.info("Video-to-pillar mapping and returning-viewer history are not yet available. The dashboard shows an explicitly partial score until those inputs can be retrieved.")
    st.divider()
    st.markdown("**Pillar taxonomy**")
    st.caption("Seven editorial pillars; the current top-video sample is mapped only where the title supports it.")

video_file=None
traffic_file=None
daily_file=None

if video_file:
    videos=pd.read_csv(video_file)
    required={"video_id","title","pillar","views"}
    if not required.issubset(videos.columns):
        st.error("Video CSV needs: video_id, title, pillar, views."); st.stop()
    for c in ["engaged_views","subscribers_gained"]:
        if c not in videos: videos[c]=0
    videos["views"]=pd.to_numeric(videos.views,errors="coerce").fillna(0).clip(lower=0)
    videos["engaged_views"]=pd.to_numeric(videos.engaged_views,errors="coerce").fillna(0).clip(lower=0)
    videos["subscribers_gained"]=pd.to_numeric(videos.subscribers_gained,errors="coerce").fillna(0).clip(lower=0)
    video_mode="Uploaded video-level analytics"
else:
    videos=top_videos.copy()
    video_mode="90-day top-video sample (6 videos only)"

if traffic_file:
    traffic=pd.read_csv(traffic_file)
    if not {"source","views"}.issubset(traffic.columns):
        st.error("Traffic CSV needs: source, views."); st.stop()
    traffic["views"]=pd.to_numeric(traffic.views,errors="coerce").fillna(0).clip(lower=0)
    traffic_mode="Uploaded traffic report"
else:
    traffic=traffic_default.copy()
    traffic_mode="90-day channel traffic report"

daily=load_baseline()
if daily_file:
    daily=pd.read_csv(daily_file)
    if "date" not in daily and "day" in daily: daily=daily.rename(columns={"day":"date"})
    daily_mode="Uploaded daily report"
else: daily_mode="Stored 90-day daily baseline"

# Clean values
videos["pillar"]=videos.pillar.fillna("Needs review").astype(str)
videos["title"]=videos.title.fillna(videos.video_id).astype(str)
traffic["source"]=traffic.source.fillna("Unknown").astype(str)
traffic["views"]=pd.to_numeric(traffic.views,errors="coerce").fillna(0)
total=float(traffic.views.sum())
video_total=float(videos.views.sum())
engaged=float(videos.engaged_views.sum())
subs=float(videos.subscribers_gained.sum())
pillar_views=videos.groupby("pillar").views.sum().sort_values(ascending=False)
pillar_shares=pillar_views/pillar_views.sum() if pillar_views.sum() else pillar_views
positive=pillar_shares[pillar_shares>0]
entropy=float(-(positive*np.log(positive)).sum()/np.log(7)) if len(positive)>1 else 0.0
hhi=float((pillar_shares**2).sum()) if len(pillar_shares) else 0.0
top3=float(videos.nlargest(3,"views").views.sum()/videos.views.sum()) if videos.views.sum() else 0
traffic_share=traffic.views/total if total else traffic.views*0
largest_traffic=float(traffic_share.max()) if len(traffic_share) else 0
shorts_share=float(traffic.loc[traffic.source.str.contains("shorts",case=False),"views"].sum()/total) if total else 0

# Control-room operating summary
st.subheader("Operations at a glance")
o1,o2,o3,o4=st.columns(4)
o1.metric("90-day observed views", f"{total:,.0f}")
o2.metric("Top-3 video concentration", f"{top3:.1%}")
o3.metric("Largest traffic-source share", f"{largest_traffic:.1%}")
o4.metric("Evidence coverage", "Partial", help="Video-to-pillar census and returning-viewer history are not yet available.")

# KPI cards
k1,k2,k3,k4,k5=st.columns(5)
k1.metric("90-day channel views",f"{total:,.0f}")
k2.metric("Engaged views (daily report)",f"{int(daily['engagedViews'].sum()):,}" if "engagedViews" in daily else "n/a")
k3.metric("Net subscribers", "+154",help="90-day baseline report: +179 gained, 25 lost")
k4.metric("Shorts-feed share",f"{shorts_share:.1%}")
k5.metric("Top-3 video share", "50.6%",help="Measured in the 90-day top-video report; sample concentration indicator")

tab0,tab1,tab2,tab3,tab4,tab5=st.tabs(["Control room","Network topology","Resilience analytics","Stress laboratory","Data & methodology","FEM content universe"])

with tab0:
    st.subheader("Agentic analytics · authenticated YouTube Studio")
    st.caption("Read-only Analytics API agent. It retrieves channel-owner daily performance and traffic-source reports; it cannot publish, edit playlists or change channel settings.")
    if st.button("Run Analytics Agent · retrieve last 90 days",type="primary",key="run_analytics_agent"):
        with st.spinner("Retrieving authorized YouTube Analytics reports…"):
            st.session_state["irissa_analytics_report"] = fetch_channel_reports(90)
            report = st.session_state["irissa_analytics_report"]
            st.session_state["irissa_analytics_audit_pending"] = True
    report = st.session_state.get("irissa_analytics_report")
    if report:
        if not report.get("connected"):
            st.warning("Analytics agent is not connected: " + str(report.get("error","Unknown connection error")))
            st.caption("Configure GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET and GOOGLE_REFRESH_TOKEN as private environment variables on the IRISSA Render service. The refresh token must include yt-analytics.readonly authorization.")
        else:
            daily = pd.DataFrame(report.get("daily_rows",[]),columns=report.get("daily_headers",[]))
            traffic = pd.DataFrame(report.get("traffic_rows",[]),columns=report.get("traffic_headers",[]))
            for col in ["views","estimatedMinutesWatched","subscribersGained","subscribersLost","averageViewDuration"]:
                if col in daily:
                    daily[col]=pd.to_numeric(daily[col],errors="coerce")
            if "views" in traffic:
                traffic["views"]=pd.to_numeric(traffic["views"],errors="coerce")
            views_total=float(daily["views"].sum()) if "views" in daily else 0
            watch_hours=float(daily["estimatedMinutesWatched"].sum()/60) if "estimatedMinutesWatched" in daily else 0
            net_subs=float(daily["subscribersGained"].sum()-daily["subscribersLost"].sum()) if {"subscribersGained","subscribersLost"}.issubset(daily.columns) else None
            p1,p2,p3,p4=st.columns(4)
            p1.metric("Studio views · 90d",f"{views_total:,.0f}")
            p2.metric("Watch hours · 90d",f"{watch_hours:,.1f}")
            p3.metric("Net subscribers · 90d","Unavailable" if net_subs is None else f"{net_subs:+,.0f}")
            p4.metric("Daily observations",f"{len(daily):,}")
            st.caption("Source: " + report.get("source","YouTube Analytics API") + " · " + report["period"]["start"] + " to " + report["period"]["end"])
            findings=[]
            if len(daily)>=14 and "views" in daily:
                recent=float(daily.tail(7)["views"].sum())
                prior=float(daily.iloc[-14:-7]["views"].sum())
                if prior>0:
                    change=(recent-prior)/prior
                    findings.append({"Agent":"Diagnostician","Finding":f"Last 7 days vs preceding 7 days: {change:+.1%} views.","Confidence":"Observed comparison"})
            if len(traffic)>1 and "views" in traffic and traffic["views"].sum()>0:
                shares=traffic["views"]/traffic["views"].sum()
                hhi=float((shares**2).sum())
                findings.append({"Agent":"Distribution analyst","Finding":f"Traffic-source HHI {hhi:.3f}; largest source {shares.max():.1%}.","Confidence":"Observed source report"})
            if net_subs is not None and views_total>0:
                findings.append({"Agent":"Audience analyst","Finding":f"Net subscriber conversion {net_subs/views_total*1000:.2f} per 1,000 views.","Confidence":"Observed Studio totals"})
            if findings:
                st.markdown("**Agent findings**")
                st.dataframe(pd.DataFrame(findings),use_container_width=True,hide_index=True)
            if not daily.empty:
                st.plotly_chart(px.line(daily,x="day",y="views",title="YouTube Studio daily views · 90 days"),use_container_width=True)
            if not traffic.empty:
                st.plotly_chart(px.bar(traffic.sort_values("views",ascending=False),x="trafficSourceType",y="views",title="Observed traffic-source distribution"),use_container_width=True)
            with st.expander("Raw authorized Analytics reports"):
                st.dataframe(daily,use_container_width=True,hide_index=True)
                st.dataframe(traffic,use_container_width=True,hide_index=True)
    st.divider()
    st.subheader("Operational overview")
    status_a,status_b,status_c=st.columns(3)
    status_a.metric("Channel data", "Studio baseline loaded")
    status_b.metric("F-SRI maturity", "Partial", help="Full five-dimension score is withheld until all required evidence is available.")
    status_c.metric("Live public pulse", "API session", help="Public video counters are polled in the Live YouTube pulse section below when an API key is supplied.")
    st.markdown("#### Current operating signals")
    sig1,sig2,sig3,sig4=st.columns(4)
    sig1.metric("90-day views",f"{total:,.0f}")
    sig2.metric("Shorts-feed share",f"{shorts_share:.1%}")
    sig3.metric("Top-3 video share","50.6%")
    sig4.metric("Mapped video sample",f"{len(videos)}")
    left,right=st.columns([1.15,1])
    with left:
        st.markdown("#### Distribution mix")
        st.plotly_chart(px.bar(traffic.sort_values("views",ascending=True),x="views",y="source",orientation="h",title="Observed channel traffic sources"),use_container_width=True,config={"responsive":True})
    with right:
        st.markdown("#### Content leaders")
        leaders=videos.sort_values("views",ascending=False).head(6)
        st.dataframe(leaders[["title","pillar","views"]],use_container_width=True,hide_index=True)
    st.markdown("#### Control-room alerts and evidence gaps")
    st.warning("F-SRI is partial: the complete video-to-pillar catalogue and returning-viewer evidence are not yet loaded.")
    st.info("The six-video sample is not a complete channel census. Traffic-source totals are channel-level observations and are not attributed to individual pillars.")
    st.caption("For live public-counter polling, use the Live YouTube pulse panel below. It is a separate proxy and does not replace the YouTube Studio F-SRI.")
    st.markdown("#### Navigation")
    st.write("Use Network topology for graph structure, Resilience analytics for time-series indicators, Stress laboratory for scenario tests, and Data & methodology for provenance and limitations.")

with tab5:
    st.subheader("ASAI content universe · finite-element model")
    st.caption("Each video is a content element; editorial relationships form the mesh. The four golden signals are mapped to content observability. Missing signals are explicitly withheld rather than fabricated.")
    # Build a graph mesh from the available video-to-pillar mapping.
    mesh=nx.Graph()
    mesh.add_node("ASAI UNIVERSE",kind="hub",pillar="All")
    for pillar in PILLARS:
        mesh.add_node(pillar,kind="pillar",pillar=pillar)
        mesh.add_edge("ASAI UNIVERSE",pillar,relation="portfolio")
    for _,vr in videos.iterrows():
        vid=str(vr.video_id)
        pillar=str(vr.pillar)
        mesh.add_node(vid,kind="video",pillar=pillar,title=str(vr.title))
        mesh.add_edge(pillar,vid,relation="content element")
    # Connect videos in the same pillar as neighboring elements, without inventing cross-pillar traffic.
    for pillar in PILLARS:
        members=[str(vr.video_id) for _,vr in videos[videos.pillar.astype(str)==pillar].iterrows()]
        for j in range(len(members)-1):
            mesh.add_edge(members[j],members[j+1],relation="same-pillar adjacency")
    pos=nx.spring_layout(mesh,seed=41,k=0.9,iterations=120)
    ex=[];ey=[]
    for u,v in mesh.edges:
        ex += [pos[u][0],pos[v][0],None]; ey += [pos[u][1],pos[v][1],None]
    mesh_edges=go.Scatter(x=ex,y=ey,mode="lines",line=dict(color="rgba(148,163,184,.5)",width=1.3),hoverinfo="none",name="Mesh connectivity")
    view_map={str(vr.video_id):float(vr.views) for _,vr in videos.iterrows()}
    max_view=max(view_map.values()) if view_map else 1
    xs=[];ys=[];texts=[];sizes=[];colors=[];symbols=[]
    for node in mesh.nodes:
        kind=mesh.nodes[node]["kind"]
        xs.append(pos[node][0]);ys.append(pos[node][1])
        if kind=="hub":
            texts.append("ASAI CONTENT UNIVERSE");sizes.append(34);colors.append("#E0A72E");symbols.append("diamond")
        elif kind=="pillar":
            texts.append(node);sizes.append(19);colors.append("#3977C9");symbols.append("square")
        else:
            value=view_map.get(node,0)
            texts.append(mesh.nodes[node].get("title",node)[:30])
            sizes.append(10+18*np.sqrt(value/max_view))
            colors.append(value);symbols.append("circle")
    mesh_nodes=go.Scatter(x=xs,y=ys,mode="markers+text",text=texts,textposition="top center",
        textfont=dict(size=9,color="#243247"),hovertext=[
            ("ASAI Universe" if mesh.nodes[n]["kind"]=="hub" else
             f"Pillar: {n}" if mesh.nodes[n]["kind"]=="pillar" else
             f"{mesh.nodes[n].get('title',n)}<br>Pillar: {mesh.nodes[n]['pillar']}<br>90d views: {view_map.get(n,0):,.0f}")
            for n in mesh.nodes],hoverinfo="text",
        marker=dict(size=sizes,color=colors,colorscale="Viridis",showscale=True,
                    colorbar=dict(title="Video views",thickness=12),symbol=symbols,line=dict(width=1,color="white")))
    mesh_fig=go.Figure([mesh_edges,mesh_nodes])
    mesh_fig.update_layout(height=650,margin=dict(l=10,r=10,t=20,b=10),paper_bgcolor="white",plot_bgcolor="white",
        font=dict(color="#243247"),showlegend=False,xaxis=dict(visible=False),yaxis=dict(visible=False))
    st.plotly_chart(mesh_fig,use_container_width=True,config={"responsive":True},key="asai_fem_universe")
    st.caption("Mesh edges encode editorial membership and same-pillar adjacency only. They do not claim causal influence or actual viewer transitions.")
    st.markdown("### Four golden signals")
    total_views=float(pd.to_numeric(videos["views"],errors="coerce").fillna(0).sum()) if not videos.empty else 0
    total_engaged=float(pd.to_numeric(videos["engaged_views"],errors="coerce").fillna(0).sum()) if "engaged_views" in videos else 0
    traffic_total=float(pd.to_numeric(traffic["views"],errors="coerce").fillna(0).sum()) if not traffic.empty else 0
    traffic_share=float(traffic.loc[traffic["source"].astype(str).str.contains("Shorts feed",case=False),"views"].sum()/traffic_total) if traffic_total>0 else np.nan
    # The baseline supports view volume and engagement counts; no per-video request latency or error events are supplied.
    avg_duration=None
    analytics_report=st.session_state.get("irissa_analytics_report",{})
    if analytics_report.get("connected") and analytics_report.get("daily_rows"):
        adf=pd.DataFrame(analytics_report["daily_rows"],columns=analytics_report.get("daily_headers",[]))
        if "averageViewDuration" in adf and "views" in adf:
            vals=pd.to_numeric(adf["averageViewDuration"],errors="coerce")
            weights=pd.to_numeric(adf["views"],errors="coerce")
            if vals.notna().any() and weights.fillna(0).sum()>0:
                avg_duration=float(np.average(vals.fillna(0),weights=weights.fillna(0)))
    by_video=pd.to_numeric(videos["views"],errors="coerce").fillna(0)
    concentration=float((by_video/by_video.sum()).pow(2).sum()) if by_video.sum()>0 else np.nan
    signals=[
        {"Signal":"Traffic","Measure":"90-day video views","Value":f"{total_views:,.0f}" if total_views else "Unavailable","Evidence":"Observed video catalogue sample"},
        {"Signal":"Latency","Measure":"Average view duration","Value":f"{avg_duration:.1f} sec" if avg_duration is not None else "Unavailable","Evidence":"Channel-level Analytics API; not request latency"},
        {"Signal":"Errors","Measure":"Engagement gap proxy","Value":f"{(1-total_engaged/total_views)*100:.1f}%" if total_views>0 and total_engaged<=total_views else "Unavailable","Evidence":"Proxy only; not YouTube error events"},
        {"Signal":"Saturation","Measure":"Video-view concentration (HHI)","Value":f"{concentration:.3f}" if not np.isnan(concentration) else "Unavailable","Evidence":"Observed sample concentration; not audience fatigue"},
    ]
    sc=st.columns(4)
    for col,item in zip(sc,signals):
        col.metric(item["Signal"],item["Value"],help=item["Measure"]+" · "+item["Evidence"])
    st.dataframe(pd.DataFrame(signals),use_container_width=True,hide_index=True)
    st.markdown("### Interactive golden-signal field")
    field=videos[["video_id","title","pillar","views","engaged_views"]].copy()
    field["views"]=pd.to_numeric(field["views"],errors="coerce")
    field["engaged_views"]=pd.to_numeric(field["engaged_views"],errors="coerce")
    field["traffic_intensity"]=np.log1p(field["views"].fillna(0))
    vmax=field["traffic_intensity"].max()
    field["normalized_traffic"]=(field["traffic_intensity"]/vmax).round(3) if vmax>0 else np.nan
    field["engagement_gap_proxy"]=np.where(field["views"]>0,1-field["engaged_views"]/field["views"],np.nan)
    field["pillar_view_share"]=field.groupby("pillar")["views"].transform(lambda s:s.sum()/field["views"].sum() if field["views"].sum()>0 else np.nan)
    signal_view=st.selectbox("Color the mesh by signal",[
        "Traffic · normalized view intensity",
        "Errors · engagement-gap proxy",
        "Saturation · pillar share of sampled views",
        "Latency · channel average view duration"
    ],key="fem_signal_view")
    if signal_view.startswith("Traffic"):
        mesh_values=field.set_index("video_id")["normalized_traffic"].to_dict()
        color_title="Normalized traffic"
        color_values=[mesh_values.get(n,np.nan) if mesh.nodes[n]["kind"]=="video" else np.nan for n in mesh.nodes]
        signal_note="Observed video views transformed with log1p and normalized within this loaded sample."
    elif signal_view.startswith("Errors"):
        mesh_values=field.set_index("video_id")["engagement_gap_proxy"].to_dict()
        color_title="Engagement gap proxy"
        color_values=[mesh_values.get(n,np.nan) if mesh.nodes[n]["kind"]=="video" else np.nan for n in mesh.nodes]
        signal_note="Proxy only: 1 − engaged views / views. It is not a platform error rate; unavailable values remain blank."
    elif signal_view.startswith("Saturation"):
        mesh_values=field.set_index("video_id")["pillar_view_share"].to_dict()
        color_title="Pillar share"
        color_values=[mesh_values.get(n,np.nan) if mesh.nodes[n]["kind"]=="video" else np.nan for n in mesh.nodes]
        signal_note="Share of sampled video views attributed to each video's pillar; a concentration indicator, not direct audience-fatigue evidence."
    else:
        color_values=[avg_duration if mesh.nodes[n]["kind"]=="video" else np.nan for n in mesh.nodes]
        color_title="Average view duration (sec)"
        signal_note="Channel-level Analytics API measure repeated as contextual color only; it is not a per-video latency measurement."
    mesh_signal_fig=go.Figure([mesh_edges,go.Scatter(
        x=xs,y=ys,mode="markers+text",text=texts,textposition="top center",
        textfont=dict(size=9,color="#243247"),hovertext=[
            ("ASAI Universe" if mesh.nodes[n]["kind"]=="hub" else
             f"Pillar: {n}" if mesh.nodes[n]["kind"]=="pillar" else
             f"{mesh.nodes[n].get('title',n)}<br>Pillar: {mesh.nodes[n]['pillar']}<br>{color_title}: {color_values[k] if color_values[k] is not None and not pd.isna(color_values[k]) else 'Unavailable'}")
            for k,n in enumerate(mesh.nodes)],hoverinfo="text",
        marker=dict(size=sizes,color=color_values,colorscale="Viridis",showscale=True,
            colorbar=dict(title=color_title,thickness=12),symbol=symbols,
            cmin=0,line=dict(width=1,color="white")))])
    mesh_signal_fig.update_layout(height=560,margin=dict(l=10,r=10,t=15,b=10),
        paper_bgcolor="white",plot_bgcolor="white",font=dict(color="#243247"),
        showlegend=False,xaxis=dict(visible=False),yaxis=dict(visible=False))
    st.plotly_chart(mesh_signal_fig,use_container_width=True,config={"responsive":True},key="asai_fem_signal_field")
    st.caption(signal_note)
    st.dataframe(field[["title","pillar","views","normalized_traffic","engagement_gap_proxy","pillar_view_share"]],use_container_width=True,hide_index=True)
    st.info("FEM interpretation: the mesh describes portfolio topology, while the signal field describes observed or explicitly labeled proxy values. A true temporal finite-element solver needs time-series observations per video and validated coupling equations; this view is a structural FEM-inspired model, not a physical simulation.")
    st.markdown("### Mesh coverage")
    m1,m2,m3,m4=st.columns(4)
    m1.metric("Content elements",len(videos))
    m2.metric("Editorial pillars",videos["pillar"].nunique() if not videos.empty else 0)
    m3.metric("Mesh connections",mesh.number_of_edges())
    m4.metric("Unmapped videos",int((videos["pillar"].astype(str).str.strip()=="").sum()) if not videos.empty else 0)

with tab1:
    st.subheader("Interactive content-universe graph")
    st.caption(f"Video nodes: {video_mode}. Pillar assignments for uploaded files are supplied by you; built-in sample maps six top videos to Mallanna & Friends.")
    G=nx.Graph()
    hub="ASAI CONTENT UNIVERSE"
    G.add_node(hub,kind="hub",weight=1)
    for p in PILLARS: G.add_node(p,kind="pillar",weight=float(pillar_views.get(p,0))); G.add_edge(hub,p,relation="editorial universe")
    for _,r in videos.iterrows():
        vid=str(r.video_id); p=str(r.pillar)
        if p not in G: G.add_node(p,kind="unclassified",weight=0); G.add_edge(hub,p)
        G.add_node(vid,kind="video",weight=float(r.views),title=str(r.title),pillar=p)
        G.add_edge(p,vid,relation="primary playlist mapping")
    # Traffic sources connect to the channel hub only: aggregate source data do not identify pillar-level paths.
    for _,r in traffic.iterrows():
        n="SOURCE: "+str(r.source)
        G.add_node(n,kind="source",weight=float(r.views))
        G.add_edge(hub,n,relation="channel-level traffic source")
    pos=nx.spring_layout(G,seed=19,k=0.85,iterations=100)
    edge_x=[]; edge_y=[]
    for u,v in G.edges:
        edge_x += [pos[u][0],pos[v][0],None]; edge_y += [pos[u][1],pos[v][1],None]
    edge_trace=go.Scatter(x=edge_x,y=edge_y,mode="lines",line=dict(width=1,color="rgba(130,150,175,.38)"),hoverinfo="none")
    palette={"hub":"#F4B942","pillar":"#3A86FF","video":"#27AE80","source":"#A78BFA","unclassified":"#E67E22"}
    nodes=list(G.nodes)
    node_trace=go.Scatter(
        x=[pos[n][0] for n in nodes],y=[pos[n][1] for n in nodes],mode="markers+text",
        text=[n if G.nodes[n]["kind"]!="video" else G.nodes[n].get("title",n) for n in nodes],
        textposition="top center",textfont=dict(size=9),
        hovertext=[f"{n}<br>Type: {G.nodes[n]['kind']}<br>Views: {G.nodes[n]['weight']:,.0f}" for n in nodes],
        hoverinfo="text",
        marker=dict(size=[24 if G.nodes[n]["kind"]=="hub" else 16 if G.nodes[n]["kind"]=="pillar" else 10 if G.nodes[n]["kind"]=="video" else 12 for n in nodes],
                    color=[palette.get(G.nodes[n]["kind"],"#888") for n in nodes],line=dict(width=1,color="#202938")))
    fig=go.Figure([edge_trace,node_trace])
    fig.update_layout(height=650,showlegend=False,margin=dict(l=10,r=10,t=25,b=10),
        paper_bgcolor="#ffffff",plot_bgcolor="#ffffff",font=dict(color="#202938"),
        xaxis=dict(visible=False),yaxis=dict(visible=False),autosize=True)
    # Plotly graph is the primary visual. The native Graphviz view and edge table
    # provide a mobile-friendly fallback if the browser fails to render Plotly.
    try:
        st.plotly_chart(fig,use_container_width=True,config={"responsive":True,"displayModeBar":True},key="asai_control_room_topology")
    except Exception as graph_error:
        st.warning(f"Interactive graph renderer unavailable: {graph_error}")
    try:
        dot_lines=["graph ASAI {" ,"rankdir=LR;","overlap=false;","splines=true;","node [shape=box, style=rounded];",
                   '"ASAI CONTENT UNIVERSE" [shape=oval, style=filled, fillcolor=lightgoldenrod1];']
        for p in PILLARS:
            dot_lines.append(f'"ASAI CONTENT UNIVERSE" -- "{p}";')
        for _, row in videos.iterrows():
            pid=str(row.video_id).replace('"',"")
            pname=str(row.pillar).replace('"',"")
            title=str(row.title).replace('"',"'")
            dot_lines.append(f'"{pname}" -- "{pid}\\n{title}";')
        for _, row in traffic.iterrows():
            source=("SOURCE: "+str(row.source)).replace('"',"'")
            dot_lines.append(f'"ASAI CONTENT UNIVERSE" -- "{source}";')
        dot_lines.append("}")
        st.graphviz_chart("\\n".join(dot_lines),use_container_width=True)
    except Exception as graphviz_error:
        st.warning(f"Fallback topology renderer unavailable: {graphviz_error}")
    # Always expose the actual adjacency data, even if a visual renderer is blank.
    edge_rows=[{"From":u,"To":v,"Relationship":G.edges[u,v].get("relation","connected")} for u,v in G.edges]
    with st.expander("View topology connections (accessible fallback)",expanded=True):
        st.dataframe(pd.DataFrame(edge_rows),use_container_width=True,hide_index=True)
    c1,c2,c3=st.columns(3)
    c1.metric("Graph nodes",G.number_of_nodes())
    c2.metric("Graph edges",G.number_of_edges())
    c3.metric("Connected components",nx.number_connected_components(G))
    st.caption("Traffic-source spokes terminate at the ASAI hub deliberately. The current reports do not reveal which pillar each source delivered viewers to.")
    st.dataframe(videos[["video_id","title","pillar","views"]],use_container_width=True,hide_index=True)

with tab2:
    st.subheader("Structural resilience indicators")
    r1,r2,r3,r4=st.columns(4)
    r1.metric("Pillar entropy",f"{entropy:.3f}",help="Normalized Shannon entropy over the supplied video sample; not a full-channel estimate unless all videos are uploaded.")
    r2.metric("Pillar HHI",f"{hhi:.3f}")
    r3.metric("Largest traffic source",f"{largest_traffic:.1%}")
    r4.metric("Subscribers / 1k views",f"{(154/total*1000):.3f}" if total else "n/a")
    left,right=st.columns(2)
    with left:
        st.plotly_chart(px.bar(pillar_views.reset_index(name="views"),x="pillar",y="views",title="Views by mapped pillar"),use_container_width=True)
    with right:
        st.plotly_chart(px.pie(traffic,names="source",values="views",title="Observed channel traffic-source mix",hole=.42),use_container_width=True)
    st.subheader("Daily channel trajectory")
    if not daily.empty and {"views","engagedViews"}.issubset(daily.columns):
        date_col="date" if "date" in daily else "day" if "day" in daily else None
        if date_col:
            daily[date_col]=pd.to_datetime(daily[date_col],errors="coerce")
            daily=daily.dropna(subset=[date_col]).sort_values(date_col)
            st.line_chart(daily.set_index(date_col)[["views","engagedViews"]])
            st.caption(f"{len(daily)} returned daily rows. Missing dates remain missing; no zero-fill is applied here.")
        else: st.warning("Daily report needs a date or day column.")
    else: st.warning("Daily time-series baseline is not available.")
    st.subheader("Exploratory dynamics estimate")
    if not daily.empty:
        cols=["views","engagedViews","subscribersGained"]
        if all(c in daily.columns for c in cols) and len(daily)>=16:
            X=daily[cols].apply(pd.to_numeric,errors="coerce").replace([np.inf,-np.inf],np.nan).interpolate(limit_direction="both").fillna(0).to_numpy(float)
            Z=(X-X.mean(0))/np.maximum(X.std(0),1e-8)
            J=np.linalg.lstsq(Z[:-1],Z[1:],rcond=None)[0].T
            rho=float(np.max(np.abs(np.linalg.eigvals(J))))
            st.metric("3-state exploratory spectral-radius proxy",f"{rho:.3f}")
            st.caption("This is a descriptive local linear fit to reach, engaged views and subscriber gains. It is not a causal or validated IRISSA six-state spectral radius.")
        else: st.info("Need at least 16 dated observations and daily views, engagedViews and subscribersGained.")
    st.caption("Do not interpret the six-video pillar entropy as the entire channel's diversity. Upload the full catalogue for a channel-wide estimate.")

with tab3:
    st.subheader("Node and traffic shock simulator")
    scenarios=["Shorts-feed views fall 40%","Top-three videos fall 50%","Mallanna & Friends pillar falls 50%","All traffic sources fall 25%"]
    choice=st.selectbox("Choose a disturbance",scenarios)
    base=total
    if choice.startswith("Shorts"):
        affected=float(traffic.loc[traffic.source.str.contains("shorts",case=False),"views"].sum()); loss=affected*.4
    elif choice.startswith("Top-three"):
        affected=float(videos.nlargest(3,"views").views.sum()); loss=affected*.5
    elif choice.startswith("Mallanna"):
        affected=float(videos.loc[videos.pillar=="Mallanna & Friends","views"].sum()); loss=affected*.5
    else:
        affected=base; loss=affected*.25
    retained=max(0,base-loss)
    a,b,c=st.columns(3)
    a.metric("Baseline views",f"{base:,.0f}")
    b.metric("Scenario loss",f"{loss:,.0f}",delta=f"-{loss/base:.1%}" if base else None)
    c.metric("Retained views",f"{retained:,.0f}")
    st.progress(min(max(retained/base if base else 0,0),1))
    st.caption("This is a one-step exposure calculation. Overlap between affected videos and traffic sources is unknown, so combined shocks are not added.")
    st.subheader("Single-node removal: graph connectivity")
    removable=[n for n in G.nodes if G.nodes[n]["kind"] in ("pillar","source")]
    selected=st.selectbox("Remove a node",removable,index=removable.index("Mallanna & Friends") if "Mallanna & Friends" in removable else 0)
    H=G.copy(); H.remove_node(selected)
    hub_reachable=nx.node_connected_component(H,hub) if hub in H else set()
    content_nodes=[n for n in H.nodes if H.nodes[n]["kind"] in ("pillar","video")]
    connected=float(sum(n in hub_reachable for n in content_nodes)/len(content_nodes)) if content_nodes else 0
    st.metric("Remaining content nodes connected to ASAI hub",f"{connected:.1%}")
    st.caption("This tests the authored topology, not measured audience substitution. The current graph is star-connected through the hub by design.")

with tab4:
    st.subheader("Data provenance and required fields")
    st.markdown(f"- Video data: **{video_mode}** ({len(videos)} rows).")
    st.markdown(f"- Traffic data: **{traffic_mode}** ({len(traffic)} rows).")
    st.markdown(f"- Daily data: **{daily_mode}** ({len(daily)} rows).")
    st.markdown("**Video CSV:** `video_id,title,pillar,views,engaged_views,subscribers_gained`")
    st.markdown("**Traffic CSV:** `source,views`")
    st.markdown("**Daily CSV:** `date,views,engagedViews,subscribersGained`")
    st.warning("The built-in video dataset contains only the six reported leading videos. The 90-day traffic report is channel-wide. Do not treat these different report scopes as a fully joined dataset.")
    st.download_button("Download video mapping template",pd.DataFrame(columns=["video_id","title","pillar","views","engaged_views","subscribers_gained"]).to_csv(index=False),"asai_video_mapping_template.csv","text/csv")
    st.download_button("Download current top-video sample",videos.to_csv(index=False),"asai_top_video_sample.csv","text/csv")

st.divider()
st.caption("ASAI • IRISSA-inspired observability prototype • No YouTube content, playlist or channel settings are modified by this dashboard.")


st.divider()


# ---------------------------------------------------------------------------
# YouTube Analytics-native Fortified Structural Resilience Index
# No Prometheus, server telemetry, or service-level metrics are required.
# ---------------------------------------------------------------------------
st.divider()
st.header("YouTube Analytics · Channel F-SRI")
st.caption("Channel resilience is measured from YouTube Studio analytics exports and the channel's video catalogue. No Prometheus dependency, server telemetry, or YouTube recommendation-system internals are used.")

with st.expander("Metric definition and boundaries",expanded=False):
    st.markdown("""
    **Channel F-SRI** is a weighted geometric composite of five YouTube-native dimensions:
    - Content portfolio diversity (25%)
    - Distribution diversity (20%)
    - Performance dynamics (25%)
    - Historical shock recovery (20%)
    - Audience sustainability (10%)

    Each dimension is normalized to [0,1]. The overall score is withheld if a required dimension is unavailable. This is a channel-level resilience index, not an infrastructure reliability score.
    
    Data sources: YouTube Studio Advanced Mode exports (video, daily, traffic source and audience reports). The dashboard does not assume access to private YouTube Analytics API credentials.
    """)

st.subheader("1 · Retrieved YouTube Studio data")
st.success("Daily analytics (82 returned observations) and traffic-source report (14 categories) are preloaded. No CSV upload is required.")
yt_catalogue=None
yt_daily=load_baseline()
yt_traffic=pd.DataFrame([
    ["NO_LINK_OTHER",59],["SUBSCRIBER",234],["YT_CHANNEL",8672],["YT_SEARCH",16072],
    ["RELATED_VIDEO",75],["YT_OTHER_PAGE",330],["EXT_URL",925],["PLAYLIST",155],
    ["NOTIFICATION",781],["SHORTS",355268],["HASHTAGS",71],["SOUND_PAGE",131],
    ["VIDEO_REMIXES",1],["SHORTS_CONTENT_LINKS",22]
],columns=["traffic_source","views"])
yt_audience=None

st.subheader("2 · Scoring targets")
a1,a2,a3=st.columns(3)
with a1:
    target_subs_per_1k=st.number_input("Subscriber conversion target / 1,000 views",min_value=0.01,value=1.0,step=0.1,key="yt_target_subs")
with a2:
    target_returning=st.number_input("Returning-viewer target (%)",min_value=0.1,max_value=100.0,value=30.0,step=1.0,key="yt_target_return")
with a3:
    recovery_window=st.number_input("Recovery window target (days)",min_value=1,value=14,step=1,key="yt_recovery_window")

def _norm_col(df, candidates):
    lookup={str(c).strip().lower().replace(" ","_").replace("-","_"):c for c in df.columns}
    for cand in candidates:
        key=cand.lower().replace(" ","_").replace("-","_")
        if key in lookup: return lookup[key]
    return None

def _num_col(df,candidates):
    col=_norm_col(df,candidates)
    return pd.to_numeric(df[col],errors="coerce") if col else None

def _clip01(v):
    return float(np.clip(float(v),0,1))

fsri={}
fsri_notes={}
fsri_gaps={}

# A. Content portfolio diversity: requires all seven pillars and complete video-level report.
if yt_catalogue is not None:
    vc=pd.read_csv(yt_catalogue)
    pcol=_norm_col(vc,["pillar","content pillar"])
    vcol=_norm_col(vc,["views","views (lifetime)"])
    idcol=_norm_col(vc,["video_id","video id","content","video title","title"])
    if pcol and vcol and idcol:
        vc["_views"]=pd.to_numeric(vc[vcol],errors="coerce")
        valid=vc.dropna(subset=["_views",pcol,idcol])
        valid=valid[valid._views>=0]
        if len(valid)==len(vc) and set(PILLARS).issubset(set(valid[pcol].astype(str))) and valid._views.sum()>0:
            shares=valid.groupby(pcol)._views.sum().reindex(PILLARS,fill_value=0)
            p=shares/shares.sum()
            pos=p[p>0]
            entropy=float(-(pos*np.log(pos)).sum()/np.log(7))
            hhi=float((p**2).sum())
            hhi_div=_clip01((1-hhi)/(1-1/7))
            top3=float(valid.nlargest(3,"_views")._views.sum()/valid._views.sum())
            fsri["Content portfolio diversity"]=0.5*entropy+0.25*hhi_div+0.25*(1-top3)
            fsri_notes["Content portfolio diversity"]=f"{len(valid)} videos; seven pillars; normalized entropy {entropy:.3f}; HHI {hhi:.3f}; top-three share {top3:.1%}."
        else: fsri_gaps["Content portfolio diversity"]="Need complete non-negative video rows, all seven ASAI pillar labels and non-zero views."
    else: fsri_gaps["Content portfolio diversity"]="Video export needs video_id/title, views and a manually mapped pillar column."
else: fsri_gaps["Content portfolio diversity"]="Complete video-to-pillar catalogue not yet retrieved; top-six sample is not a full portfolio census."

# B. Distribution diversity: measured from YouTube's own traffic-source report.
if yt_traffic is not None:
    tr=yt_traffic.copy() if isinstance(yt_traffic,pd.DataFrame) else pd.read_csv(yt_traffic)
    scol=_norm_col(tr,["traffic_source","traffic source","source"])
    tvcol=_norm_col(tr,["views"])
    if scol and tvcol:
        tr["_views"]=pd.to_numeric(tr[tvcol],errors="coerce")
        tr=tr.dropna(subset=["_views",scol])
        tr=tr[tr._views>=0]
        sums=tr.groupby(scol)._views.sum()
        if len(sums)>1 and sums.sum()>0:
            p=sums/sums.sum()
            ent=float(-(p[p>0]*np.log(p[p>0])).sum()/np.log(len(p)))
            hhi=float((p**2).sum())
            hhi_norm=_clip01((1-hhi)/(1-1/len(p))) if len(p)>1 else 0
            largest=float(p.max())
            fsri["Distribution diversity"]=0.6*ent+0.4*hhi_norm
            fsri_notes["Distribution diversity"]=f"{len(sums)} traffic-source categories; normalized entropy {ent:.3f}; largest source {largest:.1%}."
        else: fsri_gaps["Distribution diversity"]="Traffic-source report needs at least two non-zero categories."
    else: fsri_gaps["Distribution diversity"]="Traffic report needs traffic_source and views columns."
else: fsri_gaps["Distribution diversity"]="Upload the YouTube traffic-source report."

# C. Performance dynamics: multivariate one-step fit from daily views/watch time/engagement/subscribers.
if yt_daily is not None:
    dy=yt_daily.copy() if isinstance(yt_daily,pd.DataFrame) else pd.read_csv(yt_daily)
    dcol=_norm_col(dy,["date","day"])
    dvcol=_norm_col(dy,["views"])
    if dcol and dvcol:
        dy["_date"]=pd.to_datetime(dy[dcol],errors="coerce")
        dy["_views"]=pd.to_numeric(dy[dvcol],errors="coerce")
        metric_cols=[("_views","views")]
        for key,cands in [
            ("watch_time",["watch_time_minutes","estimated_minutes_watched","watch_time_hours"]),
            ("engaged",["engaged_views","engagedviews"]),
            ("subs_gained",["subscribers_gained","subscribers"]),
            ("subs_lost",["subscribers_lost"])
        ]:
            c=_norm_col(dy,list(cands))
            if c:
                vals=pd.to_numeric(dy[c],errors="coerce")
                if key=="watch_time" and "hours" in c.lower(): vals=vals*60
                dy["_"+key]=vals
                metric_cols.append(("_"+key,key))
        clean=dy.dropna(subset=["_date","_views"]).sort_values("_date")
        if len(clean)>=31 and clean["_date"].nunique()==len(clean):
            cols=[c for c,k in metric_cols if c in clean and clean[c].notna().sum()>=31]
            X=clean[cols].apply(pd.to_numeric,errors="coerce").replace([np.inf,-np.inf],np.nan).interpolate(limit_direction="both").fillna(0).to_numpy(float)
            # Log1p + standardization avoids raw views dominating the other metrics.
            X=np.log1p(np.maximum(X,0))
            sd=X.std(axis=0)
            Z=(X-X.mean(axis=0))/np.where(sd>1e-9,sd,1.0)
            if Z.shape[1]>=2:
                A=np.linalg.lstsq(np.column_stack([Z[:-1],np.ones(len(Z)-1)]),Z[1:],rcond=None)[0][:-1,:].T
                rho=float(np.max(np.abs(np.linalg.eigvals(A))))
                # Map rho to a conservative stability margin; this is a fitted persistence proxy.
                dyn=1.0 if rho<=0.70 else (1.0-rho)/0.30 if rho<1.0 else 0.0
                fsri["Performance dynamics"]=_clip01(dyn)
                fsri_notes["Performance dynamics"]=f"{len(clean)} daily rows; {Z.shape[1]} analytics series; exploratory fitted rho={rho:.3f}. Not a causal model."
            else: fsri_gaps["Performance dynamics"]="Need at least two usable daily metrics."
        else: fsri_gaps["Performance dynamics"]="Need at least 31 unique daily observations with valid dates and views."
    else: fsri_gaps["Performance dynamics"]="Daily export needs date and views."
else: fsri_gaps["Performance dynamics"]="Upload daily channel analytics."

# D. Historical shock recovery: infer observable declines and recovery in daily views.
if yt_daily is not None:
    # Recreate safely from the uploaded daily file in this scope.
    dy2=yt_daily.copy() if isinstance(yt_daily,pd.DataFrame) else pd.read_csv(yt_daily)
    dcol2=_norm_col(dy2,["date","day"]); dvcol2=_norm_col(dy2,["views"])
    if dcol2 and dvcol2:
        dy2["_date"]=pd.to_datetime(dy2[dcol2],errors="coerce")
        dy2["_views"]=pd.to_numeric(dy2[dvcol2],errors="coerce")
        dy2=dy2.dropna(subset=["_date","_views"]).sort_values("_date")
        if len(dy2)>=30:
            # Seven-day rolling mean; a shock is a 30%+ drop from the preceding 14-day peak.
            dy2["_roll"]=dy2["_views"].rolling(7,min_periods=3).mean()
            roll=dy2["_roll"].to_numpy(float)
            events=[]
            i=14
            while i<len(roll)-1:
                baseline=float(np.nanmax(roll[max(0,i-14):i]))
                if baseline>0 and roll[i]<=0.70*baseline:
                    target=0.90*baseline
                    recovered=None
                    for j in range(i+1,min(len(roll),i+int(recovery_window)+1)):
                        if np.isfinite(roll[j]) and roll[j]>=target:
                            recovered=j-i; break
                    events.append((baseline,float(roll[i]),recovered))
                    i+=max(1,int(recovery_window))
                else: i+=1
            if events:
                recovery_scores=[_clip01(1-(e[2] if e[2] is not None else recovery_window*2)/float(recovery_window)) for e in events]
                retained_scores=[_clip01(e[1]/e[0]) for e in events]
                fsri["Historical shock recovery"]=float(np.mean(0.6*np.array(recovery_scores)+0.4*np.array(retained_scores)))
                recovered_count=sum(e[2] is not None for e in events)
                fsri_notes["Historical shock recovery"]=f"{len(events)} historical ≥30% drawdown events; {recovered_count} recovered to 90% of prior baseline within observed window. Rule-based proxy, not causal attribution."
            else:
                fsri["Historical shock recovery"]=None
                fsri_gaps["Historical shock recovery"]="No qualifying historical 30% drawdown event detected; score withheld rather than treating no shock as perfect recovery."
        else: fsri_gaps["Historical shock recovery"]="Need at least 30 daily observations."
    else: fsri_gaps["Historical shock recovery"]="Daily export needs date and views."
else: fsri_gaps["Historical shock recovery"]="Upload daily analytics to estimate historical drawdown and recovery."

# E. Audience sustainability: subscribers per 1k views + returning-viewer share.
if yt_audience is not None:
    au=pd.read_csv(yt_audience)
    acols={}
    for k,cands in {
        "subs":["subscribers_gained","subscribers"],
        "views":["views"],
        "returning":["returning_viewers","returning viewers"],
        "total":["total_viewers","unique_viewers","unique viewers"]
    }.items():
        c=_norm_col(au,cands)
        if c: acols[k]=pd.to_numeric(au[c],errors="coerce")
    if {"subs","views","returning","total"}.issubset(acols):
        z=pd.DataFrame(acols).replace([np.inf,-np.inf],np.nan).dropna()
        z=z[(z.views>0)&(z.total>0)&(z.returning>=0)&(z.returning<=z.total)&(z.subs>=0)]
        if len(z)>0:
            conv=float(z.subs.sum()/z.views.sum()*1000)
            returning=float(z.returning.sum()/z.total.sum()*100)
            fsri["Audience sustainability"]=0.5*_clip01(conv/target_subs_per_1k)+0.5*_clip01(returning/target_returning)
            fsri_notes["Audience sustainability"]=f"{len(z)} audience rows; subscriber conversion {conv:.3f}/1k views; returning viewers {returning:.1f}%."
        else: fsri_gaps["Audience sustainability"]="Audience rows contain invalid or incomplete values."
    else: fsri_gaps["Audience sustainability"]="Audience report needs subscribers_gained, views, returning_viewers and total_viewers/unique_viewers."
else: fsri_gaps["Audience sustainability"]="Returning-viewer and total/unique-viewer series not yet retrieved."

st.subheader("3 · Channel F-SRI score and trend")
# A transparent available-evidence nowcast: score only dimensions actually measured.
available_names=[n for n in ["Distribution diversity","Performance dynamics","Historical shock recovery"] if fsri.get(n) is not None]
available_weights={"Distribution diversity":0.20,"Performance dynamics":0.25,"Historical shock recovery":0.20}
if available_names:
    wsum=sum(available_weights[n] for n in available_names)
    partial=100*np.exp(sum((available_weights[n]/wsum)*np.log(max(float(fsri[n]),1e-6)) for n in available_names))
    st.metric("Provisional F-SRI · available dimensions",f"{partial:.1f}/100")
    st.caption("Partial nowcast only; weights are renormalized across measured dimensions. It is not the full five-dimension Channel F-SRI.")
    st.write("Included: "+", ".join(available_names))
    st.write("Not yet included: content portfolio diversity (complete video/pillar census) and audience sustainability (returning-viewer series).")
else:
    st.warning("A score cannot be computed until at least one dimension is measurable.")

# Trend: rolling 30-observation views trajectory, with dates left as returned (no zero-fill).
dytrend=yt_daily.copy() if isinstance(yt_daily,pd.DataFrame) else pd.read_csv(yt_daily)
dc=_norm_col(dytrend,["date","day"]); vc=_norm_col(dytrend,["views"])
if dc and vc:
    dytrend["_date"]=pd.to_datetime(dytrend[dc],errors="coerce")
    dytrend["_views"]=pd.to_numeric(dytrend[vc],errors="coerce")
    dytrend=dytrend.dropna(subset=["_date","_views"]).sort_values("_date")
    dytrend["7-observation mean"]=dytrend["_views"].rolling(7,min_periods=3).mean()
    dytrend["30-observation mean"]=dytrend["_views"].rolling(30,min_periods=10).mean()
    st.plotly_chart(px.line(dytrend,x="_date",y=["_views","7-observation mean","30-observation mean"],title="ASAI daily views · observed trend"),use_container_width=True)
    st.caption(f"{len(dytrend)} returned daily rows. Missing dates are not filled with zero; moving averages are observation-based, not calendar-day averages.")
    st.dataframe(dytrend[["_date","_views","7-observation mean","30-observation mean"]].tail(20),use_container_width=True,hide_index=True)

st.subheader("4 · Dimension scorecard")
rows=[]
for name,weight in [("Content portfolio diversity",.25),("Distribution diversity",.20),("Performance dynamics",.25),("Historical shock recovery",.20),("Audience sustainability",.10)]:
    val=fsri.get(name)
    rows.append({"Dimension":name,"Weight":f"{weight:.0%}","Score":"Not measured" if val is None else f"{100*val:.1f}/100","Evidence":fsri_notes.get(name,fsri_gaps.get(name,""))})
st.dataframe(pd.DataFrame(rows),use_container_width=True,hide_index=True)
st.warning("The full five-dimension F-SRI remains withheld until all five dimensions have adequate evidence. The partial score above is a transparent interim indicator, not a substitute.")

st.subheader("4 · What YouTube analytics can and cannot tell us")
st.markdown("""
**Directly measurable:** views, engaged views, watch time, average view duration, subscribers gained/lost, impressions, CTR, traffic-source mix, video-level performance, returning/new/unique viewers, geography and device splits where Studio provides them.

**Derived channel indicators:** pillar concentration (after video-to-pillar mapping), source entropy, subscriber conversion, daily volatility, drawdown/recovery, publishing cadence and audience-return proxies.

**Not exposed as native channel analytics:** server latency, HTTP error rate, infrastructure saturation, YouTube recommendation-system internals, causal audience journeys between pillars, or true multivariate system stability without a validated time-series model. These are excluded rather than fabricated.
""")
st.caption("Channel F-SRI replaces the Prometheus-dependent service score in this dashboard. Live public video counters, if enabled elsewhere in the app, remain optional and are not required for the channel F-SRI.")


# ---------------------------------------------------------------------------
# Dual-speed YouTube resilience monitor: public live pulse + verified analytics
# ---------------------------------------------------------------------------
st.divider()
st.header("Live YouTube pulse · F-SRI nowcast")
st.caption("Public video counters are polled independently from private Studio analytics. The live score is a structural proxy, not the validated five-dimension Channel F-SRI.")

with st.expander("Connect public YouTube video statistics", expanded=True):
    st.write("Paste a YouTube Data API key. It is used only for public video statistics in this session and is not stored in the repository.")
    live_key = st.text_input("YouTube Data API key", type="password", key="asai_live_youtube_key")
    live_interval = st.selectbox("Polling interval", [30, 60], index=1, key="asai_live_interval")
    st.caption("The new videos:batchGetStats endpoint supports up to 50 public video IDs per request. This dashboard batches the IDs and polls only while this page is active.")
    
live_source = videos.copy()
if "video_id" in live_source.columns:
    live_source["video_id"] = live_source["video_id"].astype(str).str.strip()
    live_source = live_source[live_source["video_id"].str.fullmatch(r"[A-Za-z0-9_-]{11}", na=False)]
    live_source = live_source.drop_duplicates("video_id").head(200)
else:
    live_source = top_videos.copy()

@st.cache_data(ttl=15, show_spinner=False)
def _fetch_public_video_stats(api_key, video_ids):
    url = "https://youtube.googleapis.com/youtube/v3/videos:batchGetStats"
    rows = []
    for start in range(0, len(video_ids), 50):
        ids = video_ids[start:start+50]
        response = requests.get(
            url,
            params={"part": "id,snippet,statistics", "id": ",".join(ids), "key": api_key},
            timeout=20,
        )
        response.raise_for_status()
        payload = response.json()
        for item in payload.get("items", []):
            stats = item.get("statistics", {})
            rows.append({
                "video_id": item.get("id"),
                "views": int(stats.get("viewCount", 0)),
                "likes": int(stats.get("likeCount", 0)),
                "comments": int(stats.get("commentCount", 0)),
                "published_at": item.get("snippet", {}).get("publishTime"),
            })
    return rows

def _live_fscore(history):
    if len(history) < 3:
        return None, {}
    frame = pd.DataFrame(history)
    latest = frame.iloc[-1]
    active = latest[latest > 0]
    if len(active) == 0 or latest.sum() <= 0:
        return None, {}
    shares = active / active.sum()
    entropy = float(-(shares * np.log(shares)).sum() / np.log(max(2, len(latest))))
    breadth = float((latest > 0).sum() / max(1, len(latest)))
    rates = frame.diff().iloc[1:].clip(lower=0)
    total_rates = rates.sum(axis=1)
    mean_rate = float(total_rates.mean())
    cv = float(total_rates.std(ddof=0) / mean_rate) if mean_rate > 0 else 1.0
    stability = float(1 / (1 + cv))
    concentration = float(1 - shares.max())
    components = {
        "Live distribution entropy": float(np.clip(entropy, 0, 1)),
        "Active video breadth": float(np.clip(breadth, 0, 1)),
        "Velocity stability": float(np.clip(stability, 0, 1)),
        "Anti-concentration": float(np.clip(concentration, 0, 1)),
    }
    score = 100 * (0.35*components["Live distribution entropy"] +
                   0.25*components["Active video breadth"] +
                   0.25*components["Velocity stability"] +
                   0.15*components["Anti-concentration"])
    return float(score), components


# IRISSA APPROVAL-GATED ACTION ENGINE
import sqlite3, json, hashlib

CONTROL_DB = BASE / "irissa_control_room.db"
ACTIVE_EVENT_STATES = ("pending_approval", "executed")

def _control_db():
    conn = sqlite3.connect(str(CONTROL_DB), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("""CREATE TABLE IF NOT EXISTS control_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT, fingerprint TEXT NOT NULL,
        rule_id TEXT NOT NULL, severity TEXT NOT NULL, title TEXT NOT NULL,
        evidence TEXT NOT NULL, proposed_action TEXT NOT NULL, status TEXT NOT NULL,
        first_seen TEXT NOT NULL, last_seen TEXT NOT NULL,
        occurrences INTEGER NOT NULL DEFAULT 1, decision_by TEXT,
        decision_at TEXT, execution_result TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS control_audit (
        id INTEGER PRIMARY KEY AUTOINCREMENT, event_id INTEGER NOT NULL,
        timestamp TEXT NOT NULL, actor TEXT NOT NULL, operation TEXT NOT NULL,
        detail TEXT NOT NULL)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS control_rule_state (rule_id TEXT PRIMARY KEY, active_polls INTEGER NOT NULL DEFAULT 0, clear_polls INTEGER NOT NULL DEFAULT 0, last_observed TEXT NOT NULL)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS agent_runs (
        id INTEGER PRIMARY KEY AUTOINCREMENT, event_id INTEGER NOT NULL UNIQUE,
        status TEXT NOT NULL, plan_json TEXT NOT NULL, created_at TEXT NOT NULL,
        approved_at TEXT, completed_at TEXT, outcome TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS agent_tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT, run_id INTEGER NOT NULL,
        agent_role TEXT NOT NULL, task TEXT NOT NULL, status TEXT NOT NULL,
        result TEXT, created_at TEXT NOT NULL, completed_at TEXT)""")
    conn.commit()
    return conn

def _audit(conn, event_id, actor, operation, detail):
    conn.execute("INSERT INTO control_audit(event_id,timestamp,actor,operation,detail) VALUES(?,?,?,?,?)",
        (event_id, datetime.now(timezone.utc).isoformat(), actor, operation, str(detail)))

def _raise_control_event(rule_id, severity, title, evidence, proposed_action, context="channel"):
    now = datetime.now(timezone.utc).isoformat()
    fingerprint = hashlib.sha256((rule_id + "|" + context).encode()).hexdigest()
    conn = _control_db()
    conn.execute("""CREATE TABLE IF NOT EXISTS control_rule_state (
        fingerprint TEXT PRIMARY KEY, clear_polls INTEGER NOT NULL DEFAULT 0,
        active_polls INTEGER NOT NULL DEFAULT 0, last_evaluated TEXT NOT NULL)""")
    state = conn.execute("SELECT * FROM control_rule_state WHERE fingerprint=?", (fingerprint,)).fetchone()
    active_polls = (state["active_polls"] if state else 0) + 1
    conn.execute("""INSERT INTO control_rule_state(fingerprint,clear_polls,active_polls,last_evaluated)
        VALUES(?,0,?,?) ON CONFLICT(fingerprint) DO UPDATE SET
        clear_polls=0,active_polls=excluded.active_polls,last_evaluated=excluded.last_evaluated""",
        (fingerprint, active_polls, now))
    row = conn.execute("SELECT id FROM control_events WHERE fingerprint=? AND status IN ('pending_approval','executed') ORDER BY id DESC LIMIT 1",
        (fingerprint,)).fetchone()
    if row:
        conn.execute("UPDATE control_events SET last_seen=?, occurrences=occurrences+1, evidence=? WHERE id=?",
            (now, str(evidence), row["id"]))
        _audit(conn, row["id"], "system", "evidence_updated", evidence)
    else:
        cur = conn.execute("""INSERT INTO control_events
            (fingerprint,rule_id,severity,title,evidence,proposed_action,status,first_seen,last_seen)
            VALUES(?,?,?,?,?,?,?,?,?)""",
            (fingerprint,rule_id,severity,title,str(evidence),proposed_action,"pending_approval",now,now))
        _audit(conn, cur.lastrowid, "system", "event_created", title + "; " + str(evidence))
    conn.commit()
    conn.close()

def _rule_state(rule_id, active):
    now = datetime.now(timezone.utc).isoformat()
    conn = _control_db()
    row = conn.execute("SELECT active_polls,clear_polls FROM control_rule_state WHERE rule_id=?", (rule_id,)).fetchone()
    active_polls = (int(row["active_polls"])+1) if active and row else (1 if active else 0)
    clear_polls = 0 if active else ((int(row["clear_polls"])+1) if row else 1)
    conn.execute("""INSERT INTO control_rule_state(rule_id,active_polls,clear_polls,last_observed) VALUES(?,?,?,?) ON CONFLICT(rule_id) DO UPDATE SET active_polls=excluded.active_polls, clear_polls=excluded.clear_polls, last_observed=excluded.last_observed""", (rule_id,active_polls,clear_polls,now))
    conn.commit()
    conn.close()
    return active_polls,clear_polls

def _resolve_control_event(rule_id, context="monitored_sample"):
    # Recovery requires three consecutive successful evaluations without the trigger.
    fingerprint = hashlib.sha256((rule_id + "|" + context).encode()).hexdigest()
    conn = _control_db()
    conn.execute("""CREATE TABLE IF NOT EXISTS control_rule_state (
        fingerprint TEXT PRIMARY KEY, clear_polls INTEGER NOT NULL DEFAULT 0,
        active_polls INTEGER NOT NULL DEFAULT 0, last_evaluated TEXT NOT NULL)""")
    state = conn.execute("SELECT * FROM control_rule_state WHERE fingerprint=?", (fingerprint,)).fetchone()
    clear_polls = (state["clear_polls"] if state else 0) + 1
    active_polls = state["active_polls"] if state else 0
    now = datetime.now(timezone.utc).isoformat()
    conn.execute("""INSERT INTO control_rule_state(fingerprint,clear_polls,active_polls,last_evaluated)
        VALUES(?,?,?,?) ON CONFLICT(fingerprint) DO UPDATE SET
        clear_polls=excluded.clear_polls,last_evaluated=excluded.last_evaluated""",
        (fingerprint, clear_polls, active_polls, now))
    if clear_polls >= 3:
        rows = conn.execute("SELECT id,status FROM control_events WHERE fingerprint=? AND status IN ('pending_approval','executed')",
            (fingerprint,)).fetchall()
        for row in rows:
            conn.execute("UPDATE control_events SET status='resolved' WHERE id=?", (row["id"],))
            _audit(conn, row["id"], "system", "condition_recovered",
                   "Three consecutive successful evaluations showed the trigger had cleared.")
        conn.execute("UPDATE control_rule_state SET active_polls=0 WHERE fingerprint=?", (fingerprint,))
    conn.commit()
    conn.close()

def _agent_plan_for_event(event):
    """Deterministic supervised agent workflow planner; no external LLM or channel mutation."""
    plans = {
        "LIVE-REACH-DECLINE": [
            ("Observer","Confirm the velocity drop and record sample boundaries."),
            ("Diagnostician","Compare recent video-level deltas and identify contributors."),
            ("Strategist","Prepare two low-risk recovery experiments with success criteria."),
            ("Verifier","Define 24-hour and 72-hour checks against the pre-action baseline.")],
        "LIVE-BREAKOUT": [
            ("Observer","Identify the monitored video and quantify its velocity change."),
            ("Diagnostician","Compare pillar, format and historical performance; flag missing Studio evidence."),
            ("Strategist","Draft a related-content brief and non-publishing experiment."),
            ("Verifier","Specify follow-up checks; do not schedule or publish content.")],
        "LIVE-PILLAR-CONCENTRATION": [
            ("Observer","Record the pillar share of observed public-counter gains."),
            ("Diagnostician","Check sample coverage and catalogue mapping quality."),
            ("Strategist","Propose a second-pillar experiment without changing the calendar."),
            ("Verifier","Define a portfolio concentration check for the next review window.")],
        "LIVE-FSRI-DROP": [
            ("Observer","Capture proxy score and component values."),
            ("Diagnostician","Separate breadth, entropy, velocity-stability and data-quality effects."),
            ("Strategist","Prepare an investigation brief; validate against private Analytics."),
            ("Verifier","Require adequate subsequent observations before declaring recovery.")],
        "LIVE-TELEMETRY-HEALTH": [
            ("Observer","Record failure count, timestamp and sanitized error detail."),
            ("Diagnostician","Check quota, permission, endpoint and video-ID failure categories."),
            ("Strategist","Prepare a telemetry recovery checklist; never expose API credentials."),
            ("Verifier","Confirm three successful polls before closing the incident.")]}
    return plans.get(event["rule_id"], [
        ("Observer","Capture evidence and source limitations."),
        ("Diagnostician","Identify likely causes and unresolved evidence gaps."),
        ("Strategist","Prepare a reversible recommendation for owner review."),
        ("Verifier","Define measurable post-action checks.")])

def _ensure_agent_run(event_id):
    conn = _control_db()
    event = conn.execute("SELECT * FROM control_events WHERE id=?", (event_id,)).fetchone()
    if not event:
        conn.close()
        return None
    existing = conn.execute("SELECT id FROM agent_runs WHERE event_id=?", (event_id,)).fetchone()
    if existing:
        conn.close()
        return existing["id"]
    plan = _agent_plan_for_event(event)
    now = datetime.now(timezone.utc).isoformat()
    cur = conn.execute("INSERT INTO agent_runs(event_id,status,plan_json,created_at) VALUES(?,?,?,?)",
        (event_id,"awaiting_approval",json.dumps(plan),now))
    run_id = cur.lastrowid
    for role, task in plan:
        conn.execute("INSERT INTO agent_tasks(run_id,agent_role,task,status,created_at) VALUES(?,?,?,?,?)",
            (run_id,role,task,"proposed",now))
    _audit(conn,event_id,"orchestrator","agent_plan_created",
        json.dumps({"run_id":run_id,"agents":[x[0] for x in plan]}))
    conn.commit()
    conn.close()
    return run_id

def _agent_evidence_pack(event, role):
    """Build a traceable, rule-specific agent output from observed event evidence."""
    rule = event["rule_id"]
    common = {"event_id":event["id"],"rule_id":rule,"severity":event["severity"],
              "observed_evidence":event["evidence"],"provenance":"IRISSA event record / public-counter sample",
              "limitations":["Public counters are not YouTube Studio reach or traffic attribution.",
                             "Monitored catalogue is a sample, not necessarily the full channel."]}
    if role == "Observer":
        common["finding"] = "Event evidence captured without imputing missing values."
        common["data_quality"] = "Observed event payload; source limitations retained."
    elif role == "Diagnostician":
        diagnoses = {
            "LIVE-REACH-DECLINE":"Potential reduction in monitored sample velocity. Check whether the decline is broad-based or dominated by one video before attributing a cause.",
            "LIVE-BREAKOUT":"Potential breakout in the monitored sample. Validate the individual video, publication age and source mix in YouTube Studio.",
            "LIVE-PILLAR-CONCENTRATION":"Observed gains are concentrated in the mapped sample. Confirm pillar labels and catalogue coverage before changing portfolio allocation.",
            "LIVE-FSRI-DROP":"A live structural proxy has deteriorated. This is not a verified five-dimension F-SRI decline.",
            "LIVE-TELEMETRY-HEALTH":"Telemetry availability issue. Separate API quota/permission failures from invalid IDs, network errors and inaccessible videos."}
        common["diagnostic_hypothesis"] = diagnoses.get(rule,"Insufficient rule-specific evidence; manual investigation required.")
        common["confidence"] = "low-to-moderate until corroborated with authorized Studio analytics"
    elif role == "Strategist":
        options = {
            "LIVE-REACH-DECLINE":[
                {"experiment":"Compare last 7 days against prior 7 days by video and format","impact":"medium","confidence":"medium","risk":"low","success_metric":"Monitored views/minute and Studio views trend"},
                {"experiment":"Prepare two follow-up concepts from currently resilient pillars","impact":"medium","confidence":"low","risk":"low","success_metric":"Subscriber conversion and 7-day views per published video"}],
            "LIVE-BREAKOUT":[
                {"experiment":"Draft one related follow-up concept for owner review","impact":"medium","confidence":"medium","risk":"low","success_metric":"7-day views and subscribers gained"},
                {"experiment":"Compare breakout video traffic-source mix in Studio","impact":"high","confidence":"medium","risk":"low","success_metric":"Source mix and engaged views"}],
            "LIVE-PILLAR-CONCENTRATION":[
                {"experiment":"Test one underrepresented pillar with a comparable format","impact":"medium","confidence":"low","risk":"low","success_metric":"Pillar share of 7-day views and subscriber conversion"}],
            "LIVE-FSRI-DROP":[
                {"experiment":"Reconcile live proxy components with full catalogue and Studio exports","impact":"high","confidence":"high","risk":"low","success_metric":"Evidence completeness across all five F-SRI dimensions"}],
            "LIVE-TELEMETRY-HEALTH":[
                {"experiment":"Check API quota, credential permissions, endpoint and video IDs","impact":"high","confidence":"high","risk":"low","success_metric":"Three consecutive successful polls"}]}
        common["ranked_recommendations"] = options.get(rule,[{"experiment":"Collect missing evidence and review manually","impact":"unknown","confidence":"low","risk":"low","success_metric":"Evidence completeness"}])
        common["execution_boundary"] = "Recommendations only; no content is published and no channel configuration is changed."
    else:
        criteria = {
            "LIVE-REACH-DECLINE":"Compare post-intervention 24h/72h velocity with the pre-action baseline; do not claim recovery from one poll.",
            "LIVE-BREAKOUT":"Review the follow-up only after owner approval; compare 7-day views and subscriber conversion.",
            "LIVE-PILLAR-CONCENTRATION":"Reassess pillar concentration after a comparable observation window and verify catalogue mapping.",
            "LIVE-FSRI-DROP":"Require adequate data for all five dimensions before calling the full F-SRI recovered.",
            "LIVE-TELEMETRY-HEALTH":"Require three consecutive successful polls before resolving the telemetry incident."}
        common["verification_plan"] = criteria.get(rule,"Define a baseline and measurable post-action observation window.")
        common["verification_status"] = "pending_new_observations"
    return common

def _execute_agent_run(event_id):
    """Run supervised evidence, diagnosis, strategy and verification agents; no external side effects."""
    conn = _control_db()
    run = conn.execute("SELECT * FROM agent_runs WHERE event_id=?", (event_id,)).fetchone()
    event = conn.execute("SELECT * FROM control_events WHERE id=?", (event_id,)).fetchone()
    if not run or not event or run["status"] != "awaiting_approval":
        conn.close()
        return False
    now = datetime.now(timezone.utc).isoformat()
    tasks = conn.execute("SELECT * FROM agent_tasks WHERE run_id=? ORDER BY id", (run["id"],)).fetchall()
    outputs = {}
    for task in tasks:
        output = _agent_evidence_pack(event,task["agent_role"])
        outputs[task["agent_role"]] = output
        conn.execute("UPDATE agent_tasks SET status='completed',result=?,completed_at=? WHERE id=?",
            (json.dumps(output),now,task["id"]))
        _audit(conn,event_id,task["agent_role"],"agent_output_created",json.dumps(output))
    outcome = {"agents_completed":list(outputs.keys()),"recommendations":outputs.get("Strategist",{}).get("ranked_recommendations",[]),
               "verification":outputs.get("Verifier",{}).get("verification_plan"),
               "external_actions":"none"}
    conn.execute("UPDATE agent_runs SET status='completed',approved_at=?,completed_at=?,outcome=? WHERE id=?",
        (now,now,json.dumps(outcome),run["id"]))
    conn.commit()
    conn.close()
    return True

def _decide_control_event(event_id, decision):
    conn = _control_db()
    row = conn.execute("SELECT * FROM control_events WHERE id=?", (event_id,)).fetchone()
    if not row or row["status"] != "pending_approval":
        conn.close()
        return False
    now = datetime.now(timezone.utc).isoformat()
    if decision == "approve":
        result = {"type":"agent_workflow","title":row["title"],
                  "action":row["proposed_action"],"source_event":event_id,
                  "execution":"Approved internal multi-agent workflow; no external channel mutation."}
        conn.execute("UPDATE control_events SET status='executed',decision_by='dashboard_owner',decision_at=?,execution_result=? WHERE id=?",
            (now,json.dumps(result),event_id))
        _audit(conn,event_id,"dashboard_owner","approved_agent_workflow",json.dumps(result))
    elif decision == "dismiss":
        conn.execute("UPDATE control_events SET status='dismissed',decision_by='dashboard_owner',decision_at=? WHERE id=?",
            (now,event_id))
        _audit(conn,event_id,"dashboard_owner","dismissed","Owner rejected proposed action.")
    else:
        conn.close()
        return False
    conn.commit()
    conn.close()
    if decision == "approve":
        _execute_agent_run(event_id)
    return True

def _evaluate_live_rules(history, interval_seconds):
    # Rules operate only on successful public-counter snapshots from the monitored sample.
    # These are operational heuristics, not YouTube Studio reach or traffic-source metrics.
    if len(history) < 5:
        return
    totals = [sum(int(v) for v in snap.values()) for snap in history]
    velocities = [max(0, totals[i]-totals[i-1])*60.0/max(1,interval_seconds)
                  for i in range(1,len(totals))]
    if len(velocities) < 4:
        return

    baseline = float(np.median(velocities[:-1]))
    current = float(velocities[-1])
    rules = []

    # Three consecutive evaluations below half of a non-trivial baseline.
    if baseline >= 1.0 and current < 0.5*baseline:
        rules.append(("LIVE-REACH-DECLINE","high","Monitored view velocity has declined",
            f"Current {current:.2f} views/min is below 50% of preceding median {baseline:.2f} views/min. Sample: {len(history)} successful snapshots.",
            "Review video-level public-counter deltas, publishing cadence and recent content changes; prepare a recovery experiment for approval."))
    else:
        _resolve_control_event("LIVE-REACH-DECLINE")

    # Breakout requires two successive readings above 2.5x the preceding median.
    breakout = baseline >= 1.0 and current > 2.5*baseline
    previous_breakout = len(velocities) >= 2 and baseline >= 1.0 and velocities[-2] > 2.5*baseline
    if breakout and previous_breakout:
        rules.append(("LIVE-BREAKOUT","medium","Unusual monitored view-velocity increase",
            f"Current {current:.2f} views/min exceeds 2.5x preceding median {baseline:.2f} views/min for two successive intervals.",
            "Inspect the breakout video and topic; draft a related follow-up for owner review. Do not auto-publish."))
    else:
        _resolve_control_event("LIVE-BREAKOUT")

    latest, prior = history[-1], history[-2]
    increments = {k:max(0,int(latest.get(k,0))-int(prior.get(k,0))) for k in latest}
    increment_total = sum(increments.values())
    concentration = max(increments.values())/increment_total if increment_total else 0.0
    if increment_total >= 10 and concentration >= 0.80:
        pillar = max(increments, key=increments.get)
        rules.append(("LIVE-PILLAR-CONCENTRATION","medium","Growth is concentrated in one content pillar",
            f"{pillar} contributed {concentration:.0%} of the monitored sample's latest observed gain ({increment_total:,} views).",
            "Review portfolio exposure and identify a second pillar to test. This is pillar concentration, not Shorts-feed attribution."))
    else:
        _resolve_control_event("LIVE-PILLAR-CONCENTRATION")

    # The proxy is intentionally kept distinct from the verified five-dimension F-SRI.
    scores = [_live_fscore(history[:i])[0] for i in range(3,len(history)+1)]
    valid_scores = [x for x in scores if x is not None]
    if len(valid_scores) >= 3 and valid_scores[-3] - valid_scores[-1] >= 12:
        rules.append(("LIVE-FSRI-DROP","high","Live structural proxy deteriorated",
            f"Proxy fell {valid_scores[-3]-valid_scores[-1]:.1f} points across two successful poll intervals.",
            "Inspect breadth, distribution entropy and velocity stability; validate with private YouTube Analytics before intervention."))
    else:
        _resolve_control_event("LIVE-FSRI-DROP")

    for rule in rules:
        _raise_control_event(*rule, context="monitored_sample")


def _control_room_panel():
    st.subheader("Agentic metric-driven control room")
    st.caption("A supervised agent team turns metric events into evidence, diagnosis, an action plan and verification criteria. Owner approval gates execution.")
    conn = _control_db()
    pending = conn.execute("SELECT * FROM control_events WHERE status='pending_approval' ORDER BY CASE severity WHEN 'high' THEN 0 ELSE 1 END, first_seen DESC").fetchall()
    recent = conn.execute("SELECT * FROM control_events ORDER BY id DESC LIMIT 50").fetchall()
    audit = conn.execute("SELECT * FROM control_audit ORDER BY id DESC LIMIT 100").fetchall()
    counts = {x["status"]:x["n"] for x in conn.execute("SELECT status,COUNT(*) n FROM control_events GROUP BY status").fetchall()}
    conn.close()
    a,b,c,d,e = st.columns(5)
    a.metric("Awaiting approval",counts.get("pending_approval",0))
    b.metric("Internal actions",counts.get("executed",0))
    c.metric("Resolved",counts.get("resolved",0))
    d.metric("Dismissed",counts.get("dismissed",0))
    e.metric("All events",sum(counts.values()))

    with st.expander("IRISSA Evolution Engine · self-improvement loop", expanded=True):
        st.markdown("**Observe → Learn → Propose → Sandbox validate → Owner review → Promote → Measure → Roll back**")
        st.caption("Current mode: shadow learning. The engine learns from incident and audit history, creates bounded improvement proposals and validates safety invariants. It does not rewrite source code, change live thresholds or deploy itself.")
        st.caption("Self-maintenance cycle: inspect runtime → record health → learn from operational outcomes → propose a change → validate → request approval.")
        if st.button("Run IRISSA self-diagnostics",key="irissa_self_diagnostics"):
            conn=_control_db()
            diagnostic=run_self_diagnostics(conn)
            record_diagnostic_result(conn,diagnostic)
            _audit(conn,0,"EvolutionEngine","self_diagnostics",json.dumps(diagnostic["summary"]))
            conn.commit()
            conn.close()
            st.session_state["irissa_last_diagnostic"]=diagnostic
        diagnostic=st.session_state.get("irissa_last_diagnostic")
        if diagnostic:
            status=diagnostic["status"]
            if status=="healthy": st.success("IRISSA runtime checks passed.")
            else: st.error("IRISSA runtime checks detected failures.")
            st.json({"status":status,"summary":diagnostic["summary"],"checks":diagnostic["checks"]})

        conn = _control_db()
        ensure_evolution_schema(conn)
        evolution_rows = conn.execute("SELECT * FROM evolution_proposals ORDER BY id DESC LIMIT 20").fetchall()
        x1,x2,x3 = st.columns(3)
        x1.metric("Evolution proposals",conn.execute("SELECT COUNT(*) FROM evolution_proposals").fetchone()[0])
        x2.metric("Awaiting review",conn.execute("SELECT COUNT(*) FROM evolution_proposals WHERE status IN ('shadow','validated')").fetchone()[0])
        x3.metric("Approved for engineering",conn.execute("SELECT COUNT(*) FROM evolution_proposals WHERE status='approved_for_implementation'").fetchone()[0])
        conn.close()
        if st.button("Learn from incident history · generate proposals",key="irissa_evolve",type="primary"):
            conn=_control_db()
            ensure_evolution_schema(conn)
            ids,evidence=build_proposals(conn)
            record_observation(conn,"control_room","evolution_analysis",{"created_proposal_ids":ids,"evidence":evidence})
            _audit(conn,0,"EvolutionEngine","proposal_generation",json.dumps({"proposal_ids":ids,"sample_size":evidence["sample_size"]}))
            conn.commit()
            conn.close()
            if ids: st.success("Created "+str(len(ids))+" improvement proposal(s) in shadow mode.")
            else: st.info("No new proposal met the minimum evidence criteria. More operational history is needed.")
            st.rerun()
        conn=_control_db()
        ensure_evolution_schema(conn)
        proposals=conn.execute("SELECT * FROM evolution_proposals ORDER BY id DESC LIMIT 20").fetchall()
        conn.close()
        if proposals:
            for proposal in proposals:
                with st.container(border=True):
                    st.markdown("**Evolution candidate #"+str(proposal["id"])+" · "+proposal["title"]+"**")
                    st.caption(proposal["proposal_type"]+" · "+proposal["status"]+" · "+proposal["created_at"])
                    st.write(proposal["rationale"])
                    with st.expander("Evidence and candidate change"):
                        st.json({"evidence":json.loads(proposal["evidence_json"]),"candidate":json.loads(proposal["candidate_json"])})
                    if proposal["status"] in ("shadow","validated"):
                        if st.button("Run sandbox safety validation",key="validate_evo_"+str(proposal["id"])):
                            result=validate_proposal(proposal)
                            conn=_control_db()
                            conn.execute("UPDATE evolution_proposals SET validation_json=?,status=? WHERE id=?",
                                (json.dumps(result),"validated" if result["passed"] else "rejected",proposal["id"]))
                            _audit(conn,0,"EvolutionEngine","sandbox_validation",json.dumps({"proposal_id":proposal["id"],"result":result}))
                            conn.commit()
                            conn.close()
                            st.success("Safety checks passed." if result["passed"] else "Safety validation failed.")
                            st.json(result)
                            st.rerun()
                    if proposal["status"]=="validated" and proposal["validation_json"]:
                        st.caption("Validation is a safety check, not proof of improved performance.")
                        if st.button("Approve for engineering implementation",key="approve_evo_"+str(proposal["id"])):
                            conn=_control_db()
                            now=datetime.now(timezone.utc).isoformat()
                            conn.execute("UPDATE evolution_proposals SET status='approved_for_implementation',approved_by='dashboard_owner',approved_at=? WHERE id=?",
                                (now,proposal["id"]))
                            _audit(conn,0,"dashboard_owner","evolution_proposal_approved",
                                json.dumps({"proposal_id":proposal["id"],"note":"Approved for separate implementation review; no source or live policy changed."}))
                            conn.commit()
                            conn.close()
                            st.success("Approved for engineering implementation review. No code or live configuration has been changed.")
                            st.rerun()
        else:
            st.info("No evolution proposals yet. Generate one after IRISSA has accumulated enough incident history.")
        st.warning("Hard boundary: the engine may learn and propose autonomously, but source-code changes, active policy promotion and production deployment require a reviewed change set, regression evidence and explicit owner approval. Rollback is mandatory.")
    if pending:
        for ev in pending:
            with st.container(border=True):
                st.markdown("**" + ev["title"] + "**")
                st.caption(ev["severity"].upper()+" · "+ev["rule_id"]+" · Event #"+str(ev["id"])+" · "+str(ev["occurrences"])+" successful poll(s)")
                st.write("Evidence: " + ev["evidence"])
                st.write("Proposed action: " + ev["proposed_action"])
                run_id = _ensure_agent_run(ev["id"])
                conn = _control_db()
                agent_tasks = conn.execute("SELECT agent_role,task,status FROM agent_tasks WHERE run_id=? ORDER BY id", (run_id,)).fetchall()
                conn.close()
                st.markdown("**Agent plan** · Observer → Diagnostician → Strategist → Verifier")
                st.dataframe(pd.DataFrame([dict(x) for x in agent_tasks]),use_container_width=True,hide_index=True)
                st.caption("Approval runs evidence, diagnosis, ranked recommendations and verification planning. This version uses deterministic specialist agents; no external LLM is called.")
                left,right = st.columns(2)
                if left.button("Approve internal action",key="approve_"+str(ev["id"]),type="primary",use_container_width=True):
                    if _decide_control_event(ev["id"],"approve"):
                        st.success("Approved. The four specialist agents completed their evidence, diagnosis, recommendation and verification outputs. No external channel change was made.")
                        st.rerun()
                if right.button("Dismiss",key="dismiss_"+str(ev["id"]),use_container_width=True):
                    _decide_control_event(ev["id"],"dismiss")
                    st.info("Dismissed and recorded in the audit ledger.")
                    st.rerun()
    else:
        st.info("No actions awaiting approval.")
    conn = _control_db()
    completed_runs = conn.execute("SELECT r.*,e.title,e.rule_id FROM agent_runs r JOIN control_events e ON e.id=r.event_id ORDER BY r.id DESC LIMIT 20").fetchall()
    conn.close()
    with st.expander("Agent workbench · completed runs", expanded=False):
        if completed_runs:
            for run in completed_runs:
                st.markdown("**Run #"+str(run["id"])+" · "+run["title"]+"**")
                st.caption(run["rule_id"]+" · "+run["status"]+" · "+str(run["completed_at"] or "not completed"))
                conn = _control_db()
                tasks = conn.execute("SELECT agent_role,result FROM agent_tasks WHERE run_id=? ORDER BY id",(run["id"],)).fetchall()
                conn.close()
                for task in tasks:
                    with st.expander(task["agent_role"]+" agent output",expanded=False):
                        try:
                            st.json(json.loads(task["result"] or "{}"))
                        except Exception:
                            st.write(task["result"])
        else:
            st.info("No completed agent workflows yet.")
    with st.expander("Event history and audit ledger", expanded=False):
        if recent:
            event_df = pd.DataFrame([{"Event":x["id"],"Rule":x["rule_id"],"Severity":x["severity"],"Status":x["status"],
                "Occurrences":x["occurrences"],"First seen":x["first_seen"],"Last seen":x["last_seen"],
                "Decision":x["decision_by"] or "—","Proposed action":x["proposed_action"]} for x in recent])
            st.dataframe(event_df,use_container_width=True,hide_index=True)
            st.download_button("Export event history CSV",event_df.to_csv(index=False),"irissa_events.csv","text/csv")
        if audit:
            audit_df = pd.DataFrame([dict(x) for x in audit])
            st.dataframe(audit_df,use_container_width=True,hide_index=True)
            st.download_button("Export audit ledger CSV",audit_df.to_csv(index=False),"irissa_audit.csv","text/csv")
    st.info("Lifecycle: detected → pending approval → approved/internal action or dismissed → resolved after recovery. Rules require two consecutive positive polls to open an incident; repeated evidence updates the active event. Recovery requires three consecutive successful clear polls.")
    st.warning("Safeguards: no auto-publishing, playlist edits, channel-setting changes or external actions; missing data is not zero; public counters are sample-level; proxy scores are not the verified five-dimension F-SRI. SQLite audit storage is local to the Render instance and may reset on redeploy/restart unless a persistent disk is configured. Export the CSV ledger for retention.")

def _record_poll_health(success, detail=""):
    rule_id = "LIVE-TELEMETRY-HEALTH"
    active_polls, clear_polls = _rule_state(rule_id, not success)
    if not success and active_polls >= 3:
        _raise_control_event(rule_id,"high","YouTube telemetry polling is failing",
            f"Three or more consecutive poll failures. Latest detail: {detail[:300]}",
            "Check API quota, key permissions, endpoint availability and monitored video IDs; missing telemetry is not zero.",
            context="youtube_public_poll")
    elif success and clear_polls >= 3:
        _resolve_control_event(rule_id,context="youtube_public_poll")

@st.fragment(run_every=live_interval)
def _live_pulse_panel():
    if not live_key:
        st.info("Add an API key above to activate public-counter polling. No live values are fabricated.")
        return
    ids = live_source["video_id"].tolist()
    if not ids:
        st.warning("No valid 11-character video IDs are available. Upload a video catalogue with video_id and pillar columns.")
        return
    try:
        rows = _fetch_public_video_stats(live_key, tuple(ids))
        if not rows:
            st.warning("The API returned no accessible public video statistics for these IDs.")
            return
        _record_poll_health(True)
        stats = pd.DataFrame(rows)
        enriched = live_source.merge(stats, on="video_id", how="inner", suffixes=("_catalogue", "_live"))
        enriched["pillar"] = enriched["pillar"].fillna("Needs review") if "pillar" in enriched else "Unmapped"
        enriched["title"] = enriched["title"].fillna(enriched["video_id"]) if "title" in enriched else enriched["video_id"]
        now = datetime.now(timezone.utc).isoformat()
        live_views_col = "views_live" if "views_live" in enriched.columns else "views"
        snapshot = enriched.groupby("pillar")[live_views_col].sum()
        snapshot = snapshot.reindex(sorted(set(PILLARS).union(snapshot.index)), fill_value=0)
        state_key = "asai_live_snapshots"
        if state_key not in st.session_state:
            st.session_state[state_key] = []
        previous = st.session_state[state_key][-1]["counts"] if st.session_state[state_key] else {}
        counts = {str(k): int(v) for k, v in snapshot.items()}
        deltas = {k: max(0, counts.get(k, 0)-int(previous.get(k, counts.get(k, 0)))) for k in counts}
        st.session_state[state_key].append({"timestamp": now, "counts": counts, "deltas": deltas})
        st.session_state[state_key] = st.session_state[state_key][-20:]
        history = [x["counts"] for x in st.session_state[state_key]]
        _evaluate_live_rules(history, live_interval)
        score, parts = _live_fscore(history)
        total_views = int(stats["views"].sum())
        m1,m2,m3,m4 = st.columns(4)
        m1.metric("Monitored videos", f"{len(stats):,}")
        m2.metric("Current public views", f"{total_views:,}")
        m3.metric("Latest observed view delta", f"+{sum(deltas.values()):,}")
        m4.metric("F-SRI live proxy", "Warming up" if score is None else f"{score:.1f}/100")
        st.caption(f"Last successful poll: {now} · {len(st.session_state[state_key])}/20 snapshots · refresh target {live_interval}s")
        if score is None:
            st.info("Collect at least three successful polls before displaying a live proxy.")
        else:
            st.progress(float(np.clip(score/100, 0, 1)))
            st.dataframe(pd.DataFrame([{"Component":k,"Score":f"{v*100:.1f}/100"} for k,v in parts.items()]), use_container_width=True, hide_index=True)
        # The merge creates views_catalogue and views_live when the catalogue
        # already contains a views column. Normalize explicitly for chart/table use.
        live_views_col = "views_live" if "views_live" in enriched.columns else "views"
        enriched["current_public_views"] = pd.to_numeric(enriched[live_views_col], errors="coerce").fillna(0)
        st.markdown("### Live FEM content cluster")
        st.caption("Live public counters from the YouTube Data API, grouped by the current video-to-pillar catalogue mapping. Node size and color reflect current public views; edges show editorial membership, not viewer journeys.")
        cluster = nx.Graph()
        cluster.add_node("ASAI LIVE", kind="hub")
        for pillar in PILLARS:
            cluster.add_node(pillar, kind="pillar")
            cluster.add_edge("ASAI LIVE", pillar)
        for _, item in enriched.iterrows():
            vid = str(item.video_id)
            pillar = str(item.pillar)
            if pillar not in cluster:
                cluster.add_node(pillar, kind="pillar")
                cluster.add_edge("ASAI LIVE", pillar)
            cluster.add_node(vid, kind="video", title=str(item.title), views=int(item.current_public_views))
            cluster.add_edge(pillar, vid)
        cluster_pos = nx.spring_layout(cluster, seed=41, k=0.9, iterations=100)
        cluster_ex=[]; cluster_ey=[]
        for u,v in cluster.edges:
            cluster_ex += [cluster_pos[u][0],cluster_pos[v][0],None]
            cluster_ey += [cluster_pos[u][1],cluster_pos[v][1],None]
        cluster_edge_trace=go.Scatter(x=cluster_ex,y=cluster_ey,mode="lines",
            line=dict(color="rgba(148,163,184,.55)",width=1.4),hoverinfo="none")
        cluster_nodes=list(cluster.nodes)
        cluster_views=[cluster.nodes[n].get("views",0) for n in cluster_nodes]
        cluster_max=max(cluster_views) if cluster_views else 1
        cluster_sizes=[32 if cluster.nodes[n]["kind"]=="hub" else 20 if cluster.nodes[n]["kind"]=="pillar"
            else 10+18*np.sqrt(cluster.nodes[n].get("views",0)/max(cluster_max,1)) for n in cluster_nodes]
        cluster_colors=[-1 if cluster.nodes[n]["kind"]!="video" else cluster.nodes[n].get("views",0) for n in cluster_nodes]
        cluster_text=["ASAI LIVE" if cluster.nodes[n]["kind"]=="hub" else n if cluster.nodes[n]["kind"]=="pillar"
            else cluster.nodes[n].get("title",n)[:28] for n in cluster_nodes]
        cluster_hover=["ASAI live content universe" if cluster.nodes[n]["kind"]=="hub" else
            f"Editorial pillar: {n}" if cluster.nodes[n]["kind"]=="pillar" else
            f"{cluster.nodes[n].get('title',n)}<br>Pillar: {cluster.nodes[n].get('pillar','Unmapped')}<br>Current public views: {cluster.nodes[n].get('views',0):,}"
            for n in cluster_nodes]
        cluster_trace=go.Scatter(x=[cluster_pos[n][0] for n in cluster_nodes],
            y=[cluster_pos[n][1] for n in cluster_nodes],mode="markers+text",text=cluster_text,
            textposition="top center",textfont=dict(size=9,color="#243247"),hovertext=cluster_hover,
            hoverinfo="text",marker=dict(size=cluster_sizes,color=cluster_colors,colorscale="Viridis",
                showscale=True,colorbar=dict(title="Public views",thickness=12),
                symbol=["diamond" if cluster.nodes[n]["kind"]=="hub" else
                    "square" if cluster.nodes[n]["kind"]=="pillar" else "circle" for n in cluster_nodes],
                line=dict(width=1,color="white")))
        cluster_fig=go.Figure([cluster_edge_trace,cluster_trace])
        cluster_fig.update_layout(height=620,margin=dict(l=10,r=10,t=15,b=10),
            paper_bgcolor="white",plot_bgcolor="white",font=dict(color="#243247"),
            showlegend=False,xaxis=dict(visible=False),yaxis=dict(visible=False))
        st.plotly_chart(cluster_fig,use_container_width=True,config={"responsive":True},key="asai_live_fem_cluster")
        pillar_live=enriched.groupby("pillar",as_index=False)["current_public_views"].sum().sort_values("current_public_views",ascending=False)
        st.dataframe(pillar_live,use_container_width=True,hide_index=True)
        for metric in ["likes","comments"]:
            if metric not in enriched.columns:
                enriched[metric] = 0
        view_chart = enriched.sort_values("current_public_views", ascending=False).head(20)
        st.plotly_chart(px.bar(view_chart, x="title", y="current_public_views", color="pillar", title="Current public views by monitored video"), use_container_width=True, config={"responsive":True})
        display_cols=["video_id","title","pillar","current_public_views","likes","comments"]
        st.dataframe(enriched[display_cols].sort_values("current_public_views",ascending=False), use_container_width=True, hide_index=True)
        hist_rows=[]
        for item in st.session_state[state_key]:
            for pillar, value in item["counts"].items():
                hist_rows.append({"timestamp":item["timestamp"],"pillar":pillar,"public_views":value})
        if hist_rows:
            hist_df=pd.DataFrame(hist_rows)
            st.plotly_chart(px.line(hist_df, x="timestamp", y="public_views", color="pillar", title="Monitored public-view counter history"), use_container_width=True)
            st.download_button("Download live poll history CSV", pd.DataFrame([{"timestamp":x["timestamp"],"pillar":p,"public_views":v,"view_delta":x["deltas"].get(p,0)} for x in st.session_state[state_key] for p,v in x["counts"].items()]).to_csv(index=False), "asai_live_poll_history.csv", "text/csv")
        st.warning("Public view counts include co-views and are not engaged views. This panel cannot see Shorts-feed attribution, unique/returning viewers, watch time or private Studio metrics. Session history resets when the session/server restarts; export it to retain a copy.")
    except requests.HTTPError as exc:
        detail = exc.response.text[:500] if exc.response is not None else str(exc)
        _record_poll_health(False,detail)
        st.error(f"YouTube API request failed: {detail}")
    except Exception as exc:
        _record_poll_health(False,str(exc))
        st.error(f"Live polling unavailable: {exc}")

_live_pulse_panel()

st.divider()
_control_room_panel()

if st.session_state.get("irissa_analytics_audit_pending"):
    report_for_audit = st.session_state.get("irissa_analytics_report",{})
    conn = _control_db()
    _audit(conn,0,"AnalyticsAgent","report_retrieval",
        json.dumps({"connected":report_for_audit.get("connected",False),"period":report_for_audit.get("period"),
                    "source":report_for_audit.get("source"),"error":report_for_audit.get("error")}))
    conn.commit()
    conn.close()
    st.session_state["irissa_analytics_audit_pending"] = False

st.caption("Verified Channel F-SRI remains in the YouTube Analytics section above and requires processed private Analytics data. The live proxy is intentionally separate.")
