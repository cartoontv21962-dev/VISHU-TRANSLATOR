import os, uuid, shutil, subprocess, asyncio
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, UploadFile, File, Form, BackgroundTasks, HTTPException
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles

BASE = Path(__file__).parent
UPLOADS = BASE / "uploads"
OUTPUTS = BASE / "outputs"
UPLOADS.mkdir(exist_ok=True)
OUTPUTS.mkdir(exist_ok=True)

app = FastAPI(title="AI Voice & Video Translator")
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")

JOBS = {}

@app.get("/", response_class=HTMLResponse)
async def home():
    return (BASE / "static" / "index.html").read_text(encoding="utf-8")

def run_cmd(args):
    p = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr[-2500:] or "Command failed")

def process_video(job_id: str, input_path: Path, target_lang: str):
    """Prototype pipeline: Whisper transcription -> translation -> TTS -> FFmpeg audio replacement."""
    try:
        JOBS[job_id]["status"] = "transcribing"
        from faster_whisper import WhisperModel
        from deep_translator import GoogleTranslator
        import edge_tts

        model_size = os.getenv("WHISPER_MODEL", "small")
        model = WhisperModel(model_size, device="cpu", compute_type="int8")
        segments, info = model.transcribe(str(input_path), vad_filter=True)
        pieces = []
        for seg in segments:
            original = (seg.text or "").strip()
            if not original:
                continue
            translated = GoogleTranslator(source="auto", target=target_lang).translate(original)
            pieces.append((max(0, seg.start), max(0.1, seg.end), translated))

        if not pieces:
            raise RuntimeError("Speech was not detected in this video.")

        JOBS[job_id]["status"] = "creating_voice"
        voice_map = {
            "en": "en-US-AriaNeural", "hi": "hi-IN-SwaraNeural",
            "gu": "gu-IN-DhwaniNeural", "es": "es-ES-ElviraNeural",
            "fr": "fr-FR-DeniseNeural", "de": "de-DE-KatjaNeural",
            "ta": "ta-IN-PallaviNeural", "te": "te-IN-ShrutiNeural",
            "pt": "pt-BR-FranciscaNeural", "ja": "ja-JP-NanamiNeural",
            "ko": "ko-KR-SunHiNeural", "ar": "ar-EG-SalmaNeural"
        }
        voice = voice_map.get(target_lang, "en-US-AriaNeural")
        # Create one translated speech track. Timing is approximate in this starter version.
        text = " ".join(t for _, _, t in pieces)
        audio_path = OUTPUTS / f"{job_id}.mp3"
        async def make_tts():
            communicate = edge_tts.Communicate(text, voice)
            await communicate.save(str(audio_path))
        asyncio.run(make_tts())

        JOBS[job_id]["status"] = "rendering"
        out_path = OUTPUTS / f"{job_id}.mp4"
        # Keep original video; replace its audio with generated translation.
        run_cmd([
            "ffmpeg", "-y", "-i", str(input_path), "-i", str(audio_path),
            "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
            "-c:a", "aac", "-shortest", "-movflags", "+faststart", str(out_path)
        ])
        JOBS[job_id].update(status="completed", download_url=f"/download/{job_id}", error=None)
    except Exception as e:
        JOBS[job_id].update(status="failed", error=str(e))
    finally:
        try:
            input_path.unlink(missing_ok=True)
        except Exception:
            pass

@app.post("/api/translate")
async def translate_video(
    background_tasks: BackgroundTasks,
    video: UploadFile = File(...),
    target_language: str = Form(...)
):
    allowed = {".mp4", ".mov", ".mkv", ".webm", ".avi"}
    suffix = Path(video.filename or "").suffix.lower()
    if suffix not in allowed:
        raise HTTPException(400, "Please upload MP4, MOV, MKV, WEBM or AVI video.")
    job_id = uuid.uuid4().hex[:12]
    input_path = UPLOADS / f"{job_id}{suffix}"
    with input_path.open("wb") as f:
        shutil.copyfileobj(video.file, f)
    JOBS[job_id] = {"status": "queued", "error": None, "download_url": None}
    background_tasks.add_task(process_video, job_id, input_path, target_language)
    return {"job_id": job_id, "status": "queued"}

@app.get("/api/status/{job_id}")
async def status(job_id: str):
    if job_id not in JOBS:
        raise HTTPException(404, "Job not found.")
    return JOBS[job_id]

@app.get("/download/{job_id}")
async def download(job_id: str):
    path = OUTPUTS / f"{job_id}.mp4"
    if job_id not in JOBS or not path.exists():
        raise HTTPException(404, "Translated video is not ready.")
    return FileResponse(path, media_type="video/mp4", filename=f"translated-{job_id}.mp4")
