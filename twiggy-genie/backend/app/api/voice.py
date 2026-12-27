"""Server-side voice transcription using Groq Whisper (whisper-large-v3-turbo).

Works reliably across all browsers — including Brave, Firefox, Edge, Chrome, and
Safari — without depending on Google's cloud Web Speech API endpoint.
"""
from __future__ import annotations

import logging
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.agent.groq_pool import get_global_groq_pool
from app.auth.dependencies import get_current_user
from app.config import settings
from app.models.user import User

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/voice", tags=["voice"])

MAX_AUDIO_BYTES = 5 * 1024 * 1024  # 5 MB
_ALLOWED_EXTS = {".webm", ".mp4", ".m4a", ".wav", ".ogg", ".oga", ".mp3", ".mpeg", ".flac"}
_CONTENT_TYPE_TO_EXT = {
    "audio/webm": ".webm",
    "audio/mp4": ".m4a",
    "audio/x-m4a": ".m4a",
    "audio/m4a": ".m4a",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
    "audio/ogg": ".ogg",
    "audio/mpeg": ".mp3",
    "audio/mp3": ".mp3",
    "audio/flac": ".flac",
}


def _normalize_language(raw: str | None) -> str | None:
    if not raw:
        return None
    val = raw.strip().lower()
    if val.startswith("hi"):
        return "hi"
    if val.startswith("en"):
        return "en"
    return None


@router.post("/transcribe")
async def transcribe_voice(
    audio: UploadFile = File(...),
    language: str | None = Form(default=None),
    _user: User = Depends(get_current_user),
):
    keys = settings.get_groq_api_keys()
    if not keys:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Voice transcription is not configured (missing GROQ_API_KEY).",
        )

    data = await audio.read(MAX_AUDIO_BYTES + 1)
    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Audio recording is empty.",
        )
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Audio recording exceeds the 5 MB limit.",
        )

    raw_ct = (audio.content_type or "audio/webm").split(";")[0].strip().lower()
    orig_name = Path(audio.filename or "recording.webm").name
    ext = Path(orig_name).suffix.lower()
    if ext not in _ALLOWED_EXTS:
        ext = _CONTENT_TYPE_TO_EXT.get(raw_ct, ".webm")
        orig_name = f"recording{ext}"

    lang_code = _normalize_language(language)
    prompt_hint = (
        "Twiggy Genie food ordering in India. English and Hinglish dishes like "
        "paneer, biryani, dosa, chaat, moongfali, Jain, veg."
    )

    pool = get_global_groq_pool(
        keys,
        timeout_seconds=settings.groq_timeout_seconds,
        cooldown_seconds=settings.groq_key_cooldown_seconds,
    )

    try:
        resp, slot_used, failovers = await pool.create_audio_transcription(
            file_tuple=(orig_name, data, raw_ct or "audio/webm"),
            model="whisper-large-v3-turbo",
            language=lang_code,
            prompt=prompt_hint,
        )
    except Exception as exc:
        logger.warning("Voice transcription failed (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Voice transcription failed. Please try again or type your order.",
        ) from None

    text = (getattr(resp, "text", None) or "").strip()
    return {
        "text": text,
        "language": lang_code or "auto",
        "key_slot": slot_used,
        "failovers": failovers,
    }
