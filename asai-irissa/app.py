import streamlit as st
import pandas as pd
import numpy as np
import networkx as nx
import plotly.graph_objects as go
import plotly.express as px
from pathlib import Path

st.set_page_config(page_title="ASAI | Network Resilience Observatory", page_icon="🕸️", layout="wide")
PILLARS = ["Mallanna & Friends","Hyderabad Diaries","Stories of Bharat","Anbin Kanakku Puththagam","Music & Poetry","Science Lab","Goodwill Economics"]
BASE = Path(__file__).parent
st.title("ASAI Network Resilience Observatory")
st.caption("ASAI content universe • graph topology • audience distribution • structural stress testing")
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
    st.header("Data controls")
    video_file=st.file_uploader("Video-level analytics CSV",type="csv",help="Required: video_id, title, pillar, views. Optional: engaged_views, subscribers_gained.")
    traffic_file=st.file_uploader("Traffic-source CSV",type="csv",help="Required: source, views.")
    daily_file=st.file_uploader("Daily analytics CSV",type="csv",help="Required: date or day, views, engagedViews, subscribersGained.")
    golden_file=st.file_uploader("Four-golden-signals telemetry CSV",type="csv",help="Required columns: timestamp, latency_ms, error_rate_pct, saturation_pct. Traffic is measured from live view-counter deltas.")
    st.caption("CSV uploads are processed in this session only; no data is sent to YouTube.")
    st.divider()
    st.markdown("**Pillar taxonomy**")
    st.caption("Seven editorial pillars. Unclassified videos should be reviewed rather than force-assigned.")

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
golden=pd.read_csv(golden_file) if golden_file else pd.DataFrame()
if not golden.empty:
    required_golden={"latency_ms","error_rate_pct","saturation_pct"}
    if not required_golden.issubset(golden.columns):
        st.error("Golden-signals CSV requires latency_ms, error_rate_pct and saturation_pct (timestamp recommended).")
        st.stop()
    for c in ["latency_ms","error_rate_pct","saturation_pct"]:
        golden[c]=pd.to_numeric(golden[c],errors="coerce")
    golden=golden.dropna(subset=["latency_ms","error_rate_pct","saturation_pct"])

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

# KPI cards
k1,k2,k3,k4,k5=st.columns(5)
k1.metric("90-day channel views",f"{total:,.0f}")
k2.metric("Engaged views (daily report)",f"{int(daily['engagedViews'].sum()):,}" if "engagedViews" in daily else "n/a")
k3.metric("Net subscribers", "+154",help="90-day baseline report: +179 gained, 25 lost")
k4.metric("Shorts-feed share",f"{shorts_share:.1%}")
k5.metric("Top-3 video share", "50.6%",help="Measured in the 90-day top-video report; sample concentration indicator")

tab1,tab2,tab3,tab4=st.tabs(["Network topology","Resilience analytics","Stress laboratory","Data & methodology"])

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
    fig.update_layout(height=720,showlegend=False,margin=dict(l=5,r=5,t=20,b=5),paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",xaxis=dict(visible=False),yaxis=dict(visible=False))
    st.plotly_chart(fig,use_container_width=True)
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
st.header("Live traffic pulse")
st.caption("Near-live public video-counter polling. This observes video view-count changes, not YouTube Shorts-feed source attribution or viewer journeys. Google may cache or delay counters.")
api_key=st.sidebar.text_input("YouTube Data API key",type="password",help="Use a restricted API key with YouTube Data API v3 enabled. It stays in this Streamlit session and is not saved.")
poll_ids=videos[["video_id","title","pillar"]].drop_duplicates("video_id").head(50).copy()
st.caption(f"Monitoring {len(poll_ids)} video nodes. Add the full catalogue CSV above to monitor more videos (up to 50 in this view).")
if not api_key:
    st.info("Enter a YouTube Data API v3 key in the sidebar to activate public-counter polling. Without a key, the live panel remains inactive rather than fabricating traffic.")
else:
    import requests, time
    @st.fragment(run_every="60s")
    def live_pulse():
        ids=poll_ids.video_id.astype(str).tolist()
        try:
            response=requests.get("https://www.googleapis.com/youtube/v3/videos",
                params={"part":"statistics","id":",".join(ids),"key":api_key},timeout=15)
            response.raise_for_status()
            payload=response.json()
            counts={item["id"]:int(item.get("statistics",{}).get("viewCount",0)) for item in payload.get("items",[])}
            now=time.time()
            previous=st.session_state.get("asai_live_counts",{})
            deltas={vid:max(0,counts.get(vid,0)-previous.get(vid,counts.get(vid,0))) for vid in ids}
            st.session_state["asai_live_counts"]=counts
            st.session_state["asai_live_seen_at"]=now
            st.session_state["asai_live_deltas"]=deltas
            frame=poll_ids.copy()
            frame["views_now"]=frame.video_id.map(counts).fillna(0).astype(int)
            frame["new_views_this_poll"]=frame.video_id.map(deltas).fillna(0).astype(int)
            pillar_pulse=frame.groupby("pillar",as_index=False).agg(new_views=("new_views_this_poll","sum"),views_now=("views_now","sum"),videos=("video_id","count"))
            total_delta=int(frame.new_views_this_poll.sum())
            history=st.session_state.get("asai_sri_history",[])
            pillar_delta={str(row["pillar"]):int(row["new_views"]) for _,row in pillar_pulse.iterrows()}
            history.append({"time":now,"total_delta":total_delta,"pillar_delta":pillar_delta})
            history=history[-20:]
            st.session_state["asai_sri_history"]=history
            rates=np.array([h["total_delta"] for h in history],dtype=float)
            st.subheader("Four golden signals | live channel SRI")
            traffic_rate=float(total_delta) # new views per polling interval (nominally 60s)
            if len(history)>=3:
                baseline_rate=float(np.median(rates[:-1])) if len(rates)>1 else 0.0
                traffic_health=float(np.clip(1.0-abs(traffic_rate-baseline_rate)/max(4.0*baseline_rate,1.0),0,1))
            else:
                baseline_rate=0.0
                traffic_health=None
            if not golden.empty:
                latest=golden.iloc[-1]
                latency_ms=float(latest["latency_ms"])
                error_pct=float(latest["error_rate_pct"])
                saturation_pct=float(latest["saturation_pct"])
                latency_health=float(np.clip(1.0-latency_ms/10000.0,0,1))
                error_health=float(np.clip(1.0-error_pct/5.0,0,1))
                saturation_health=float(np.clip(1.0-saturation_pct/100.0,0,1))
            else:
                latency_ms=error_pct=saturation_pct=None
                latency_health=error_health=saturation_health=None
            signals=[
                ("Traffic",traffic_rate,traffic_health,"new views / poll"),
                ("Latency",latency_ms,latency_health,"ms; requires supplied telemetry"),
                ("Errors",error_pct,error_health,"%; requires supplied telemetry"),
                ("Saturation",saturation_pct,saturation_health,"%; requires supplied telemetry")
            ]
            cols=st.columns(4)
            for col,(name,value,health,unit) in zip(cols,signals):
                if value is None:
                    col.metric(name,"Not observed")
                elif name=="Traffic":
                    col.metric(name,f"{value:.0f}",help=unit)
                elif name=="Latency":
                    col.metric(name,f"{value:.0f} ms",help=unit)
                else:
                    col.metric(name,f"{value:.2f}%",help=unit)
            if all(x is not None for x in [traffic_health,latency_health,error_health,saturation_health]):
                sri_live=100.0*np.mean([traffic_health,latency_health,error_health,saturation_health])
                strain_live=100.0-sri_live
                s1,s2=st.columns(2)
                s1.metric("Four-signal SRI",f"{sri_live:.1f}/100")
                s2.metric("Channel strain",f"{strain_live:.1f}/100")
                st.progress(float(np.clip(sri_live/100.0,0,1)))
                st.session_state["asai_sri_last"]={"sri":sri_live,"strain":strain_live,"time":now}
                st.caption("Provisional equal-weight SRI: mean of four normalized signal-health scores. Thresholds: latency 10,000 ms; error rate 5%; saturation 100%; traffic deviation from rolling poll baseline. Tune these to channel-specific SLOs. This is not a validated spectral-radius SRI.")
            else:
                st.warning("A complete four-golden-signals SRI is not yet measurable. Live traffic is observed, but latency, error rate and saturation telemetry have not been supplied. The dashboard will not substitute engagement or view concentration and call them service errors or capacity saturation.")
            st.caption("Traffic uses public video-counter deltas. Latency, errors and saturation require actual telemetry uploaded in the sidebar; YouTube public view counters do not expose these three signals.")
            a,b,c=st.columns(3)
            a.metric("New views since prior poll",f"{total_delta:,}")
            b.metric("Monitored public views",f"{int(frame.views_now.sum()):,}")
            c.metric("Video nodes polled",len(counts))
            st.caption("First poll establishes the baseline; deltas become meaningful from the second successful poll. Refresh interval: 60 seconds.")
            fig=go.Figure()
            maxv=max(1,int(pillar_pulse.new_views.max()) if len(pillar_pulse) else 1)
            for _,row in pillar_pulse.iterrows():
                fig.add_trace(go.Scatter(x=[0,float(row.new_views)],y=[row.pillar,row.pillar],mode="lines+markers",
                    line=dict(width=5+16*float(row.new_views)/maxv),marker=dict(size=[8,14],color=["#64748b","#22c55e"]),
                    name=row.pillar,hovertemplate=f"{row.pillar}<br>New views: {int(row.new_views):,}<br>Current views: {int(row.views_now):,}<extra></extra>"))
            fig.update_layout(title="Incoming view-count pulse by mapped pillar",height=380,showlegend=False,xaxis_title="New views since previous poll",paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig,use_container_width=True)
            st.dataframe(frame[["title","pillar","views_now","new_views_this_poll"]].sort_values("new_views_this_poll",ascending=False),use_container_width=True,hide_index=True)
            st.session_state["asai_live_last_error"]=None
        except Exception as exc:
            st.session_state["asai_live_last_error"]=str(exc)
            st.error(f"Live polling failed: {exc}")
    live_pulse()


# Prometheus-backed live four-golden-signals SRI
import os
st.divider()
st.header("Prometheus live SRI | four golden signals")
st.caption("Queries your Prometheus HTTP API every 30 seconds. Configure the endpoint and PromQL to match your instrumentation. This is an operational SRI proxy, not a YouTube Analytics feed.")
with st.sidebar:
    st.divider()
    st.subheader("Prometheus connection")
    prom_url=st.text_input("Prometheus base URL",value=os.getenv("PROMETHEUS_URL",""),placeholder="https://prometheus.example.com")
    prom_token=os.getenv("PROMETHEUS_BEARER_TOKEN","")
    st.caption("Bearer token is read from Render environment variables; it is never displayed.")
    st.subheader("PromQL queries")
    q_traffic=st.text_input("Traffic (requests/sec)",value='sum(rate(http_requests_total[5m]))')
    q_latency=st.text_input("Latency (p95 seconds)",value='histogram_quantile(0.95, sum(rate(http_request_duration_seconds_bucket[5m])) by (le))')
    q_errors=st.text_input("Errors (%)",value='100 * sum(rate(http_requests_total{status=~"5.."}[5m])) / clamp_min(sum(rate(http_requests_total[5m])), 1)')
    q_saturation=st.text_input("Saturation (%)",value='100 * (1 - avg(rate(node_cpu_seconds_total{mode="idle"}[5m])))')
    st.subheader("SLO thresholds")
    latency_limit=st.number_input("p95 latency limit (ms)",min_value=1.0,value=1000.0,step=100.0)
    error_limit=st.number_input("Error-rate limit (%)",min_value=0.01,value=1.0,step=0.1)
    saturation_limit=st.number_input("Saturation limit (%)",min_value=1.0,max_value=100.0,value=80.0,step=5.0)

if not prom_url.strip():
    st.info("Add PROMETHEUS_URL in Render Environment (or enter the endpoint in the sidebar) to activate Prometheus polling. Optional authentication: set PROMETHEUS_BEARER_TOKEN in Render Environment.")
else:
    import requests, time
    @st.fragment(run_every="30s")
    def prometheus_sri():
        base=prom_url.strip().rstrip("/")
        headers={"Authorization":f"Bearer {prom_token}"} if prom_token else {}
        queries={"Traffic":q_traffic,"Latency p95":q_latency,"Errors":q_errors,"Saturation":q_saturation}
        try:
            values={}
            for label,query in queries.items():
                resp=requests.get(base+"/api/v1/query",params={"query":query},headers=headers,timeout=12)
                resp.raise_for_status()
                payload=resp.json()
                if payload.get("status")!="success":
                    raise RuntimeError(f"Prometheus query failed for {label}: {payload}")
                result=payload.get("data",{}).get("result",[])
                if not result:
                    raise RuntimeError(f"No series returned for {label}. Check the metric name/PromQL.")
                values[label]=float(result[0]["value"][1])
            traffic_value=values["Traffic"]
            latency_ms=values["Latency p95"]*1000.0
            error_pct=values["Errors"]
            saturation_pct=values["Saturation"]
            # Signal health is normalized against explicit SLO thresholds.
            traffic_hist=st.session_state.get("prom_traffic_history",[])
            traffic_hist.append(traffic_value)
            traffic_hist=traffic_hist[-20:]
            st.session_state["prom_traffic_history"]=traffic_hist
            traffic_baseline=float(np.median(traffic_hist[:-1])) if len(traffic_hist)>1 else traffic_value
            traffic_health=float(np.clip(1.0-abs(traffic_value-traffic_baseline)/max(4.0*traffic_baseline,0.01),0,1))
            latency_health=float(np.clip(1.0-latency_ms/latency_limit,0,1))
            error_health=float(np.clip(1.0-error_pct/error_limit,0,1))
            saturation_health=float(np.clip(1.0-saturation_pct/saturation_limit,0,1))
            health={"Traffic":traffic_health,"Latency":latency_health,"Errors":error_health,"Saturation":saturation_health}
            sri=100.0*float(np.mean(list(health.values())))
            strain=100.0-sri
            now=time.time()
            history=st.session_state.get("prom_sri_history",[])
            history.append({"time":now,"sri":sri,"strain":strain,**values})
            history=history[-120:]
            st.session_state["prom_sri_history"]=history
            c1,c2,c3,c4,c5=st.columns(5)
            c1.metric("Live SRI",f"{sri:.1f}/100")
            c2.metric("Strain",f"{strain:.1f}/100")
            c3.metric("Traffic",f"{traffic_value:.2f} req/s")
            c4.metric("p95 latency",f"{latency_ms:.0f} ms")
            c5.metric("Errors / saturation",f"{error_pct:.2f}% / {saturation_pct:.1f}%")
            st.progress(float(np.clip(sri/100,0,1)))
            observed={"Traffic":traffic_value,"Latency":latency_ms,"Errors":error_pct,"Saturation":saturation_pct}
            detail=pd.DataFrame([{"Signal":k,"Observed":observed[k],"Health":health[k]*100} for k in health])
            st.plotly_chart(px.bar(detail,x="Signal",y="Health",range_y=[0,100],title="Four golden-signal health (0–100)"),use_container_width=True)
            hist=pd.DataFrame(history)
            hist["time"]=pd.to_datetime(hist["time"],unit="s")
            st.line_chart(hist.set_index("time")[["sri","strain"]])
            st.caption(f"Updated {pd.Timestamp.now(tz='UTC').strftime('%Y-%m-%d %H:%M:%S UTC')}. Poll interval 30s. Equal-weight SRI; traffic health measures deviation from rolling median, while other signals are scored against configured SLO limits.")
            st.session_state["prom_sri_last_error"]=None
        except Exception as exc:
            st.error(f"Prometheus polling unavailable: {exc}")
            st.caption("Check that the URL is reachable from Render, the /api/v1/query endpoint is enabled, authentication is valid, and each PromQL query returns a numeric series.")
    prometheus_sri()


st.divider()
st.header("Prometheus · four golden signals")
st.caption("Connect an instrumented ASAI service or telemetry gateway. This measures the monitored service, not YouTube's internal recommendation system. The Prometheus endpoint must be reachable from the Render service.")
with st.expander("Prometheus connection and query configuration",expanded=True):
    prom_url=st.text_input("Prometheus base URL",placeholder="https://prometheus.example.com",key="asai_prom_url")
    prom_token=st.text_input("Bearer token (optional)",type="password",key="asai_prom_token",help="Used only for requests in this session; do not paste a long-lived admin credential.")
    p1,p2=st.columns(2)
    with p1:
        q_traffic=st.text_input("Traffic PromQL",value='sum(rate(http_requests_total[5m]))',key="asai_q_traffic")
        q_latency=st.text_input("Latency p95 PromQL (seconds)",value='histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket[5m])))',key="asai_q_latency")
    with p2:
        q_errors=st.text_input("Error rate PromQL (0–1)",value='sum(rate(http_requests_total{status=~"5.."}[5m])) / clamp_min(sum(rate(http_requests_total[5m])), 1e-9)',key="asai_q_errors")
        q_saturation=st.text_input("Saturation PromQL (0–1)",value='1 - (node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)',key="asai_q_saturation")
    t1,t2,t3=st.columns(3)
    latency_slo_ms=t1.number_input("Latency SLO (ms)",min_value=1.0,value=1000.0,step=100.0,key="asai_latency_slo")
    error_slo_pct=t2.number_input("Error budget threshold (%)",min_value=0.01,value=1.0,step=0.1,key="asai_error_slo")
    saturation_slo_pct=t3.number_input("Saturation threshold (%)",min_value=1.0,max_value=100.0,value=80.0,step=5.0,key="asai_sat_slo")
    traffic_floor=t1.number_input("Minimum healthy traffic (requests/sec)",min_value=0.0,value=1.0,step=0.5,key="asai_traffic_floor")
    connect=st.button("Connect and poll Prometheus",type="primary",key="asai_prom_connect")
if connect:
    st.session_state["asai_prom_enabled"]=True
if st.session_state.get("asai_prom_enabled") and prom_url.strip():
    import requests
    @st.fragment(run_every="30s")
    def prometheus_live_panel():
        base_url=st.session_state.get("asai_prom_url","").strip().rstrip("/")
        token=st.session_state.get("asai_prom_token","")
        headers={"Authorization":f"Bearer {token}"} if token else {}
        query_map={
            "Traffic":st.session_state.get("asai_q_traffic",""),
            "Latency":st.session_state.get("asai_q_latency",""),
            "Errors":st.session_state.get("asai_q_errors",""),
            "Saturation":st.session_state.get("asai_q_saturation","")
        }
        vals={}
        failures=[]
        for name,query in query_map.items():
            try:
                resp=requests.get(base_url+"/api/v1/query",params={"query":query},headers=headers,timeout=12)
                resp.raise_for_status()
                body=resp.json()
                if body.get("status")!="success": raise ValueError(body.get("error","Prometheus query failed"))
                result=body.get("data",{}).get("result",[])
                if not result: raise ValueError("Query returned no series")
                vals[name]=float(result[0]["value"][1])
            except Exception as exc:
                failures.append(f"{name}: {exc}")
        st.subheader("Prometheus live readings")
        if failures:
            for item in failures: st.error(item)
        if vals:
            traffic_v=vals.get("Traffic")
            latency_v=vals.get("Latency")
            error_v=vals.get("Errors")
            sat_v=vals.get("Saturation")
            h={}
            if traffic_v is not None:
                floor=float(st.session_state.get("asai_traffic_floor",1.0))
                h["Traffic"]=1.0 if floor<=0 else float(np.clip(traffic_v/floor,0,1))
            if latency_v is not None:
                h["Latency"]=float(np.clip(1.0-(latency_v*1000)/st.session_state.get("asai_latency_slo",1000.0),0,1))
            if error_v is not None:
                h["Errors"]=float(np.clip(1.0-(error_v*100)/st.session_state.get("asai_error_slo",1.0),0,1))
            if sat_v is not None:
                h["Saturation"]=float(np.clip(1.0-(sat_v*100)/st.session_state.get("asai_sat_slo",80.0),0,1))
            cards=st.columns(4)
            display=[
                ("Traffic",traffic_v,"req/s" if traffic_v is not None else ""),
                ("p95 latency",latency_v*1000 if latency_v is not None else None,"ms"),
                ("Error rate",error_v*100 if error_v is not None else None,"%"),
                ("Saturation",sat_v*100 if sat_v is not None else None,"%")
            ]
            for col,(name,value,unit) in zip(cards,display):
                col.metric(name,"n/a" if value is None else f"{value:.2f} {unit}")
            if len(h)==4:
                sri=100.0*float(np.mean(list(h.values())))
                strain=100.0-sri
                st.metric("Prometheus four-signal SRI",f"{sri:.1f}/100",delta=f"strain {strain:.1f}/100")
                st.progress(float(np.clip(sri/100,0,1)))
                st.caption("Each signal is normalized against the configured SLO. Traffic health currently measures non-decreasing request rate versus the previous poll; use a traffic baseline appropriate to your service before operational use.")
            else:
                st.warning(f"Partial signal coverage: {len(h)}/4. A complete SRI is withheld until all four queries return valid values.")
        st.caption("Polling interval: 30 seconds. Values are Prometheus instant-query results; source scrape interval and metric freshness determine actual recency.")
    prometheus_live_panel()
elif st.session_state.get("asai_prom_enabled"):
    st.warning("Enter a Prometheus base URL to connect.")
else:
    st.info("Prometheus is not connected. Configure the endpoint and queries above, then select Connect and poll.")



# ---------------------------------------------------------------------------
# Fortified Structural Resilience Index (F-SRI)
# Separate from Prometheus Service SRI and the traffic-only proxy.
# ---------------------------------------------------------------------------
st.divider()
st.header("Fortified Structural Resilience Index (F-SRI)")
st.caption("Channel-level resilience score. The composite is withheld until all five dimensions have valid evidence.")
with st.expander("Model, weights and boundary rules", expanded=False):
    st.markdown("""
    **Weighted geometric composite:** F-SRI = 100 × C_data × product(S_i ** w_i).
    Weights: structure 0.25, dynamics 0.25, operations 0.20, adaptation 0.20, audience 0.10.
    Each dimension is in [0,1]. Missing values are never replaced by zero. C_data=1 only when all five dimensions pass their evidence gates.
    
    Dynamic health: 1 for rho<=0.70; (1-rho)/0.30 for 0.70<rho<1; 0 for rho>=1.
    Structure: 0.4 normalized seven-pillar entropy + 0.3 normalized HHI diversity + 0.3 top-three diversification.
    Operations: four-signal health against declared SLOs. Adaptation: retained output, recovery and breadth under observed stress. Audience: subscriber conversion and returning-viewer share against declared targets.
    """)
st.subheader("1 · Evidence uploads")
st.write("Upload complete, same-window datasets. The built-in six-video sample is not accepted as a full catalogue.")
f_video = st.file_uploader("Complete video catalogue CSV", type="csv", key="fsri_video", help="Required: video_id, pillar, views. Include every public video in the measurement window.")
full_catalogue = st.checkbox("I confirm this file contains the complete channel video catalogue for the selected window.", key="fsri_full_catalogue")
f_states = st.file_uploader("Six-state daily time series CSV", type="csv", key="fsri_states", help="Required: R,T,C,D,A,B. All normalized to [0,1], time ordered.")
f_ops = st.file_uploader("Four-golden-signals telemetry CSV", type="csv", key="fsri_ops", help="Required: traffic_rps, latency_ms, error_rate_pct, saturation_pct.")
f_adapt = st.file_uploader("Observed disturbance/recovery CSV", type="csv", key="fsri_adapt", help="Required: retained_output_pct, recovery_days, breadth_retained_pct.")
f_audience = st.file_uploader("Audience sustainability CSV", type="csv", key="fsri_audience", help="Required: subscribers_gained, views, returning_viewers, total_viewers.")

st.subheader("2 · Declared targets")
g1,g2,g3=st.columns(3)
with g1:
    fsri_latency_limit=st.number_input("p95 latency ceiling (ms)",min_value=1.0,value=1000.0,key="fsri_latency")
    fsri_error_limit=st.number_input("Error ceiling (%)",min_value=0.01,value=1.0,key="fsri_error")
with g2:
    fsri_sat_limit=st.number_input("Saturation ceiling (%)",min_value=1.0,max_value=100.0,value=80.0,key="fsri_sat")
    fsri_traffic_floor=st.number_input("Healthy traffic floor (req/s)",min_value=0.0,value=1.0,key="fsri_traffic")
with g3:
    fsri_recovery_target=st.number_input("Recovery target (days)",min_value=1.0,value=14.0,key="fsri_recovery")
    fsri_sub_target=st.number_input("Subscriber target per 1,000 views",min_value=0.01,value=1.0,key="fsri_subtarget")
    fsri_return_target=st.number_input("Returning-viewer target (%)",min_value=0.1,max_value=100.0,value=30.0,key="fsri_returntarget")

def _fsri_num(frame, col):
    return pd.to_numeric(frame[col], errors="coerce").replace([np.inf,-np.inf],np.nan)
def _fsri_clip(x):
    return float(np.clip(float(x),0.0,1.0))

fsri_scores={}
fsri_reasons={}
fsri_evidence={}

# Structural diversity requires full-catalogue attestation and all seven pillar labels.
if f_video is not None:
    fv=pd.read_csv(f_video)
    if {"video_id","pillar","views"}.issubset(fv.columns):
        fv["views"]=_fsri_num(fv,"views")
        valid=fv.dropna(subset=["views","pillar"])
        valid=valid[valid.views>=0]
        mapped=set(valid.pillar.astype(str))
        if full_catalogue and len(valid)>0 and set(PILLARS).issubset(mapped) and len(valid)==len(fv):
            pv=valid.groupby("pillar").views.sum().reindex(PILLARS,fill_value=0).astype(float)
            denom=float(pv.sum())
            if denom>0:
                ps=pv/denom
                pos=ps[ps>0]
                hn=float(-(pos*np.log(pos)).sum()/np.log(7))
                hhi=float((ps**2).sum())
                hhi_div=float(np.clip((1-hhi)/(1-1/7),0,1))
                c3=float(valid.nlargest(3,"views").views.sum()/denom)
                top3_div=float(1-np.clip(c3,0,1))
                fsri_scores["Structural diversity"]=0.4*_fsri_clip(hn)+0.3*hhi_div+0.3*top3_div
                fsri_evidence["Structural diversity"]=f"Full catalogue: {len(valid)} videos; entropy {hn:.3f}; HHI {hhi:.3f}; top-three share {c3:.1%}."
            else: fsri_reasons["Structural diversity"]="Catalogue has zero total views."
        else: fsri_reasons["Structural diversity"]="Requires full-catalogue confirmation, all seven named pillars, complete rows and valid views."
    else: fsri_reasons["Structural diversity"]="CSV schema missing video_id, pillar or views."
else: fsri_reasons["Structural diversity"]="Upload the complete video catalogue."

# Dynamic stability: estimate six-state one-step linear map from normalized series.
if f_states is not None:
    stf=pd.read_csv(f_states)
    state_cols=["R","T","C","D","A","B"]
    if set(state_cols).issubset(stf.columns):
        X=stf[state_cols].apply(pd.to_numeric,errors="coerce").replace([np.inf,-np.inf],np.nan)
        if X.notna().all().all() and len(X)>=31 and ((X>=0)&(X<=1)).all().all():
            xa=X.to_numpy(float)
            A=np.linalg.lstsq(np.column_stack([xa[:-1],np.ones(len(xa)-1)]),xa[1:],rcond=None)[0][:6,:].T
            rho=float(np.max(np.abs(np.linalg.eigvals(A))))
            if np.isfinite(rho):
                dyn=1.0 if rho<=0.70 else (1.0-rho)/0.30 if rho<1.0 else 0.0
                fsri_scores["Dynamic stability"]=_fsri_clip(dyn)
                fsri_evidence["Dynamic stability"]=f"{len(X)} rows; estimated rho(J)={rho:.4f}; exploratory transition fit."
            else: fsri_reasons["Dynamic stability"]="Eigenvalue calculation was non-finite."
        else: fsri_reasons["Dynamic stability"]="Requires at least 31 complete rows, all six states finite and within [0,1]."
    else: fsri_reasons["Dynamic stability"]="CSV must contain R,T,C,D,A,B."
else: fsri_reasons["Dynamic stability"]="Upload a normalized six-state time series."

# Operational reliability: mean four-signal health over valid telemetry rows.
if f_ops is not None:
    fo=pd.read_csv(f_ops)
    req=["traffic_rps","latency_ms","error_rate_pct","saturation_pct"]
    if set(req).issubset(fo.columns):
        z=fo[req].apply(pd.to_numeric,errors="coerce").replace([np.inf,-np.inf],np.nan).dropna()
        if len(z)>0 and (z>=0).all().all() and (z.error_rate_pct<=100).all() and (z.saturation_pct<=100).all():
            ht=np.clip(z.traffic_rps/fsri_traffic_floor,0,1) if fsri_traffic_floor>0 else np.ones(len(z))
            hl=np.clip(1-z.latency_ms/fsri_latency_limit,0,1)
            he=np.clip(1-z.error_rate_pct/fsri_error_limit,0,1)
            hs=np.clip(1-z.saturation_pct/fsri_sat_limit,0,1)
            fsri_scores["Operational reliability"]=float(np.mean((ht+hl+he+hs)/4))
            fsri_evidence["Operational reliability"]=f"{len(z)} valid rows; configured four-signal thresholds applied."
        else: fsri_reasons["Operational reliability"]="No valid rows or invalid values; percentages must be 0–100 and signals non-negative."
    else: fsri_reasons["Operational reliability"]="CSV must contain traffic_rps, latency_ms, error_rate_pct, saturation_pct."
else: fsri_reasons["Operational reliability"]="Upload four-golden-signals telemetry."

# Adaptation: measured stress-test outcomes.
if f_adapt is not None:
    fa=pd.read_csv(f_adapt)
    req=["retained_output_pct","recovery_days","breadth_retained_pct"]
    if set(req).issubset(fa.columns):
        z=fa[req].apply(pd.to_numeric,errors="coerce").replace([np.inf,-np.inf],np.nan).dropna()
        if len(z)>0 and (z[["retained_output_pct","breadth_retained_pct"]]>=0).all().all() and (z[["retained_output_pct","breadth_retained_pct"]]<=100).all().all() and (z.recovery_days>=0).all():
            rr=np.clip(z.retained_output_pct/100,0,1)
            rec=np.clip(1-z.recovery_days/fsri_recovery_target,0,1)
            br=np.clip(z.breadth_retained_pct/100,0,1)
            fsri_scores["Adaptive resilience"]=float(np.mean(0.4*rr+0.3*rec+0.3*br))
            fsri_evidence["Adaptive resilience"]=f"{len(z)} observed stress tests; recovery target {fsri_recovery_target:g} days."
        else: fsri_reasons["Adaptive resilience"]="Invalid stress values; retained output/breadth 0–100%, recovery days non-negative."
    else: fsri_reasons["Adaptive resilience"]="CSV must contain retained_output_pct, recovery_days, breadth_retained_pct."
else: fsri_reasons["Adaptive resilience"]="Upload observed stress-test outcomes."

# Audience sustainability: target-normalized subscriber conversion and returning audience.
if f_audience is not None:
    fan=pd.read_csv(f_audience)
    req=["subscribers_gained","views","returning_viewers","total_viewers"]
    if set(req).issubset(fan.columns):
        z=fan[req].apply(pd.to_numeric,errors="coerce").replace([np.inf,-np.inf],np.nan).dropna()
        if len(z)>0 and (z>=0).all().all() and (z.views>0).all() and (z.total_viewers>0).all() and (z.returning_viewers<=z.total_viewers).all():
            conv=(z.subscribers_gained/z.views)*1000
            returning=z.returning_viewers/z.total_viewers*100
            cscore=np.clip(conv/fsri_sub_target,0,1)
            bscore=np.clip(returning/fsri_return_target,0,1)
            fsri_scores["Audience sustainability"]=float(np.mean((cscore+bscore)/2))
            fsri_evidence["Audience sustainability"]=f"{len(z)} periods; declared conversion and returning-viewer targets applied."
        else: fsri_reasons["Audience sustainability"]="Invalid values; views/total_viewers positive and returning_viewers <= total_viewers required."
    else: fsri_reasons["Audience sustainability"]="CSV must contain subscribers_gained, views, returning_viewers, total_viewers."
else: fsri_reasons["Audience sustainability"]="Upload subscriber and returning-viewer data."

st.subheader("3 · Five-dimension scorecard")
dimensions=[("Structural diversity",0.25),("Dynamic stability",0.25),("Operational reliability",0.20),("Adaptive resilience",0.20),("Audience sustainability",0.10)]
rows=[]
for name,weight in dimensions:
    val=fsri_scores.get(name)
    rows.append({"Dimension":name,"Weight":f"{weight:.0%}","Score":f"{100*val:.1f}/100" if val is not None else "Not scoreable","Evidence / gate":fsri_evidence.get(name,fsri_reasons.get(name,""))})
st.dataframe(pd.DataFrame(rows),use_container_width=True,hide_index=True)
coverage=len(fsri_scores)/5
st.metric("Evidence coverage",f"{coverage:.0%}",help="Share of dimensions that passed their evidence and validity gates.")
if len(fsri_scores)==5:
    log_score=sum(w*np.log(max(fsri_scores[name],1e-12)) for name,w in dimensions)
    fscore=float(100*np.exp(log_score))
    st.success("All five dimensions passed the evidence gate. Composite F-SRI is available.")
    a,b=st.columns(2)
    a.metric("Fortified Channel F-SRI",f"{fscore:.1f}/100")
    b.metric("Data confidence gate","100%")
    st.progress(float(np.clip(fscore/100,0,1)))
    band="Highly resilient" if fscore>=90 else "Resilient" if fscore>=75 else "Moderately resilient" if fscore>=60 else "Structurally vulnerable" if fscore>=40 else "Critical resilience weakness"
    st.info(f"Proposed management band: **{band}**. Bands are provisional.")
else:
    st.warning(f"Composite F-SRI withheld: {5-len(fsri_scores)} of 5 dimensions are not yet scoreable.")
    for name,weight in dimensions:
        if name not in fsri_scores: st.write(f"**{name}:** {fsri_reasons.get(name,'Evidence unavailable')}")
st.caption("F-SRI is channel-level. Prometheus Service SRI is separate. The fitted six-state spectral estimate is exploratory until residual, stationarity and out-of-sample validation are completed.")
