"""
Text-to-Speech service using Coqui TTS / edge-tts.
"""
import os
import uuid
import asyncio
import tempfile
import logging
from pathlib import Path
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

# Audio output directory
AUDIO_OUTPUT_DIR = Path("data/audio")
AUDIO_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Voice presets for the DM and NPCs
VOICE_PRESETS = {
    "dm": {
        "name": "Dungeon Master",
        "voice": "en-US-GuyNeural",  # Deep male voice
        "rate": "-5%",
        "pitch": "-10Hz",
    },
    "narrator": {
        "name": "Narrator",
        "voice": "en-GB-RyanNeural",  # British narrator
        "rate": "-10%",
        "pitch": "-5Hz",
    },
    "wise_elder": {
        "name": "Wise Elder",
        "voice": "en-US-ChristopherNeural",  # Older male
        "rate": "-15%",
        "pitch": "-15Hz",
    },
    "young_hero": {
        "name": "Young Hero",
        "voice": "en-US-JasonNeural",
        "rate": "+0%",
        "pitch": "+5Hz",
    },
    "mysterious": {
        "name": "Mysterious Figure",
        "voice": "en-US-AriaNeural",  # Soft female
        "rate": "-10%",
        "pitch": "-5Hz",
    },
    "tavern_keeper": {
        "name": "Tavern Keeper",
        "voice": "en-AU-WilliamNeural",  # Friendly Australian
        "rate": "+5%",
        "pitch": "+0Hz",
    },
    "villain": {
        "name": "Villain",
        "voice": "en-US-DavisNeural",
        "rate": "-10%",
        "pitch": "-20Hz",
    },
}


class TextToSpeechService:
    """Service for converting text to speech."""

    def __init__(self):
        """Initialize TTS service."""
        self._edge_tts_available = False
        self._coqui_tts_available = False
        self._coqui_model = None
        self._check_available_backends()

    def _check_available_backends(self):
        """Check which TTS backends are available."""
        # Check for edge-tts (Microsoft Azure voices, free, no API key)
        try:
            import edge_tts
            self._edge_tts_available = True
            logger.info("edge-tts backend available")
        except ImportError:
            logger.warning("edge-tts not available")

        # Check for Coqui TTS (local models)
        try:
            from TTS.api import TTS
            self._coqui_tts_available = True
            logger.info("Coqui TTS backend available")
        except ImportError:
            logger.warning("Coqui TTS not available")

    def _get_coqui_model(self):
        """Load Coqui TTS model (lazy loading)."""
        if self._coqui_model is None and self._coqui_tts_available:
            try:
                from TTS.api import TTS
                # Use a fast model for real-time generation
                self._coqui_model = TTS(model_name="tts_models/en/ljspeech/tacotron2-DDC")
                logger.info("Coqui TTS model loaded")
            except Exception as e:
                logger.error(f"Failed to load Coqui TTS: {e}")
                self._coqui_tts_available = False
        return self._coqui_model

    async def synthesize(
        self,
        text: str,
        voice: str = "dm",
        output_format: str = "mp3"
    ) -> Dict[str, Any]:
        """
        Synthesize speech from text.

        Args:
            text: Text to convert to speech
            voice: Voice preset name or edge-tts voice ID
            output_format: Output audio format (mp3, wav)

        Returns:
            Dict with 'audio_path', 'audio_url', 'duration', and 'voice'
        """
        # Get voice preset or use as-is
        preset = VOICE_PRESETS.get(voice, VOICE_PRESETS["dm"])

        # Generate unique filename
        audio_id = str(uuid.uuid4())[:8]
        filename = f"tts_{audio_id}.{output_format}"
        output_path = AUDIO_OUTPUT_DIR / filename

        try:
            if self._edge_tts_available:
                duration = await self._synthesize_edge_tts(
                    text, preset, str(output_path)
                )
            elif self._coqui_tts_available:
                duration = await self._synthesize_coqui(text, str(output_path))
            else:
                raise RuntimeError("No TTS backend available")

            return {
                "audio_path": str(output_path),
                "audio_url": f"/api/voice/audio/{filename}",
                "duration": duration,
                "voice": preset["name"],
                "text": text[:100] + "..." if len(text) > 100 else text,
            }
        except Exception as e:
            logger.error(f"TTS synthesis failed: {e}")
            raise

    async def _synthesize_edge_tts(
        self,
        text: str,
        preset: Dict[str, str],
        output_path: str
    ) -> float:
        """Synthesize using edge-tts (Microsoft Azure)."""
        import edge_tts

        # Create communicate object with voice settings
        communicate = edge_tts.Communicate(
            text,
            voice=preset["voice"],
            rate=preset.get("rate", "+0%"),
            pitch=preset.get("pitch", "+0Hz"),
        )

        # Save to file
        await communicate.save(output_path)

        # Estimate duration (rough: ~150 words per minute)
        word_count = len(text.split())
        duration = (word_count / 150) * 60

        return round(duration, 2)

    async def _synthesize_coqui(self, text: str, output_path: str) -> float:
        """Synthesize using Coqui TTS (local)."""
        model = self._get_coqui_model()
        if model is None:
            raise RuntimeError("Coqui TTS model not loaded")

        # Run synthesis in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            None,
            lambda: model.tts_to_file(text=text, file_path=output_path)
        )

        # Get actual duration from audio file
        try:
            import wave
            with wave.open(output_path, 'rb') as wav:
                frames = wav.getnframes()
                rate = wav.getframerate()
                duration = frames / float(rate)
        except Exception:
            # Estimate if can't read
            word_count = len(text.split())
            duration = (word_count / 150) * 60

        return round(duration, 2)

    def get_available_voices(self) -> Dict[str, Any]:
        """Get list of available voice presets."""
        return {
            "presets": [
                {"id": k, "name": v["name"], "voice": v["voice"]}
                for k, v in VOICE_PRESETS.items()
            ],
            "backend": "edge_tts" if self._edge_tts_available else "coqui_tts",
        }

    def cleanup_old_files(self, max_age_hours: int = 24):
        """Remove old audio files."""
        import time

        current_time = time.time()
        max_age_seconds = max_age_hours * 3600

        for file_path in AUDIO_OUTPUT_DIR.glob("tts_*"):
            if current_time - file_path.stat().st_mtime > max_age_seconds:
                try:
                    file_path.unlink()
                    logger.debug(f"Cleaned up old audio file: {file_path}")
                except Exception as e:
                    logger.warning(f"Failed to delete {file_path}: {e}")


# Singleton instance
_tts_service: Optional[TextToSpeechService] = None


def get_tts_service() -> TextToSpeechService:
    """Get or create the TTS service singleton."""
    global _tts_service

    if _tts_service is None:
        _tts_service = TextToSpeechService()

    return _tts_service
