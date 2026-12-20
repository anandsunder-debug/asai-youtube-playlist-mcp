# IRISSA live YouTube read-only connection

## What this integration reads
- YouTube Data API v3: owned-channel upload playlist, video title, description, tags, language, duration, publish date, privacy status and public counters.
- YouTube Analytics API v2: views, engaged views, average percentage viewed and subscribers gained, by video, for a bounded recent period.
- It verifies that the Google account owns the configured ASAI channel before returning observations.

## OAuth scopes
- `https://www.googleapis.com/auth/youtube.readonly`
- `https://www.googleapis.com/auth/yt-analytics.readonly`

This adapter does not request upload, edit or channel-management scopes. The existing private-upload workflow remains separately configured and unchanged.

## Render environment variables
Set these in the existing production-engine service only after reviewing the PR:
- `YOUTUBE_READONLY_CLIENT_ID`: OAuth client ID from a new Google Cloud **Web application** OAuth client. The existing Desktop client is not suitable for this hosted callback.
- `YOUTUBE_READONLY_CLIENT_SECRET`: OAuth client secret for that Web application client.
- `YOUTUBE_OAUTH_REDIRECT_URI`: exact callback URL, `https://asai-irissa-production-engine.onrender.com/api/irissa/youtube/oauth/callback`.
- `YOUTUBE_READONLY_REFRESH_TOKEN`: created by the owner authorization flow.
- Existing `ENGINE_ADMIN_TOKEN` and `EXPECTED_CHANNEL_ID` remain unchanged.

Create a Web application OAuth client in Google Cloud Console and add the exact callback URI to its authorized redirect URIs. Do not change or replace any existing publishing OAuth variables; the read-only integration uses separate variable names. Configure the OAuth consent screen for the two read-only scopes. Do not paste credentials into chat or commit them to GitHub.

## Owner authorization
1. Deploy the reviewed PR after the environment variables (except refresh token) and redirect URI are configured.
2. Call authenticated `GET /api/irissa/youtube/oauth/start` with the engine admin token.
3. Open the returned Google authorization URL, sign in as the account that owns ASAI, and approve the read-only scopes.
4. The callback exchanges the authorization code and displays the refresh token once. Copy it directly into Render's `YOUTUBE_READONLY_REFRESH_TOKEN` environment variable, then restart the service. Never send it in chat.
5. Verify `GET /api/irissa/youtube/status`, then call `POST /api/irissa/youtube/snapshot`.

## Data limitations
The adapter reads up to 1,000 uploads and requests per-video analytics for the top 200 videos by views in the selected window. Analytics for other videos remain null, not zero. It does not infer global trends or audience demographics. The snapshot endpoint is an on-demand read, not a scheduler. Render's current filesystem/SQLite may be ephemeral; durable historical snapshots and automatic scheduling are a separate storage/scheduler milestone.
