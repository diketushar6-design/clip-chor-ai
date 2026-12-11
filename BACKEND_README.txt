CLIP CHOR AI — YouTube AI highlight backend starter

WHAT IT DOES
- Uses YouTube Data API OAuth for the Google account that owns/manages the video.
- Reads an accessible caption track and asks OpenAI to suggest timestamped highlights.
- Returns title, clip start/end, hook, reason, title and score.

IMPORTANT
- It does NOT download YouTube video files or render MP4 clips.
- Official YouTube captions download requires channel/video owner or editor authorization and an accessible caption track.
- Actual MP4 rendering requires a creator-authorized video file/source. This is a single-user starter; OAuth token is in memory and resets on service restart. Do not use as a public multi-user service.

IPHONE DEPLOY
1. Extract this ZIP in iPhone Files.
2. Upload main.py, requirements.txt and render.yaml to the ROOT of GitHub repo clip-chor-ai.
3. Create a Render account at render.com, connect GitHub and deploy the Blueprint from this repository.
4. Set Render environment variables: OPENAI_API_KEY, GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REDIRECT_URI, FRONTEND_ORIGIN.
5. GOOGLE_REDIRECT_URI must be https://YOUR-SERVICE.onrender.com/auth/callback.
6. In Google Cloud Console enable YouTube Data API v3. Create OAuth Client ID = Web application. Add the exact Render callback URL to Authorized redirect URIs. Configure OAuth consent screen and add your Google account as test user if app is in Testing.
7. Open https://YOUR-SERVICE.onrender.com/auth/google and authorize the Google account managing the YouTube video.
8. Health check: /health. Auth status: /auth/status.
9. POST /api/analyze JSON: {"youtube_url":"https://www.youtube.com/watch?v=VIDEO_ID"}.

Never put API keys or OAuth secrets in index.html or GitHub. Keep them only in Render environment variables.
