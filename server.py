import os
from fastmcp import FastMCP
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

mcp = FastMCP("ASAI YouTube Playlist Manager")
SCOPES = ["https://www.googleapis.com/auth/youtube.force-ssl"]
EXPECTED_CHANNEL_ID = os.getenv("EXPECTED_CHANNEL_ID", "UCcVTqiJwpRyEkHDGUTv0hhg")

def youtube():
    required = ["GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN"]
    missing = [k for k in required if not os.getenv(k)]
    if missing:
        raise RuntimeError("Missing environment variables: " + ", ".join(missing))
    creds = Credentials(
        token=None, refresh_token=os.environ["GOOGLE_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["GOOGLE_CLIENT_ID"],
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
        for x in page.get("items", []):
            out.append({"playlist_item_id": x["id"],
                        "video_id": x.get("contentDetails", {}).get("videoId"),
                        "title": x.get("snippet", {}).get("title")})
        token = page.get("nextPageToken")
        if not token:
            return out

@mcp.tool
def verify_channel() -> dict:
    """Verify the authenticated channel is the configured ASAI YouTube channel."""
    _, c = youtube()
    return {"channel_id": c["id"], "channel_title": c.get("snippet", {}).get("title"), "verified": True}

@mcp.tool
def list_playlists() -> list[dict]:
    """List playlists owned by ASAI channel; read-only."""
    api, _ = youtube()
    out, token = [], None
    while True:
        page = api.playlists().list(part="id,snippet,status,contentDetails", mine=True,
                                    maxResults=50, pageToken=token).execute()
        for x in page.get("items", []):
            out.append({"playlist_id": x["id"], "title": x["snippet"].get("title"),
                        "description": x["snippet"].get("description", ""),
                        "privacy_status": x.get("status", {}).get("privacyStatus"),
                        "video_count": x.get("contentDetails", {}).get("itemCount", 0)})
        token = page.get("nextPageToken")
        if not token:
            return out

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
def create_playlist(title: str, description: str = "", privacy_status: str = "public",
                    confirm: bool = False) -> dict:
    """Create a playlist only with confirm=true; inspect existing playlists first."""
    if not confirm:
        return {"created": False, "requires_confirmation": True}
    if privacy_status not in {"public", "unlisted", "private"}:
        raise ValueError("Invalid privacy_status.")
    api, _ = youtube()
    x = api.playlists().insert(part="snippet,status", body={
        "snippet": {"title": title, "description": description},
        "status": {"privacyStatus": privacy_status}}).execute()
    return {"created": True, "playlist_id": x["id"], "title": x["snippet"]["title"]}

@mcp.tool
def add_video_to_playlist(playlist_id: str, video_id: str, confirm: bool = False) -> dict:
    """Add one video after duplicate check; no removal or metadata edits."""
    api, _ = youtube()
    if any(x["video_id"] == video_id for x in items_in(api, playlist_id)):
        return {"added": False, "already_present": True}
    if not confirm:
        return {"added": False, "requires_confirmation": True}
    x = api.playlistItems().insert(part="snippet", body={"snippet": {
        "playlistId": playlist_id, "resourceId": {"kind": "youtube#video", "videoId": video_id}}}).execute()
    return {"added": True, "playlist_item_id": x["id"], "video_id": video_id}

@mcp.tool
def batch_add_videos(playlist_id: str, video_ids: list[str], confirm: bool = False) -> dict:
    """Preview or add up to 50 videos; duplicate-safe; requires confirm=true to write."""
    if len(video_ids) > 50:
        raise ValueError("Maximum batch size is 50.")
    api, _ = youtube()
    existing = {x["video_id"] for x in items_in(api, playlist_id)}
    already = [v for v in video_ids if v in existing]
    pending = [v for v in video_ids if v not in existing]
    if not confirm:
        return {"dry_run": True, "would_add": pending, "already_present": already}
    added = []
    for video_id in pending:
        x = api.playlistItems().insert(part="snippet", body={"snippet": {
            "playlistId": playlist_id, "resourceId": {"kind": "youtube#video", "videoId": video_id}}}).execute()
        added.append({"video_id": video_id, "playlist_item_id": x["id"]})
    return {"dry_run": False, "added": added, "already_present": already}

if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="0.0.0.0", port=int(os.getenv("PORT", "10000")))
