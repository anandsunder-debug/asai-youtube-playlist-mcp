import os, json, hmac
from pathlib import Path
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from starlette.middleware.base import BaseHTTPMiddleware
from fastmcp import FastMCP
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

mcp = FastMCP("ASAI YouTube Playlist Manager")
SCOPES = ["https://www.googleapis.com/auth/youtube.force-ssl"]
EXPECTED_CHANNEL_ID = os.getenv("EXPECTED_CHANNEL_ID", "UCcVTqiJwpRyEkHDGUTv0hhg")
ASSIGNMENTS_FILE = Path(__file__).with_name("approved_video_assignments.json")

def youtube():
    required = ["GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN"]
    missing = [k for k in required if not os.getenv(k)]
    if missing:
        raise RuntimeError("Missing environment variables: " + ", ".join(missing))
    creds = Credentials(token=None, refresh_token=os.environ["GOOGLE_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token", client_id=os.environ["GOOGLE_CLIENT_ID"],
        client_secret=os.environ["GOOGLE_CLIENT_SECRET"], scopes=SCOPES)
    api = build("youtube", "v3", credentials=creds, cache_discovery=False)
    result = api.channels().list(part="id,snippet", mine=True).execute()
    channels = result.get("items", [])
    if not channels:
        raise PermissionError("Authenticated Google account has no accessible YouTube channel.")
    channel = channels[0]
    if channel["id"] != EXPECTED_CHANNEL_ID:
        raise PermissionError(f"Wrong channel: expected {EXPECTED_CHANNEL_ID}, got {channel['id']}")
    return api, channel

def items_in(api, playlist_id):
    out, token = [], None
    while True:
        page = api.playlistItems().list(part="snippet,contentDetails", playlistId=playlist_id,
            maxResults=50, pageToken=token).execute()
        out.extend([{"playlist_item_id": x["id"], "video_id": x.get("contentDetails", {}).get("videoId"),
                     "title": x.get("snippet", {}).get("title")} for x in page.get("items", [])])
        token = page.get("nextPageToken")
        if not token: return out

def all_playlists(api):
    out, token = [], None
    while True:
        page = api.playlists().list(part="id,snippet,status,contentDetails", mine=True,
            maxResults=50, pageToken=token).execute()
        out.extend([{"playlist_id": x["id"], "title": x["snippet"].get("title"),
            "privacy_status": x.get("status", {}).get("privacyStatus"),
            "video_count": x.get("contentDetails", {}).get("itemCount", 0)} for x in page.get("items", [])])
        token = page.get("nextPageToken")
        if not token: return out

def assignments():
    data = json.loads(ASSIGNMENTS_FILE.read_text(encoding="utf-8"))
    if data.get("channel_id") != EXPECTED_CHANNEL_ID:
        raise RuntimeError("Assignment file channel ID does not match configured channel.")
    return data

@mcp.tool
def verify_channel() -> dict:
    """Verify the authenticated channel is the configured ASAI YouTube channel."""
    _, c = youtube()
    return {"channel_id": c["id"], "channel_title": c.get("snippet", {}).get("title"), "verified": True}

@mcp.tool
def list_playlists() -> list[dict]:
    """List playlists owned by ASAI channel; read-only."""
    api, _ = youtube()
    return all_playlists(api)

@mcp.tool
def list_playlist_items(playlist_id: str) -> list[dict]:
    """List videos in a playlist; read-only."""
    api, _ = youtube()
    return items_in(api, playlist_id)

@mcp.tool
def check_duplicate_membership(playlist_id: str, video_id: str) -> dict:
    """Check whether a video is already in a playlist; read-only."""
    api, _ = youtube()
    matches = [x for x in items_in(api, playlist_id) if x["video_id"] == video_id]
    return {"already_present": bool(matches), "matches": matches}

@mcp.tool
def create_playlist(title: str, description: str = "", privacy_status: str = "public", confirm: bool = False) -> dict:
    """Create a playlist only with confirm=true; inspect existing playlists first."""
    if not confirm: return {"created": False, "requires_confirmation": True}
    if privacy_status not in {"public", "unlisted", "private"}: raise ValueError("Invalid privacy_status.")
    api, _ = youtube()
    x = api.playlists().insert(part="snippet,status", body={"snippet": {"title": title, "description": description},
        "status": {"privacyStatus": privacy_status}}).execute()
    return {"created": True, "playlist_id": x["id"], "title": x["snippet"]["title"]}

@mcp.tool
def add_video_to_playlist(playlist_id: str, video_id: str, confirm: bool = False) -> dict:
    """Add one video after duplicate check; no removal or metadata edits."""
    api, _ = youtube()
    if any(x["video_id"] == video_id for x in items_in(api, playlist_id)):
        return {"added": False, "already_present": True}
    if not confirm: return {"added": False, "requires_confirmation": True}
    x = api.playlistItems().insert(part="snippet", body={"snippet": {"playlistId": playlist_id,
        "resourceId": {"kind": "youtube#video", "videoId": video_id}}}).execute()
    return {"added": True, "playlist_item_id": x["id"], "video_id": video_id}

@mcp.tool
def batch_add_videos(playlist_id: str, video_ids: list[str], confirm: bool = False) -> dict:
    """Preview or add up to 50 videos; duplicate-safe; requires confirm=true to write."""
    if len(video_ids) > 50: raise ValueError("Maximum batch size is 50.")
    api, _ = youtube()
    existing = {x["video_id"] for x in items_in(api, playlist_id)}
    already = [v for v in video_ids if v in existing]
    pending = [v for v in video_ids if v not in existing]
    if not confirm: return {"dry_run": True, "would_add": pending, "already_present": already}
    added = []
    for video_id in pending:
        x = api.playlistItems().insert(part="snippet", body={"snippet": {"playlistId": playlist_id,
            "resourceId": {"kind": "youtube#video", "videoId": video_id}}}).execute()
        added.append({"video_id": video_id, "playlist_item_id": x["id"]})
    return {"dry_run": False, "added": added, "already_present": already}

DASHBOARD = """<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ASAI Playlist Manager</title><style>
body{font:16px system-ui;max-width:850px;margin:24px auto;padding:0 16px;color:#202124}
input,button{font:inherit;padding:11px;border-radius:8px;border:1px solid #aaa}button{cursor:pointer;background:#202124;color:white}
button:disabled{opacity:.5} .row{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0}
.card{border:1px solid #ddd;border-radius:12px;padding:14px;margin:12px 0}
small,.muted{color:#666}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f5f5f5;padding:12px;border-radius:8px}
#apply{background:#176b42} .warn{color:#9a4d00}
</style></head><body><h1>ASAI YouTube Playlist Manager</h1>
<p class="muted">Preview approved classifications and add videos to existing playlists. This tool never removes videos or edits metadata.</p>
<div class="card"><label>Dashboard access token</label><div class="row"><input id="token" type="password" placeholder="Paste ADMIN_TOKEN" style="flex:1;min-width:180px"><button id="load">Connect & preview</button></div><small>Token is kept only in this page's memory and sent over HTTPS.</small></div>
<div id="status" role="status"></div><div id="results"></div>
<div class="card"><p class="warn"><b>Write protection:</b> Nothing changes during preview. Applying adds only missing videos to exact-name existing playlists. No playlist creation, removals, or metadata edits.</p>
<label><input type="checkbox" id="confirm"> I reviewed the preview and approve these additions.</label>
<div class="row"><button id="apply" disabled>Apply approved additions</button></div></div>
<script>
let preview=null;
const $=id=>document.getElementById(id);
async function api(path,body){const r=await fetch(path,{method:body?'POST':'GET',headers:{'Authorization':'Bearer '+$('token').value,'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined});const j=await r.json();if(!r.ok)throw Error(j.detail||'Request failed');return j}
function show(data){preview=data;$('results').innerHTML='';for(const p of data.playlists){const d=document.createElement('div');d.className='card';d.innerHTML='<b></b><p></p><small></small>';d.querySelector('b').textContent=p.title;d.querySelector('p').textContent=p.pending.length+' to add · '+p.already_present.length+' already present';d.querySelector('small').textContent='Existing playlist · '+p.privacy_status+' · '+p.video_count+' current videos';$('results').appendChild(d)}
$('status').textContent='Channel verified: '+data.channel_title+' · '+data.total_pending+' additions pending · '+data.total_existing+' already present · '+data.unassigned.length+' unassigned (left untouched).';$('apply').disabled=false}
$('load').onclick=async()=>{try{$('status').textContent='Checking channel and playlists…';show(await api('/api/preview'))}catch(e){$('status').textContent='Error: '+e.message}};
$('apply').onclick=async()=>{if(!$('confirm').checked||!preview)return; if(!confirm('Add only the '+preview.total_pending+' missing videos shown in the preview?'))return;try{$('apply').disabled=true;$('status').textContent='Applying additions…';const r=await api('/api/apply',{confirm:true});$('status').textContent='Completed: '+r.added_count+' added; '+r.already_present_count+' already present. Refreshing preview…';show(await api('/api/preview'))}catch(e){$('status').textContent='Error: '+e.message;$('apply').disabled=false}};
</script></body></html>"""

app = FastAPI(title="ASAI Playlist Manager Dashboard")

class ProtectAPI(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        if request.url.path.startswith("/api/") or request.url.path.startswith("/mcp"):
            expected = os.getenv("ADMIN_TOKEN", "")
            supplied = request.headers.get("authorization", "")
            if not expected or not supplied.startswith("Bearer ") or not hmac.compare_digest(supplied[7:], expected):
                return __import__("starlette.responses", fromlist=["JSONResponse"]).JSONResponse(
                    {"detail": "Unauthorized. Set ADMIN_TOKEN in Render and provide it in the dashboard."}, status_code=401)
        return await call_next(request)

app.add_middleware(ProtectAPI)

@app.get("/", response_class=HTMLResponse)
@app.get("/dashboard", response_class=HTMLResponse)
def dashboard():
    return DASHBOARD

@app.get("/health")
def health():
    return {"status": "ok"}

def build_preview():
    api, channel = youtube()
    pls = all_playlists(api)
    by_title = {p["title"]: p for p in pls}
    data = assignments()
    output, total_pending, total_existing = [], 0, 0
    for title, ids in data["playlists"].items():
        if title not in by_title:
            raise RuntimeError("Approved playlist not found: " + title + ". No playlist was created.")
        p = by_title[title]
        existing = {x["video_id"] for x in items_in(api, p["playlist_id"])}
        already = [v for v in ids if v in existing]
        pending = [v for v in ids if v not in existing]
        total_pending += len(pending); total_existing += len(already)
        output.append({"title": title, "playlist_id": p["playlist_id"], "privacy_status": p["privacy_status"],
            "video_count": p["video_count"], "pending": pending, "already_present": already})
    return {"channel_id": channel["id"], "channel_title": channel.get("snippet", {}).get("title"),
        "playlists": output, "total_pending": total_pending, "total_existing": total_existing,
        "unassigned": data.get("policy", {}).get("unassigned_video_ids", [])}

@app.get("/api/preview")
def api_preview():
    try: return build_preview()
    except Exception as e: raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/apply")
def api_apply(payload: dict):
    if payload.get("confirm") is not True:
        raise HTTPException(status_code=400, detail="Explicit confirmation is required.")
    try:
        # Recompute immediately before writing; never trust a stale browser preview.
        preview = build_preview()
        api, _ = youtube()
        added, already = [], []
        for p in preview["playlists"]:
            for vid in p["pending"]:
                # Recheck membership immediately before each insert.
                if any(x["video_id"] == vid for x in items_in(api, p["playlist_id"])):
                    already.append({"playlist": p["title"], "video_id": vid}); continue
                result = api.playlistItems().insert(part="snippet", body={"snippet": {
                    "playlistId": p["playlist_id"], "resourceId": {"kind": "youtube#video", "videoId": vid}}}).execute()
                added.append({"playlist": p["title"], "video_id": vid, "playlist_item_id": result["id"]})
        return {"added_count": len(added), "already_present_count": len(already) + preview["total_existing"],
            "added": added, "already_present": already}
    except Exception as e: raise HTTPException(status_code=400, detail=str(e))

# Mount the MCP transport under the same bearer-token protection.
app.mount("/mcp", mcp.http_app(path="/"))
