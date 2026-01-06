"""
Voice processing routes (STT/TTS).
"""
import os
import logging
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.security import get_current_player_id

logger = logging.getLogger(__name__)

router = APIRouter()

# Audio output directory
AUDIO_OUTPUT_DIR = Path("data/audio")
AUDIO_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


class TTSRequest(BaseModel):
    """Request body for text-to-speech."""
    text: str = Field(..., min_length=1, max_length=5000, description="Text to synthesize")
    voice: str = Field(default="dm", description="Voice preset ID")


class TTSResponse(BaseModel):
    """Response from text-to-speech."""
    audio_url: str
    duration: float
    voice: str
    text: str


class STTResponse(BaseModel):
    """Response from speech-to-text."""
    text: str
    language: str
    confidence: float


@router.post("/stt", response_model=STTResponse)
async def speech_to_text(
    audio: UploadFile = File(..., description="Audio file to transcribe (WAV, MP3, WebM)"),
    language: Optional[str] = Query(None, description="Language code (e.g., 'en', 'es')"),
    player_id: str = Depends(get_current_player_id)
):
    """
    Transcribe audio to text using Whisper.

    Accepts WAV, MP3, or WebM audio files up to 25MB.
    Returns transcribed text with confidence score.
    """
    if not settings.ENABLE_VOICE:
        raise HTTPException(status_code=503, detail="Voice features are disabled")

    # Validate file type
    allowed_types = ["audio/wav", "audio/mpeg", "audio/webm", "audio/mp3", "audio/wave", "audio/x-wav"]
    content_type = audio.content_type or ""

    # Also check by extension
    ext = os.path.splitext(audio.filename or "")[1].lower()
    allowed_ext = [".wav", ".mp3", ".webm", ".m4a", ".ogg"]

    if content_type not in allowed_types and ext not in allowed_ext:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid audio format. Allowed: WAV, MP3, WebM. Got: {content_type}"
        )

    # Read audio data
    try:
        audio_data = await audio.read()
    except Exception as e:
        logger.error(f"Failed to read audio file: {e}")
        raise HTTPException(status_code=400, detail="Failed to read audio file")

    # Check file size (max 25MB)
    if len(audio_data) > 25 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Audio file too large. Max size: 25MB")

    # Transcribe
    try:
        from app.services.voice.stt import get_stt_service

        stt = get_stt_service(model_name="base")

        # Configure OpenAI API if available for better quality
        if settings.OPENAI_API_KEY:
            stt.configure_openai_api(settings.OPENAI_API_KEY)

        result = await stt.transcribe(
            audio_data=audio_data,
            filename=audio.filename or "audio.webm",
            language=language
        )

        return STTResponse(
            text=result["text"],
            language=result["language"],
            confidence=result["confidence"]
        )
    except Exception as e:
        logger.error(f"Transcription failed: {e}")
        raise HTTPException(status_code=500, detail=f"Transcription failed: {str(e)}")


@router.post("/tts", response_model=TTSResponse)
async def text_to_speech(
    request: TTSRequest,
    player_id: str = Depends(get_current_player_id)
):
    """
    Generate speech from text.

    Available voice presets:
    - dm: Deep Dungeon Master voice
    - narrator: British narrator
    - wise_elder: Slow, wise old voice
    - young_hero: Energetic young voice
    - mysterious: Soft, mysterious voice
    - tavern_keeper: Friendly Australian accent
    - villain: Deep, menacing voice

    Returns URL to generated audio file.
    """
    if not settings.ENABLE_VOICE:
        raise HTTPException(status_code=503, detail="Voice features are disabled")

    try:
        from app.services.voice.tts import get_tts_service

        tts = get_tts_service()
        result = await tts.synthesize(
            text=request.text,
            voice=request.voice,
            output_format="mp3"
        )

        return TTSResponse(
            audio_url=result["audio_url"],
            duration=result["duration"],
            voice=result["voice"],
            text=result["text"]
        )
    except Exception as e:
        logger.error(f"TTS synthesis failed: {e}")
        raise HTTPException(status_code=500, detail=f"Speech synthesis failed: {str(e)}")


@router.get("/voices")
async def get_voices():
    """
    Get list of available voice presets.
    """
    try:
        from app.services.voice.tts import get_tts_service

        tts = get_tts_service()
        return tts.get_available_voices()
    except Exception as e:
        logger.error(f"Failed to get voices: {e}")
        raise HTTPException(status_code=500, detail="Failed to get voice list")


@router.get("/audio/{filename}")
async def get_audio(filename: str):
    """
    Serve generated audio file.
    """
    # Sanitize filename
    safe_filename = os.path.basename(filename)
    file_path = AUDIO_OUTPUT_DIR / safe_filename

    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Audio file not found")

    # Determine media type
    ext = file_path.suffix.lower()
    media_types = {
        ".mp3": "audio/mpeg",
        ".wav": "audio/wav",
        ".webm": "audio/webm",
        ".ogg": "audio/ogg",
    }
    media_type = media_types.get(ext, "audio/mpeg")

    return FileResponse(
        path=str(file_path),
        media_type=media_type,
        filename=safe_filename
    )


@router.get("/status")
async def voice_status():
    """
    Check voice service status.
    """
    status = {
        "enabled": settings.ENABLE_VOICE,
        "stt": {"available": False, "backend": None},
        "tts": {"available": False, "backend": None},
    }

    if settings.ENABLE_VOICE:
        # Check STT
        try:
            if settings.OPENAI_API_KEY:
                status["stt"]["available"] = True
                status["stt"]["backend"] = "openai_whisper_api"
            else:
                import whisper
                status["stt"]["available"] = True
                status["stt"]["backend"] = "local_whisper"
        except ImportError:
            pass

        # Check TTS
        try:
            import edge_tts
            status["tts"]["available"] = True
            status["tts"]["backend"] = "edge_tts"
        except ImportError:
            try:
                from TTS.api import TTS
                status["tts"]["available"] = True
                status["tts"]["backend"] = "coqui_tts"
            except ImportError:
                pass

    return status
