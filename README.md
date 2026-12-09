# SIGMA CUT — Desktop (Windows)

Turn long videos into viral 9:16 clips with AI: automatic transcription,
viral-moment detection and animated captions. SIGMA CUT runs entirely on
your own PC — no server, no sign-up.

## How to use

1. **Run `SigmaCut.exe`** — the app starts and your browser opens
   automatically at the SIGMA CUT page (http://127.0.0.1:8900).
2. **Open Settings and paste your free Groq API key(s).**
   Transcription is done with Groq's Whisper API using *your own* key:
   - Go to [groq.com](https://groq.com/) → sign up free → Console →
     **API Keys** → create a key.
   - You can save up to 3 keys in Settings; if one hits Groq's free rate
     limit, SIGMA CUT automatically switches to the next one.
   - Keys are stored only on your PC, in
     `%APPDATA%\SigmaCut\settings.json`.
3. **Paste a video link** (YouTube / Facebook) or upload a video file
   (max 600 MB, max 30 minutes), choose how many clips you want, and click
   **Get Viral Clips**.
4. **Download your clips** — 9:16 MP4 files with animated captions, ready
   for TikTok, Reels and Shorts.

## Support

Need help? Join our WhatsApp Channel (Support):
https://whatsapp.com/channel/0029VbE0bx5BKfhvceuZrE1I

## Notes

- An internet connection is needed for video downloads and the Groq
  transcription API. Everything else (clip rendering) happens locally.
- Your finished clips are saved in `%APPDATA%\SigmaCut\jobs\`.
- To quit the app completely, end `SigmaCut.exe` from Task Manager.
