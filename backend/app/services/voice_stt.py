import logging
from fastapi import HTTPException

from app.config import settings

logger = logging.getLogger("jansetu.voice_stt")


def transcribe_audio_bytes(audio_bytes: bytes, filename: str) -> dict[str, str]:
    """Transcribe Marathi/Hindi/English audio using Groq whisper-large-v3-turbo."""
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Empty audio file uploaded.")

    if not settings.groq_api_key.strip():
        raise HTTPException(
            status_code=503,
            detail="GROQ_API_KEY is not configured for Whisper STT.",
        )

    try:
        from groq import Groq

        client = Groq(api_key=settings.groq_api_key, timeout=20.0)
        transcription = client.audio.transcriptions.create(
            file=(filename or "audio.webm", audio_bytes),
            model="whisper-large-v3-turbo",
            response_format="verbose_json",
        )
        text = getattr(transcription, "text", "") or ""
        lang = getattr(transcription, "language", "en") or "en"
        lang_code = _normalize_lang(lang)
        return {"transcript": text.strip(), "detected_language": lang_code}
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Groq Whisper transcription failed: %s", exc)
        raise HTTPException(status_code=502, detail=f"Whisper STT error: {exc}") from exc


def _normalize_lang(lang: str) -> str:
    lower = lang.strip().lower()
    if lower.startswith("mr") or "marathi" in lower:
        return "mr"
    if lower.startswith("hi") or "hindi" in lower:
        return "hi"
    return "en"
