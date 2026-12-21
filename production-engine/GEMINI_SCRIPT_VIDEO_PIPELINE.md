# ASAI Free Gemini Studio — manual generation workflow

## Policy
- Zero paid video API calls. `GEMINI_VIDEO_ENABLED` remains false.
- No Gemini/Vertex API credentials are needed for manual clip creation.
- The owner uses the Gemini app/web UI only where their account offers a genuinely free video-generation option. If it asks for payment, credits, or a paid plan, stop and do not proceed.
- No automatic public YouTube publishing. Final video approval is recorded separately; existing upload endpoint remains a separate private-upload step.

## Mobile workflow
1. Open https://asai-irissa-production-engine.onrender.com/manual-gemini on Android.
2. Enter the existing `ENGINE_ADMIN_TOKEN` in the access field. Do not share it in chat or save it in public notes.
3. Enter a title, language, target duration, character bible and script. Use one scene/dialogue per line. Each scene must fit 3–15 seconds and the total duration must fit the number of scenes.
4. Create scene prompts. Use “Load/copy scene prompts” and paste each prompt into Gemini manually. Generate/download each scene as MP4 only if the account offers it without payment.
5. Select the matching scene number and upload the MP4. Server validates MP4 container, portrait orientation and nonzero duration. Repeat for every scene.
6. When all clips are uploaded, assemble. FFmpeg joins them; ffprobe checks portrait format, positive duration and audio stream.
7. Open and review the final preview. Then approve the final video. Any new clip upload/reassembly resets approval.
8. YouTube upload is a distinct action and remains private-first in the existing production engine. Public release requires a separate explicit decision.

## Endpoints
- `GET /manual-gemini`: mobile workflow UI.
- `POST /api/gemini/jobs`: create script job and scene prompts.
- `GET /api/gemini/jobs/{id}/prompt-pack`: retrieve prompt pack.
- `POST /api/gemini/jobs/{id}/manual-upload`: multipart form fields `scene` and `file`.
- `GET /api/gemini/jobs/{id}`: inspect progress.
- `POST /api/gemini/jobs/{id}/assemble`: assemble and run media QA.
- `GET /api/gemini/jobs/{id}/preview`: preview final MP4.
- `POST /api/gemini/jobs/{id}/approve`: approve exact assembled artifact.

All API endpoints require `Authorization: Bearer ENGINE_ADMIN_TOKEN`.

## Storage limitation
The Render service is currently free-tier and has no confirmed persistent disk. SQLite and uploaded media live on local service storage and may be lost on restart/redeploy. Treat this as a prototype handoff; download finished previews to the phone promptly. Durable storage requires a separately approved storage service.

## QA scope
Automated checks: MP4 container signature, file size, portrait orientation, positive duration, audio stream presence on assembled file, ordered scene presence and FFmpeg/ffprobe success. Human review remains required for Mallanna identity, Telugu lip-sync, visual continuity, comedy timing, dialogue accuracy and audio quality. No AI visual-quality claims are made.
