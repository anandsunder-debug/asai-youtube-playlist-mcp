import streamlit as st
import pandas as pd
import numpy as np
import networkx as nx
import plotly.express as px
import plotly.graph_objects as go

st.set_page_config(page_title="ASAI–IRISSA Resilience Engine", layout="wide")
PILLARS = ["Mallanna & Friends","Hyderabad Diaries","Stories of Bharat","Anbin Kanakku Puththagam","Music & Poetry","Science Lab","Goodwill Economics"]
st.title("ASAI–IRISSA Resilience Engine")
st.caption("Channel resilience • content graph • concentration • stress testing")
st.info("Prototype: demo data are illustrative. Upload a YouTube Analytics CSV for channel-specific analysis; no live YouTube connection is assumed.")
demo = pd.DataFrame([
["v001","Crow Biryani","Mallanna & Friends",103613,510,37,"Shorts feed"],
["v002","Double Masala Biryani","Mallanna & Friends",51268,265,32,"Shorts feed"],
["v003","Natukodi Pulusu","Mallanna & Friends",33756,171,9,"Shorts feed"],
["v004","Hyderabad Street Story","Hyderabad Diaries",18500,210,8,"Shorts feed"],
["v005","Charminar History","Stories of Bharat",9200,340,5,"YouTube Search"],
["v006","Tamil Literary Thought","Anbin Kanakku Puththagam",6100,280,4,"YouTube Search"],
["v007","Original Song","Music & Poetry",8700,390,6,"Shorts feed"],
["v008","SRE Explained","Science Lab",4200,190,3,"Channel pages"],
["v009","Goodwill Economics Intro","Goodwill Economics",1800,95,2,"YouTube Search"]],
columns=["video_id","title","pillar","views","watch_time_minutes","subscribers_gained","traffic_source"])
with st.sidebar:
    f=st.file_uploader("Upload video-level analytics CSV",type=["csv"])
    daily_file=st.file_uploader("Upload daily analytics CSV",type=["csv"])
    use_demo=st.toggle("Use illustrative demo data",value=f is None)
if f:
    try: df=pd.read_csv(f); mode="Uploaded analytics"
    except Exception as e: st.error(str(e)); st.stop()
elif use_demo: df=demo.copy(); mode="Illustrative demo"
else: st.warning("Upload a CSV or enable demo data."); st.stop()
required=["video_id","pillar","views"]
missing=[c for c in required if c not in df]
if missing: st.error("Missing required columns: "+", ".join(missing)); st.stop()
for c in ["title","watch_time_minutes","subscribers_gained","traffic_source","returning_viewers"]:
    if c not in df: df[c]="" if c in ["title","traffic_source"] else 0
for c in ["views","watch_time_minutes","subscribers_gained","returning_viewers"]:
    df[c]=pd.to_numeric(df[c],errors="coerce").fillna(0).clip(lower=0)
df["pillar"]=df.pillar.fillna("Needs review").astype(str)
df["traffic_source"]=df.traffic_source.replace("","Unknown").fillna("Unknown").astype(str)
df["title"]=df.title.fillna(df.video_id).astype(str)
total=float(df.views.sum()); pv=df.groupby("pillar").views.sum().sort_values(ascending=False)
shares=pv/total if total else pv*0; p=shares[shares>0].values
entropy=float(-(p*np.log(p)).sum()/np.log(len(PILLARS))) if len(p)>1 else 0.0
hhi=float((shares**2).sum()); top3=float(df.nlargest(3,"views").views.sum()/total) if total else 0
traffic=df.groupby("traffic_source").views.sum().sort_values(ascending=False); ts=traffic/total if total else traffic*0
subs=float(df.subscribers_gained.sum()); watch=float(df.watch_time_minutes.sum()/60)
a,b,c,d,e=st.columns(5)
a.metric("Views",f"{total:,.0f}"); b.metric("Watch hours",f"{watch:,.1f}"); c.metric("Subscribers gained",f"{subs:,.0f}"); d.metric("Top-3 video share",f"{top3:.1%}"); e.metric("Pillar entropy",f"{entropy:.2f}")
st.caption(f"Data: {mode} · {len(df)} rows")
l,r=st.columns(2)
with l: st.plotly_chart(px.bar(pv.reset_index(name="views"),x="pillar",y="views",title="Views by content pillar"),use_container_width=True)
with r: st.plotly_chart(px.pie(names=traffic.index,values=traffic.values,title="Traffic-source mix"),use_container_width=True)
m1,m2,m3,m4=st.columns(4)
m1.metric("Pillar HHI",f"{hhi:.3f}"); m2.metric("Largest traffic source",f"{ts.max() if len(ts) else 0:.1%}"); m3.metric("Subscribers / 1,000 views",f"{subs/total*1000 if total else 0:.2f}"); m4.metric("Watch time",f"{watch:.1f} h")
st.subheader("Channel structure graph")
G=nx.Graph()
for pillar,v in pv.items(): G.add_node(pillar,kind="pillar",weight=float(v))
for _,row in df.iterrows():
    vid=str(row.video_id); G.add_node(vid,kind="video",weight=float(row.views),title=row.title); G.add_edge(row.pillar,vid)
for source,v in traffic.items():
    n="Traffic: "+str(source); G.add_node(n,kind="traffic",weight=float(v))
    for pillar in pv.index: G.add_edge(n,pillar)
pos=nx.spring_layout(G,seed=7); ex=[]; ey=[]
for u,v in G.edges: ex += [pos[u][0],pos[v][0],None]; ey += [pos[u][1],pos[v][1],None]
edge=go.Scatter(x=ex,y=ey,mode="lines",hoverinfo="none",line=dict(width=.8))
nodes=list(G.nodes); labels=[G.nodes[n].get("title",n) for n in nodes]
colors=[{"pillar":0,"video":1,"traffic":2}[G.nodes[n]["kind"]] for n in nodes]
sizes=[10+8*np.log1p(G.nodes[n]["weight"])/max(np.log1p(max(total,1)),1) for n in nodes]
node=go.Scatter(x=[pos[n][0] for n in nodes],y=[pos[n][1] for n in nodes],mode="markers+text",text=labels,textposition="top center",hovertext=labels,hoverinfo="text",marker=dict(size=sizes,color=colors,colorscale="Viridis",showscale=False))
fig=go.Figure([edge,node]); fig.update_layout(height=500,showlegend=False,xaxis_visible=False,yaxis_visible=False); st.plotly_chart(fig,use_container_width=True)
st.subheader("Stress-test simulator")
scenarios={"Mallanna & Friends views fall 50%":("pillar","Mallanna & Friends",.5),"Shorts-feed views fall 40%":("traffic","Shorts feed",.6),"Largest pillar falls 50%":("pillar",str(pv.index[0]) if len(pv) else "",.5),"Publishing interruption proxy (all views −25%)":("all","",.75),"Subscriber conversion falls 30%":("conversion","",.7)}
choice=st.selectbox("Select a scenario",list(scenarios)); kind,key,factor=scenarios[choice]; sim=df.copy()
sim["views"] = pd.to_numeric(sim["views"], errors="coerce").fillna(0).astype("float64")
if kind=="pillar": sim.loc[sim.pillar==key,"views"]*=factor
elif kind=="traffic": sim.loc[sim.traffic_source==key,"views"]*=factor
elif kind=="all": sim["views"]*=factor
ret=float(sim.views.sum()/total) if total else 0
x,y=st.columns(2); x.metric("Retained views",f"{ret:.1%}",delta=f"{(ret-1)*100:.1f}% vs baseline"); y.metric("Scenario views",f"{sim.views.sum():,.0f}")
if kind=="conversion": st.info(f"Subscriber conversion proxy: {subs/total*1000*factor if total else 0:.2f} per 1,000 views; view total unchanged.")
else: st.progress(min(max(ret,0),1))
st.subheader("Resilience recommendations")
recs=[]
if top3>.4: recs.append("Reduce hit dependence: build recurring formats around additional characters and series.")
if len(ts) and ts.max()>.8: recs.append("Diversify discovery through search, playlists, community traffic and cross-pillar journeys.")
if entropy<.7: recs.append("Broaden pillar contribution without weakening Mallanna as the acquisition engine.")
if total and subs/total*1000<1: recs.append("Improve subscriber conversion with series naming, a clear subscribe promise and pinned next-episode links.")
if not recs: recs=["Maintain the current mix and validate with returning-viewer and daily time-series data."]
for rec in recs: st.markdown("- "+rec)

st.subheader("Six-state IRISSA measurement")
st.caption("Daily export columns: date, views, engagedViews, estimatedMinutesWatched, subscribersGained. Returning viewers and daily traffic-source breadth are optional.")
if daily_file:
    try:
        daily=pd.read_csv(daily_file)
        daily["date"]=pd.to_datetime(daily["date"],errors="coerce")
        for col in ["views","engagedViews","estimatedMinutesWatched","subscribersGained","returningViewers","trafficSourceCount"]:
            if col not in daily: daily[col]=np.nan
            daily[col]=pd.to_numeric(daily[col],errors="coerce")
        daily=daily.dropna(subset=["date"]).sort_values("date")
        daily["engagement_proxy"]=daily.engagedViews/daily.views.replace(0,np.nan)
        daily["conversion_per_1k"]=daily.subscribersGained/daily.views.replace(0,np.nan)*1000
        daily["reach_log"]=np.log1p(daily.views.clip(lower=0))
        daily["adaptability_proxy"]=daily.reach_log.rolling(7,min_periods=3).std()
        st.metric("Engaged-view ratio",f"{daily.engagedViews.sum()/daily.views.sum():.1%}" if daily.views.sum() else "n/a")
        st.metric("Subscribers gained / 1,000 views",f"{daily.subscribersGained.sum()/daily.views.sum()*1000:.3f}" if daily.views.sum() else "n/a")
        st.metric("Daily records",len(daily))
        state_cols=["reach_log","engagement_proxy","conversion_per_1k","adaptability_proxy"]
        if daily.trafficSourceCount.notna().sum()>=8: state_cols.append("trafficSourceCount")
        else: st.warning("Dynamic distribution diversity unavailable: provide daily trafficSourceCount.")
        if daily.returningViewers.notna().sum()>=8: state_cols.append("returningViewers")
        else: st.warning("Returning-audience strength unavailable: provide daily returningViewers.")
        if len(daily)>=16:
            X=daily[state_cols].replace([np.inf,-np.inf],np.nan).interpolate(limit_direction="both").fillna(0).to_numpy(dtype=float)
            Z=(X-X.mean(0))/np.maximum(X.std(0),1e-8)
            J=np.linalg.lstsq(Z[:-1],Z[1:],rcond=None)[0].T
            rho=float(np.max(np.abs(np.linalg.eigvals(J))))
            st.metric("Exploratory spectral-radius proxy",f"{rho:.3f}")
            st.caption(f"{len(state_cols)} available dimensions; {len(daily)} dated observations. Exploratory only, not a validated causal IRISSA score.")
        else: st.warning("At least 16 daily records are required for an exploratory Jacobian estimate.")
        st.line_chart(daily.set_index("date")[["views","engagedViews"]])
    except Exception as err: st.error(f"Daily analytics could not be processed: {err}")
else:
    try:
        daily=pd.read_csv("asai_irissa_baseline_90d.csv")
        st.info("Loaded the connected channel's latest 90-day YouTube analytics baseline.")
        daily["date"]=pd.to_datetime(daily["day"],errors="coerce")
        daily["engagement_proxy"]=daily["engagedViews"]/daily["views"].replace(0,np.nan)
        daily["conversion_per_1k"]=daily["subscribersGained"]/daily["views"].replace(0,np.nan)*1000
        daily["reach_log"]=np.log1p(daily["views"].clip(lower=0))
        daily["adaptability_proxy"]=daily["reach_log"].rolling(7,min_periods=3).std()
        st.metric("Baseline views",f"{daily.views.sum():,.0f}")
        st.metric("Engaged-view ratio",f"{daily.engagedViews.sum()/daily.views.sum():.1%}" if daily.views.sum() else "n/a")
        st.metric("Subscribers gained / 1,000 views",f"{daily.subscribersGained.sum()/daily.views.sum()*1000:.3f}" if daily.views.sum() else "n/a")
        st.caption(f"{len(daily)} returned daily records across the 90-day period; missing dates are not treated as observed zeroes.")
        state_cols=["reach_log","engagement_proxy","conversion_per_1k","adaptability_proxy"]
        model_daily=daily.dropna(subset=state_cols).copy()
        if len(model_daily)>=16:
            X=model_daily[state_cols].replace([np.inf,-np.inf],np.nan).interpolate(limit_direction="both").fillna(0).to_numpy(dtype=float)
            Z=(X-X.mean(0))/np.maximum(X.std(0),1e-8)
            J=np.linalg.lstsq(Z[:-1],Z[1:],rcond=None)[0].T
            rho=float(np.max(np.abs(np.linalg.eigvals(J))))
            st.metric("Four-state exploratory spectral-radius proxy",f"{rho:.3f}")
            st.caption("Uses reach, engagement, subscriber conversion and rolling reach volatility. Distribution diversity and returning audience are not available daily, so this is not the full six-state spectral radius.")
        st.line_chart(daily.set_index("date")[["views","engagedViews"]])
    except Exception as err:
        st.warning(f"No built-in daily baseline could be loaded: {err}. Upload a daily analytics CSV instead.")

st.subheader("Optional Jacobian spectral-radius estimate")
st.caption("Requires at least 16 daily observations. Do not mix lifetime video totals with daily observations.")
if "date" in df:
    z=df.copy(); z["date"]=pd.to_datetime(z.date,errors="coerce")
    daily=z.dropna(subset=["date"]).groupby("date").agg(reach=("views","sum"),watch=("watch_time_minutes","sum"),subs=("subscribers_gained","sum"),returning=("returning_viewers","sum")).sort_index()
    if len(daily)>=16:
        daily["retention"]=daily.watch/daily.reach.replace(0,np.nan); daily["conversion"]=daily.subs/daily.reach.replace(0,np.nan)
        X=daily[["reach","retention","conversion","returning"]].replace([np.inf,-np.inf],np.nan).fillna(0).to_numpy()
        Z=(X-X.mean(0))/np.maximum(X.std(0),1e-8); J=np.linalg.lstsq(Z[:-1],Z[1:],rcond=None)[0].T
        rho=float(np.max(np.abs(np.linalg.eigvals(J)))); st.metric("Estimated spectral radius ρ(J)",f"{rho:.3f}")
        st.caption("Exploratory local linear estimate, not a causal or validated IRISSA score.")
    else: st.warning(f"Only {len(daily)} daily observations; at least 16 required.")
else: st.warning("Add a date column with daily observations to enable this estimate.")
st.download_button("Download normalized CSV",df.to_csv(index=False).encode(),"asai_irissa_normalized.csv","text/csv")
st.caption("Limitations: no live YouTube API ingestion, no calibrated recovery-time estimate, and no validated production SRI. Demo data are illustrative.")
