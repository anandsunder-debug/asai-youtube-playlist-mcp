# ASAI YouTube Playlist Manager

A mobile-friendly dashboard and remote MCP server for the ASAI YouTube channel.

## Dashboard deployment
1. Deploy this repository as a Render Blueprint.
2. In Render → Environment, keep the existing Google OAuth values and add `ADMIN_TOKEN` as a long, random secret (at least 32 random bytes). Do not put it in GitHub or share it in chat.
3. Wait for the service to redeploy.
4. Open `https://asai-youtube-playlist-mcp.onrender.com/dashboard` on your phone.
5. Paste the ADMIN_TOKEN into the dashboard and select **Connect & preview**.
6. Review playlist matches and duplicates. Only after review, tick the approval checkbox and select **Apply approved additions**.

The dashboard recomputes the preview immediately before applying and checks membership again before each insert. It uses existing playlists by exact title; if a playlist is missing or ambiguous, it stops rather than creating one.

## MCP endpoint
The MCP transport is mounted at `/mcp` and protected by the same bearer token. Configure an MCP client with endpoint `https://asai-youtube-playlist-mcp.onrender.com/mcp` and bearer-token authentication where supported.

## Safety
- Verifies the authenticated YouTube channel ID before reads or writes.
- Dashboard preview is read-only.
- Writes require an explicit confirmation click.
- Duplicate membership is checked before each addition.
- No tools or routes remove videos, delete playlists, create playlists, or edit video metadata.
- The unassigned video `kXWXCtpCKM0` is left untouched.
- Existing memberships are preserved.
- Google OAuth secrets and ADMIN_TOKEN belong only in Render environment variables.

## Environment variables
- `GOOGLE_CLIENT_ID`
- `GOOGLE_CLIENT_SECRET`
- `GOOGLE_REFRESH_TOKEN`
- `ADMIN_TOKEN` (new dashboard and MCP bearer secret)
- `EXPECTED_CHANNEL_ID`
