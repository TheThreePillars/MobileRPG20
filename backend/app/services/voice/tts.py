"""
Text-to-Speech service using Chatterbox TTS (primary), Piper TTS, and edge-tts.
All are completely free - no API keys required.

Chatterbox: Best quality, supports voice cloning, emotional control
Piper: Good offline fallback
Edge-TTS: Online fallback (Microsoft Azure)
"""
import os
import uuid
import asyncio
import wave
import logging
import threading
import time
from pathlib import Path
from typing import Optional, Dict, Any, List
from concurrent.futures import ThreadPoolExecutor

from app.core.config import settings

logger = logging.getLogger(__name__)

# Audio output directory
AUDIO_OUTPUT_DIR = Path("data/audio")
AUDIO_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Voice clones directory (for Chatterbox)
VOICE_CLONES_DIR = Path("data/voice_clones")
VOICE_CLONES_DIR.mkdir(parents=True, exist_ok=True)

# Piper voice models directory
PIPER_VOICES_DIR = Path("data/piper_voices")
PIPER_VOICES_DIR.mkdir(parents=True, exist_ok=True)

# Thread pool for running sync operations in async context
_executor = ThreadPoolExecutor(max_workers=2)

# Chatterbox voice presets - emotional/style variations
CHATTERBOX_PRESETS = {
    "dm": {
        "name": "Dungeon Master",
        "exaggeration": 0.3,  # Slight dramatic flair
        "cfg_weight": 0.5,
    },
    "narrator": {
        "name": "Narrator",
        "exaggeration": 0.2,  # Calm, measured
        "cfg_weight": 0.4,
    },
    "villain": {
        "name": "Villain",
        "exaggeration": 0.6,  # More dramatic
        "cfg_weight": 0.7,
    },
    "wise_elder": {
        "name": "Wise Elder",
        "exaggeration": 0.15,  # Calm wisdom
        "cfg_weight": 0.3,
    },
    "young_hero": {
        "name": "Young Hero",
        "exaggeration": 0.4,  # Energetic
        "cfg_weight": 0.5,
    },
    "mysterious": {
        "name": "Mysterious Figure",
        "exaggeration": 0.35,
        "cfg_weight": 0.6,
    },
    "tavern_keeper": {
        "name": "Tavern Keeper",
        "exaggeration": 0.25,  # Friendly
        "cfg_weight": 0.4,
    },
    # NPC voice types
    "goblin": {
        "name": "Goblin",
        "exaggeration": 0.7,  # Screechy, exaggerated
        "cfg_weight": 0.8,
    },
    "dragon": {
        "name": "Dragon",
        "exaggeration": 0.5,
        "cfg_weight": 0.6,
    },
    "elf": {
        "name": "Elf",
        "exaggeration": 0.2,  # Elegant
        "cfg_weight": 0.3,
    },
    "dwarf": {
        "name": "Dwarf",
        "exaggeration": 0.4,
        "cfg_weight": 0.5,
    },
    "orc": {
        "name": "Orc",
        "exaggeration": 0.6,
        "cfg_weight": 0.7,
    },
}

# Piper voice presets (fallback)
PIPER_VOICES = {
    "dm": {"name": "Dungeon Master", "model": "en_US-lessac-medium", "length_scale": 1.1},
    "narrator": {"name": "Narrator", "model": "en_GB-alan-medium", "length_scale": 1.15},
    "villain": {"name": "Villain", "model": "en_US-lessac-medium", "length_scale": 1.2},
    "wise_elder": {"name": "Wise Elder", "model": "en_US-lessac-medium", "length_scale": 1.25},
}

# Edge-TTS voice presets (online fallback)
EDGE_TTS_VOICES = {
    "dm": {"name": "Dungeon Master", "voice": "en-US-GuyNeural", "rate": "-5%", "pitch": "-10Hz"},
    "narrator": {"name": "Narrator", "voice": "en-GB-RyanNeural", "rate": "-10%", "pitch": "-5Hz"},
    "villain": {"name": "Villain", "voice": "en-US-DavisNeural", "rate": "-10%", "pitch": "-20Hz"},
    "wise_elder": {"name": "Wise Elder", "voice": "en-US-ChristopherNeural", "rate": "-15%", "pitch": "-15Hz"},
}


class TextToSpeechService:
    """Service for converting text to speech using free TTS engines."""

    def __init__(self):
        """Initialize TTS service."""
        self._chatterbox_available = False
        self._chatterbox_model = None
        self._piper_available = False
        self._edge_tts_available = False
        self._device = "cpu"
        self._piper_voice_cache = {}
        self._piper_voice_lock = threading.Lock()
        self._check_available_backends()

    def _check_available_backends(self):
        """Check which TTS backends are available."""
        # Check for Chatterbox TTS (primary - best quality)
        try:
            import torch
            from chatterbox.tts import ChatterboxTTS

            self._chatterbox_available = True
            # Use GPU if available
            if torch.cuda.is_available():
                self._device = "cuda"
            elif hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
                self._device = "mps"  # Apple Silicon
            logger.info(f"Chatterbox TTS available (primary, device: {self._device})")
        except ImportError as e:
            logger.warning(f"Chatterbox TTS not available: {e}")
            logger.warning("Install with: pip install chatterbox-tts torch torchaudio")

        # Check for Piper TTS (offline fallback)
        try:
            from piper import PiperVoice
            self._piper_available = True
            logger.info("Piper TTS available (offline fallback)")
        except ImportError:
            logger.warning("Piper TTS not installed")

        # Check for edge-tts (online fallback)
        try:
            import edge_tts
            self._edge_tts_available = True
            logger.info("edge-tts available (online fallback)")
        except ImportError:
            logger.warning("edge-tts not available")

    def _get_chatterbox_model(self):
        """Load or get cached Chatterbox model (lazy loading)."""
        if self._chatterbox_model is None:
            from chatterbox.tts import ChatterboxTTS
            logger.info(f"Loading Chatterbox model on {self._device}...")
            self._chatterbox_model = ChatterboxTTS.from_pretrained(device=self._device)
            logger.info("Chatterbox model loaded successfully")
        return self._chatterbox_model

    def _synthesize_chatterbox_sync(
        self,
        text: str,
        voice_key: str,
        output_path: str,
        voice_clone_path: Optional[str] = None
    ) -> float:
        """Synthesize using Chatterbox TTS (synchronous, runs in thread pool)."""
        import torch
        import torchaudio

        model = self._get_chatterbox_model()
        preset = CHATTERBOX_PRESETS.get(voice_key, CHATTERBOX_PRESETS["dm"])

        # CPU optimization: Use fewer diffusion steps (default is 1000)
        # Lower steps = faster but slightly lower quality
        # 25 steps on CPU is ~4x faster than 50 with acceptable quality
        num_steps = 25 if self._device == "cpu" else 100

        # Generate speech
        with torch.inference_mode():
            if voice_clone_path and Path(voice_clone_path).exists():
                # Use voice cloning
                wav = model.generate(
                    text,
                    audio_prompt_path=voice_clone_path,
                    exaggeration=preset["exaggeration"],
                    cfg_weight=preset["cfg_weight"],
                    num_steps=num_steps,
                )
            else:
                # Use default voice with style
                wav = model.generate(
                    text,
                    exaggeration=preset["exaggeration"],
                    cfg_weight=preset["cfg_weight"],
                    num_steps=num_steps,
                )

        # Save to file (use WAV format - works without FFmpeg)
        # Change extension to .wav if it was .mp3
        actual_output_path = output_path
        if output_path.endswith('.mp3'):
            actual_output_path = output_path.replace('.mp3', '.wav')
        torchaudio.save(actual_output_path, wav, model.sr, format="wav")

        # Calculate duration
        duration = wav.shape[1] / model.sr
        # Return tuple of (duration, actual_path) so caller knows the real filename
        return (round(duration, 2), actual_output_path)

    def _get_piper_voice(self, model_name: str):
        """Load Piper voice model."""
        from piper import PiperVoice

        with self._piper_voice_lock:
            cached = self._piper_voice_cache.get(model_name)
        if cached:
            return cached

        model_path = PIPER_VOICES_DIR / f"{model_name}.onnx"
        config_path = PIPER_VOICES_DIR / f"{model_name}.onnx.json"

        if not model_path.exists():
            self._download_piper_model(model_name)

        voice = PiperVoice.load(str(model_path), config_path=str(config_path))
        with self._piper_voice_lock:
            self._piper_voice_cache[model_name] = voice
        return voice

    def _download_piper_model(self, model_name: str):
        """Download a Piper voice model."""
        import urllib.request

        base_url = "https://huggingface.co/rhasspy/piper-voices/resolve/main"
        parts = model_name.split("-")
        lang = parts[0][:2]
        locale = parts[0]
        voice = parts[1]
        quality = parts[2] if len(parts) > 2 else "medium"
        model_dir = f"{lang}/{locale}/{voice}/{quality}"

        onnx_url = f"{base_url}/{model_dir}/{model_name}.onnx"
        onnx_path = PIPER_VOICES_DIR / f"{model_name}.onnx"
        logger.info(f"Downloading {onnx_url}")
        urllib.request.urlretrieve(onnx_url, onnx_path)

        json_url = f"{base_url}/{model_dir}/{model_name}.onnx.json"
        json_path = PIPER_VOICES_DIR / f"{model_name}.onnx.json"
        urllib.request.urlretrieve(json_url, json_path)

        logger.info(f"Downloaded Piper voice: {model_name}")

    def _synthesize_piper_sync(self, text: str, voice_key: str, output_path: str) -> float:
        """Synthesize using Piper TTS."""
        settings = PIPER_VOICES.get(voice_key, PIPER_VOICES["dm"])
        voice = self._get_piper_voice(settings["model"])

        with wave.open(output_path, "wb") as wav_file:
            voice.synthesize(text, wav_file, length_scale=settings.get("length_scale", 1.0))

        with wave.open(output_path, "rb") as wav_file:
            duration = wav_file.getnframes() / float(wav_file.getframerate())

        return round(duration, 2)

    async def synthesize(
        self,
        text: str,
        voice: Optional[str] = None,
        voice_profile: Optional[Dict[str, Any]] = None,
        voice_clone_path: Optional[str] = None,
        output_format: str = "wav"
    ) -> Dict[str, Any]:
        """
        Synthesize speech from text.

        Args:
            text: Text to convert to speech
            voice: Voice preset name (dm, narrator, villain, goblin, etc.)
            voice_profile: Voice profile dict with settings
            voice_clone_path: Path to audio file for voice cloning (Chatterbox only)
            output_format: Output audio format (wav, mp3)

        Returns:
            Dict with 'audio_path', 'audio_url', 'duration', 'voice', 'backend'
        """
        voice_key = voice or "dm"
        audio_id = str(uuid.uuid4())[:8]
        filename = f"tts_{audio_id}.{output_format}"
        output_path = AUDIO_OUTPUT_DIR / filename

        start_time = time.perf_counter()
        try:
            # Try Chatterbox first (best quality)
            if self._chatterbox_available:
                try:
                    loop = asyncio.get_event_loop()
                    result_tuple = await loop.run_in_executor(
                        _executor,
                        self._synthesize_chatterbox_sync,
                        text,
                        voice_key,
                        str(output_path),
                        voice_clone_path
                    )
                    duration, actual_path = result_tuple
                    # Update output_path and filename to match actual saved file
                    output_path = Path(actual_path)
                    filename = output_path.name
                    voice_name = CHATTERBOX_PRESETS.get(voice_key, CHATTERBOX_PRESETS["dm"])["name"]
                    backend = "chatterbox"
                    logger.debug(f"Chatterbox synthesized {len(text)} chars in {duration}s")
                except Exception as e:
                    logger.warning(f"Chatterbox synthesis failed: {e}, trying fallback")
                    duration, voice_name, backend = await self._fallback_synthesize(
                        text, voice_key, voice_profile, str(output_path)
                    )
            else:
                # Use fallback
                duration, voice_name, backend = await self._fallback_synthesize(
                    text, voice_key, voice_profile, str(output_path)
                )

            result = {
                "audio_path": str(output_path),
                "audio_url": f"/api/voice/audio/{filename}",
                "duration": duration,
                "voice": voice_name,
                "backend": backend,
                "text": text[:100] + "..." if len(text) > 100 else text,
            }
            if settings.PERF_LOGGING:
                elapsed_ms = (time.perf_counter() - start_time) * 1000
                logger.info(
                    "TTS synthesize completed in %.1fms backend=%s chars=%d",
                    elapsed_ms,
                    backend,
                    len(text)
                )
            return result
        except Exception as e:
            logger.error(f"TTS synthesis failed: {e}")
            if settings.PERF_LOGGING:
                elapsed_ms = (time.perf_counter() - start_time) * 1000
                logger.info(
                    "TTS synthesize failed in %.1fms chars=%d",
                    elapsed_ms,
                    len(text)
                )
            raise

    async def _fallback_synthesize(
        self,
        text: str,
        voice_key: str,
        voice_profile: Optional[Dict[str, Any]],
        output_path: str
    ) -> tuple:
        """Fallback synthesis using Piper or Edge-TTS."""
        # Try Piper
        if self._piper_available and voice_key in PIPER_VOICES:
            try:
                loop = asyncio.get_event_loop()
                duration = await loop.run_in_executor(
                    _executor, self._synthesize_piper_sync, text, voice_key, output_path
                )
                return duration, PIPER_VOICES[voice_key]["name"], "piper"
            except Exception as e:
                logger.warning(f"Piper failed: {e}")

        # Try Edge-TTS
        if self._edge_tts_available:
            if voice_profile:
                duration = await self._synthesize_edge_tts_with_profile(text, voice_profile, output_path)
                return duration, voice_profile.get("name", "Custom"), "edge_tts"
            else:
                duration = await self._synthesize_edge_tts(text, voice_key, output_path)
                return duration, EDGE_TTS_VOICES.get(voice_key, EDGE_TTS_VOICES["dm"])["name"], "edge_tts"

        raise RuntimeError("No TTS backend available")

    async def _synthesize_edge_tts(self, text: str, voice_key: str, output_path: str) -> float:
        """Synthesize using edge-tts."""
        import edge_tts

        preset = EDGE_TTS_VOICES.get(voice_key, EDGE_TTS_VOICES["dm"])
        communicate = edge_tts.Communicate(
            text,
            voice=preset.get("voice", "en-US-GuyNeural"),
            rate=preset.get("rate", "+0%"),
            pitch=preset.get("pitch", "+0Hz"),
        )
        await communicate.save(output_path)

        # Estimate duration
        duration = (len(text.split()) / 150) * 60
        return round(duration, 2)

    async def _synthesize_edge_tts_with_profile(
        self, text: str, voice_profile: Dict[str, Any], output_path: str
    ) -> float:
        """Synthesize using edge-tts with voice profile."""
        import edge_tts

        voice_id = voice_profile.get("edge_tts_voice", "en-US-GuyNeural")
        rate = voice_profile.get("rate", "+0%")
        pitch = voice_profile.get("pitch", "+0%")

        if pitch and not pitch.endswith("Hz"):
            try:
                pitch_pct = int(pitch.replace("%", "").replace("+", ""))
                pitch = f"{pitch_pct:+d}Hz"
            except ValueError:
                pitch = "+0Hz"

        communicate = edge_tts.Communicate(text, voice=voice_id, rate=rate, pitch=pitch)
        await communicate.save(output_path)

        duration = (len(text.split()) / 150) * 60
        return round(duration, 2)

    async def clone_voice(self, audio_path: str, voice_name: str) -> Dict[str, Any]:
        """
        Create a voice clone from an audio sample (Chatterbox only).

        Args:
            audio_path: Path to audio file (3-10 seconds recommended)
            voice_name: Name for the cloned voice

        Returns:
            Dict with clone info
        """
        if not self._chatterbox_available:
            raise RuntimeError("Voice cloning requires Chatterbox TTS")

        # Copy audio to voice clones directory
        import shutil
        source = Path(audio_path)
        dest = VOICE_CLONES_DIR / f"{voice_name}_{uuid.uuid4().hex[:6]}{source.suffix}"
        shutil.copy(source, dest)

        return {
            "voice_name": voice_name,
            "clone_path": str(dest),
            "message": f"Voice clone '{voice_name}' created. Use voice_clone_path parameter to use it."
        }

    def get_available_voices(self) -> Dict[str, Any]:
        """Get list of available voice presets."""
        presets = []

        if self._chatterbox_available:
            presets = [
                {"id": k, "name": v["name"], "backend": "chatterbox"}
                for k, v in CHATTERBOX_PRESETS.items()
            ]
            primary_backend = "chatterbox"
        elif self._piper_available:
            presets = [
                {"id": k, "name": v["name"], "backend": "piper"}
                for k, v in PIPER_VOICES.items()
            ]
            primary_backend = "piper"
        elif self._edge_tts_available:
            presets = [
                {"id": k, "name": v["name"], "backend": "edge_tts"}
                for k, v in EDGE_TTS_VOICES.items()
            ]
            primary_backend = "edge_tts"
        else:
            primary_backend = "none"

        return {
            "presets": presets,
            "primary_backend": primary_backend,
            "chatterbox_available": self._chatterbox_available,
            "piper_available": self._piper_available,
            "edge_tts_available": self._edge_tts_available,
            "voice_cloning_available": self._chatterbox_available,
            "device": self._device if self._chatterbox_available else None,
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
