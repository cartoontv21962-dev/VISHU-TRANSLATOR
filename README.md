# VoxLingo AI — Website Starter

## Run locally
1. Install Python 3.11+ and FFmpeg.
2. Open a terminal in this folder.
3. Run:
   ```bash
   python -m venv .venv
   # Windows: .venv\\Scripts\\activate
   # macOS/Linux: source .venv/bin/activate
   pip install -r requirements.txt
   uvicorn app:app --reload
   ```
4. Open http://127.0.0.1:8000

## Important
- This is a working starter/prototype, not a production-ready high-scale service.
- First transcription may be slow because the Whisper model downloads on first use.
- CPU processing can be slow; use a GPU worker for faster processing.
- The current prototype replaces the original audio with one translated narration track. It does not yet preserve speaker identity, create perfectly time-aligned dubbing, or generate subtitle files.
- Translation uses an online translation service; Edge TTS requires internet access. Check provider terms and availability before commercial use.
- For production: add login, file-size limits, resumable/chunked uploads, object storage, a Redis/Celery job queue, GPU workers, rate limits, malware scanning, automatic file deletion, monitoring, and a licensed translation/TTS provider.
- Keep uploaded videos private and only translate content you have permission to use.
