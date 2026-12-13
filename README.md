# ASAI YouTube Playlist Manager

A remote MCP server for safely managing playlists on the ASAI YouTube channel through the YouTube Data API v3.

## Safety
- Verifies the authenticated channel ID before any operation.
- Read tools list playlists, list playlist items, and check duplicate membership.
- Playlist creation and video additions require explicit `confirm=true`.
- No tools for deleting playlists, removing videos, or editing existing video metadata.
- Batch additions are dry-run by default.

## Deploy on Render
1. Push this repository to GitHub.
2. In Render, choose **New + → Blueprint** and select this repository.
3. Deploy the service from `render.yaml`.
4. Add the Google OAuth environment variables in Render's dashboard; never commit secrets.

## Google OAuth environment variables
- `GOOGLE_CLIENT_ID`
- `GOOGLE_CLIENT_SECRET`
- `GOOGLE_REFRESH_TOKEN`
- `EXPECTED_CHANNEL_ID` (defaults to the ASAI channel ID)

The Google account used for OAuth must manage the intended YouTube channel. Verify the channel with the `verify_channel` tool before using any write operation.

## Local run
Install dependencies from `requirements.txt`, set the environment variables, then run `python server.py`.

This is a starter implementation. Test OAuth, deployment, and read-only operations before enabling playlist writes.