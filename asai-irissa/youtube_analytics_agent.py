"""Read-only YouTube Analytics API adapter for ASAI–IRISSA.

Requires OAuth refresh credentials stored only in the hosting provider's environment.
Required scopes on the refresh token: yt-analytics.readonly (plus youtube.readonly
if channel identity validation is enabled). This module never writes to YouTube.
"""
from datetime import date, timedelta
import os

def _credentials():
    client_id = os.getenv("GOOGLE_CLIENT_ID")
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET")
    refresh_token = os.getenv("GOOGLE_REFRESH_TOKEN")
    if not all([client_id, client_secret, refresh_token]):
        return None, "Missing GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET or GOOGLE_REFRESH_TOKEN in the IRISSA service environment."
    try:
        from google.oauth2.credentials import Credentials
        creds = Credentials(
            token=None,
            refresh_token=refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=client_id,
            client_secret=client_secret,
            scopes=["https://www.googleapis.com/auth/yt-analytics.readonly"],
        )
        return creds, None
    except Exception as exc:
        return None, f"Could not initialize read-only OAuth credentials: {exc}"

def fetch_channel_reports(days=90):
    """Fetch daily channel metrics and traffic-source distribution for the authenticated owner."""
    creds, error = _credentials()
    if error:
        return {"connected": False, "error": error}
    try:
        from googleapiclient.discovery import build
        service = build("youtubeAnalytics", "v2", credentials=creds, cache_discovery=False)
        end = date.today() - timedelta(days=1)
        start = end - timedelta(days=int(days)-1)
        common = {"ids":"channel==MINE","startDate":start.isoformat(),"endDate":end.isoformat()}
        daily = service.reports().query(
            **common,
            metrics="views,estimatedMinutesWatched,subscribersGained,subscribersLost,averageViewDuration",
            dimensions="day",
            sort="day",
            maxResults=200
        ).execute()
        traffic = service.reports().query(
            **common,
            metrics="views",
            dimensions="trafficSourceType",
            sort="-views",
            maxResults=50
        ).execute()
        return {
            "connected": True,
            "period": {"start":start.isoformat(),"end":end.isoformat()},
            "daily_headers":[x.get("name") for x in daily.get("columnHeaders",[])],
            "daily_rows":daily.get("rows",[]),
            "traffic_headers":[x.get("name") for x in traffic.get("columnHeaders",[])],
            "traffic_rows":traffic.get("rows",[]),
            "source":"YouTube Analytics API v2 · authenticated channel owner",
        }
    except Exception as exc:
        message = str(exc)
        if "403" in message or "insufficient" in message.lower():
            message += " Check that the OAuth refresh token was granted the yt-analytics.readonly scope and belongs to the channel owner."
        return {"connected": False, "error":message}
