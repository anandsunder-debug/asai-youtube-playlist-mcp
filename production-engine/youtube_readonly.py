"""Read-only YouTube Data API + Analytics adapter for IRISSA."""
from __future__ import annotations
import re
from datetime import date, timedelta
from typing import Any
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

SCOPES = [
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]


def credentials_from_env():
    import os
    required = ["YOUTUBE_READONLY_CLIENT_ID", "YOUTUBE_READONLY_CLIENT_SECRET", "YOUTUBE_READONLY_REFRESH_TOKEN"]
    missing = [key for key in required if not os.getenv(key)]
    if missing:
        raise RuntimeError("Missing YouTube read-only OAuth configuration: " + ", ".join(missing))
    return Credentials(
        None, refresh_token=os.environ["YOUTUBE_READONLY_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YOUTUBE_READONLY_CLIENT_ID"],
        client_secret=os.environ["YOUTUBE_READONLY_CLIENT_SECRET"], scopes=SCOPES,
    )


def _duration_seconds(value: str) -> int:
    match = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", value or "")
    if not match:
        return 0
    h, m, s = (int(x or 0) for x in match.groups())
    return h * 3600 + m * 60 + s


def fetch_snapshot(channel_expected: str, days: int = 90, max_videos: int = 1000) -> dict[str, Any]:
    creds = credentials_from_env()
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    analytics = build("youtubeAnalytics", "v2", credentials=creds, cache_discovery=False)

    channels = yt.channels().list(part="id,snippet,contentDetails", mine=True).execute().get("items", [])
    if not channels or channels[0]["id"] != channel_expected:
        raise PermissionError("Authorized Google account does not own the configured ASAI channel")
    channel = channels[0]
    uploads = channel["contentDetails"]["relatedPlaylists"]["uploads"]

    ids, token = [], None
    while len(ids) < max_videos:
        response = yt.playlistItems().list(
            part="contentDetails", playlistId=uploads, maxResults=min(50, max_videos-len(ids)),
            pageToken=token
        ).execute()
        ids.extend(x["contentDetails"]["videoId"] for x in response.get("items", []))
        token = response.get("nextPageToken")
        if not token:
            break

    metadata = {}
    for offset in range(0, len(ids), 50):
        batch = yt.videos().list(
            part="snippet,contentDetails,statistics,status", id=",".join(ids[offset:offset+50])
        ).execute()
        for item in batch.get("items", []):
            snippet = item.get("snippet", {})
            stats = item.get("statistics", {})
            duration = item.get("contentDetails", {}).get("duration", "")
            metadata[item["id"]] = {
                "content_id": item["id"], "title": snippet.get("title", ""),
                "description": snippet.get("description", ""),
                "tags": snippet.get("tags", []),
                "language": snippet.get("defaultLanguage") or snippet.get("defaultAudioLanguage") or "unknown",
                "format": "short_candidate" if _duration_seconds(duration) <= 180 else "long",
                "published_at": snippet.get("publishedAt"),
                "views": int(stats.get("viewCount", 0)),
                "likes": int(stats["likeCount"]) if "likeCount" in stats else None,
                "comments": int(stats["commentCount"]) if "commentCount" in stats else None,
                "privacy_status": item.get("status", {}).get("privacyStatus"),
                "duration": duration,
                "engaged_views": None, "avg_viewed_pct": None, "subscribers": None,
            }

    end = date.today() - timedelta(days=1)
    start = end - timedelta(days=max(1, min(days, 365)))
    report = analytics.reports().query(
        ids="channel==MINE", startDate=start.isoformat(), endDate=end.isoformat(),
        metrics="views,engagedViews,averageViewPercentage,subscribersGained",
        dimensions="video", sort="-views", maxResults=200
    ).execute()
    headers = [h["name"] for h in report.get("columnHeaders", [])]
    metric_rows = {}
    for row in report.get("rows", []):
        values = dict(zip(headers, row))
        vid = values.get("video")
        if vid:
            metric_rows[vid] = values

    for vid, values in metric_rows.items():
        if vid not in metadata:
            continue
        metadata[vid]["engaged_views"] = values.get("engagedViews")
        metadata[vid]["avg_viewed_pct"] = values.get("averageViewPercentage")
        metadata[vid]["subscribers"] = values.get("subscribersGained")

    records = list(metadata.values())
    return {
        "channel": {"id": channel["id"], "title": channel.get("snippet", {}).get("title")},
        "captured_at": date.today().isoformat(),
        "analytics_window": {"start": start.isoformat(), "end": end.isoformat()},
        "records": records,
        "coverage": {
            "metadata_records": len(records), "requested_max_videos": max_videos,
            "analytics_metric_records": len(metric_rows),
            "analytics_top_video_limit": 200,
            "metrics_null_for_unreported_videos": True,
        },
        "source": "YouTube Data API v3 + YouTube Analytics API v2",
        "scopes": SCOPES,
    }
