"""
Speech-to-Text service using OpenAI Whisper.
"""
import os
import tempfile
import logging
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

# Lazy load whisper to avoid startup delay
_whisper_model = None


def get_whisper_model(model_name: str = "base"):
    """
    Get or load the Whisper model.
    Uses lazy loading to avoid startup delay.
    """
    global _whisper_model

    if _whisper_model is None:
        try:
            import whisper
            logger.info(f"Loading Whisper model: {model_name}")
            _whisper_model = whisper.load_model(model_name)
            logger.info("Whisper model loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load Whisper model: {e}")
            raise

    return _whisper_model


class SpeechToTextService:
    """Service for transcribing audio to text using Whisper."""

    def __init__(self, model_name: str = "base"):
        """
        Initialize STT service.

        Args:
            model_name: Whisper model size. Options: tiny, base, small, medium, large, large-v3-turbo
                       Smaller models are faster but less accurate.
                       Default "base" for good balance of speed/accuracy on CPU.
        """
        self.model_name = model_name
        self._model = None
        self._use_openai_api = False
        self._openai_client = None

    def _get_model(self):
        """Get the Whisper model (lazy loaded)."""
        if self._model is None:
            self._model = get_whisper_model(self.model_name)
        return self._model

    def configure_openai_api(self, api_key: str):
        """
        Configure to use OpenAI's Whisper API instead of local model.
        This is faster and more accurate but requires API key and incurs costs.
        """
        try:
            from openai import OpenAI
            self._openai_client = OpenAI(api_key=api_key)
            self._use_openai_api = True
            logger.info("Configured STT to use OpenAI Whisper API")
        except Exception as e:
            logger.error(f"Failed to configure OpenAI API: {e}")
            self._use_openai_api = False

    async def transcribe(
        self,
        audio_data: bytes,
        filename: str = "audio.webm",
        language: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Transcribe audio to text.

        Args:
            audio_data: Raw audio bytes
            filename: Original filename (used to determine format)
            language: Optional language code (e.g., "en", "es")

        Returns:
            Dict with 'text', 'language', 'confidence', and 'segments'
        """
        # Save audio to temp file
        suffix = os.path.splitext(filename)[1] or ".webm"

        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(audio_data)
            tmp_path = tmp.name

        try:
            if self._use_openai_api and self._openai_client:
                return await self._transcribe_openai(tmp_path, language)
            else:
                return await self._transcribe_local(tmp_path, language)
        finally:
            # Clean up temp file
            try:
                os.unlink(tmp_path)
            except Exception:
                pass

    async def _transcribe_openai(
        self,
        audio_path: str,
        language: Optional[str] = None
    ) -> Dict[str, Any]:
        """Transcribe using OpenAI's Whisper API."""
        try:
            with open(audio_path, "rb") as audio_file:
                kwargs = {"model": "whisper-1", "file": audio_file}
                if language:
                    kwargs["language"] = language

                response = self._openai_client.audio.transcriptions.create(**kwargs)

            return {
                "text": response.text,
                "language": language or "en",
                "confidence": 0.95,  # API doesn't return confidence
                "segments": [],
                "source": "openai_api"
            }
        except Exception as e:
            logger.error(f"OpenAI transcription failed: {e}")
            # Fall back to local model
            return await self._transcribe_local(audio_path, language)

    async def _transcribe_local(
        self,
        audio_path: str,
        language: Optional[str] = None
    ) -> Dict[str, Any]:
        """Transcribe using local Whisper model."""
        try:
            model = self._get_model()

            # Transcribe with word-level timestamps
            options = {
                "fp16": False,  # Use FP32 for CPU compatibility
                "language": language,
            }

            result = model.transcribe(audio_path, **{k: v for k, v in options.items() if v is not None})

            # Calculate average confidence from segments
            segments = result.get("segments", [])
            if segments:
                avg_confidence = sum(
                    seg.get("no_speech_prob", 0) for seg in segments
                ) / len(segments)
                confidence = 1.0 - avg_confidence  # Convert no_speech_prob to confidence
            else:
                confidence = 0.0

            return {
                "text": result["text"].strip(),
                "language": result.get("language", language or "en"),
                "confidence": round(confidence, 3),
                "segments": [
                    {
                        "start": seg["start"],
                        "end": seg["end"],
                        "text": seg["text"]
                    }
                    for seg in segments
                ],
                "source": "local_whisper"
            }
        except Exception as e:
            logger.error(f"Local transcription failed: {e}")
            raise


# Singleton instance
_stt_service: Optional[SpeechToTextService] = None


def get_stt_service(model_name: str = "base") -> SpeechToTextService:
    """Get or create the STT service singleton."""
    global _stt_service

    if _stt_service is None:
        _stt_service = SpeechToTextService(model_name)

    return _stt_service
