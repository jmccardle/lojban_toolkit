"""Piper TTS backend for higher-quality Lojban synthesis.

Uses espeak-ng for Lojban phonemization, Piper for synthesis.
This produces better quality than espeak-ng alone.

Requires:
    pip install piper-tts piper-phonemize
    A Piper ONNX voice model (e.g., en_US-libritts_r-medium.onnx)
"""

import io
import os
import wave
from pathlib import Path
from typing import Optional

from .engine import TTSEngine, TTSBackend, TTSResult, TTSError, TTSUnavailableError


# Piper packages are optional
try:
    import piper_phonemize
    from piper import PiperVoice
    PIPER_AVAILABLE = True
except ImportError:
    PIPER_AVAILABLE = False
    piper_phonemize = None
    PiperVoice = None


# Environment variable for voice model path
PIPER_VOICE_MODEL_ENV = "LOJBAN_PIPER_VOICE"
PIPER_VOICE_CONFIG_ENV = "LOJBAN_PIPER_CONFIG"

# Common locations to search for voice models
PIPER_MODEL_SEARCH_PATHS = [
    Path.home() / ".local/share/piper/voices",
    Path("/usr/share/piper/voices"),
    Path.home() / ".piper/voices",
]


class PiperEngine(TTSEngine):
    """TTS engine using Piper with Lojban phonemization.

    Uses espeak-ng's jbo voice for phonemization, then Piper for synthesis.
    This produces higher quality audio than espeak-ng direct output.

    Configuration via environment variables:
        LOJBAN_PIPER_VOICE: Path to ONNX voice model (required)
        LOJBAN_PIPER_CONFIG: Path to voice config JSON (optional, auto-detected)

    Example:
        export LOJBAN_PIPER_VOICE="/path/to/en_US-libritts_r-medium.onnx"
        lojban say "coi" --backend piper

    Or configure in code:
        engine = PiperEngine(voice_model="/path/to/model.onnx")
    """

    def __init__(
        self,
        voice_model: Optional[Path] = None,
        voice_config: Optional[Path] = None,
        speaker_id: int = 0,
    ):
        """Initialize Piper engine.

        Args:
            voice_model: Path to ONNX voice model. If None, uses LOJBAN_PIPER_VOICE
                        environment variable or searches common locations.
            voice_config: Path to voice config JSON. If None, auto-detected from model path.
            speaker_id: Speaker ID for multi-speaker models (default 0).
        """
        self._voice_model = voice_model
        self._voice_config = voice_config
        self._speaker_id = speaker_id
        self._voice: Optional["PiperVoice"] = None
        self._checked_available: Optional[bool] = None

    @property
    def backend(self) -> TTSBackend:
        return TTSBackend.PIPER

    @property
    def is_available(self) -> bool:
        """Check if Piper with a voice model is available."""
        if self._checked_available is not None:
            return self._checked_available

        if not PIPER_AVAILABLE:
            self._checked_available = False
            return False

        # Check if we can find a voice model
        model_path = self._find_voice_model()
        self._checked_available = model_path is not None
        return self._checked_available

    def _find_voice_model(self) -> Optional[Path]:
        """Find a Piper voice model."""
        # Check explicit path first
        if self._voice_model:
            path = Path(self._voice_model)
            if path.exists():
                return path

        # Check environment variable
        env_path = os.environ.get(PIPER_VOICE_MODEL_ENV)
        if env_path:
            path = Path(env_path)
            if path.exists():
                return path

        # Search common locations for any .onnx file
        for search_dir in PIPER_MODEL_SEARCH_PATHS:
            if search_dir.exists():
                for onnx_file in search_dir.rglob("*.onnx"):
                    return onnx_file

        return None

    def _load_voice(self) -> "PiperVoice":
        """Load the Piper voice model."""
        if self._voice is not None:
            return self._voice

        if not PIPER_AVAILABLE:
            raise TTSUnavailableError(
                "Piper packages not installed. Install with: pip install piper-tts piper-phonemize"
            )

        model_path = self._find_voice_model()
        if not model_path:
            raise TTSUnavailableError(
                f"Piper voice model not found. Set {PIPER_VOICE_MODEL_ENV} environment variable:\n"
                f"  export {PIPER_VOICE_MODEL_ENV}=/path/to/model.onnx\n"
                "Download models from: https://github.com/rhasspy/piper/releases"
            )

        # Find config file
        config_path = self._voice_config
        if not config_path:
            env_config = os.environ.get(PIPER_VOICE_CONFIG_ENV)
            if env_config:
                config_path = Path(env_config)
            else:
                # Auto-detect: model.onnx.json
                config_path = Path(str(model_path) + ".json")

        config_path = Path(config_path) if config_path else None

        try:
            self._voice = PiperVoice.load(
                str(model_path),
                config_path=str(config_path) if config_path and config_path.exists() else None,
                use_cuda=False,
            )
            return self._voice
        except Exception as e:
            raise TTSUnavailableError(f"Failed to load Piper voice: {e}")

    def _lojban_to_phonemes(self, text: str) -> list[str]:
        """Convert Lojban text to IPA phonemes using espeak-ng's jbo voice."""
        result = piper_phonemize.phonemize_espeak(text, 'jbo')
        # Flatten the list of lists
        phonemes = []
        for sentence in result:
            phonemes.extend(sentence)
        return phonemes

    def _synthesize_to_raw(self, text: str, rate: float = 1.0) -> bytes:
        """Synthesize Lojban text to raw audio bytes."""
        voice = self._load_voice()

        # Get Lojban phonemes
        phonemes = self._lojban_to_phonemes(text)

        # Convert to phoneme IDs
        phoneme_ids = voice.phonemes_to_ids(phonemes)

        # Synthesize with rate adjustment
        length_scale = 1.0 / rate  # Inverse: slower = higher scale
        length_scale = max(0.5, min(2.0, length_scale))

        raw_audio = voice.synthesize_ids_to_raw(
            phoneme_ids,
            speaker_id=self._speaker_id,
            length_scale=length_scale,
            noise_scale=0.333,
            noise_w=0.333,
        )
        return raw_audio

    def speak(self, text: str, rate: float = 1.0) -> TTSResult:
        """Speak Lojban text to default audio output."""
        if not self.is_available:
            raise TTSUnavailableError(
                "Piper TTS not available. Install with: pip install piper-tts piper-phonemize"
            )

        try:
            # Synthesize to raw audio
            raw_audio = self._synthesize_to_raw(text, rate)

            # Play using system audio
            # We'll write to a temp file and use aplay/paplay
            import tempfile
            import subprocess

            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                temp_path = f.name
                self._raw_to_wav(raw_audio, temp_path)

            try:
                # Try paplay (PulseAudio) first, then aplay (ALSA)
                for player in ["paplay", "aplay"]:
                    try:
                        result = subprocess.run(
                            [player, temp_path],
                            capture_output=True,
                            timeout=60,
                        )
                        if result.returncode == 0:
                            return TTSResult(success=True)
                    except FileNotFoundError:
                        continue

                return TTSResult(success=False, error="No audio player found (tried paplay, aplay)")
            finally:
                # Clean up temp file
                try:
                    os.unlink(temp_path)
                except:
                    pass

        except TTSUnavailableError:
            raise
        except Exception as e:
            return TTSResult(success=False, error=f"Piper synthesis error: {e}")

    def save(self, text: str, output_path: Path, rate: float = 1.0) -> TTSResult:
        """Save Lojban speech to a WAV file."""
        if not self.is_available:
            raise TTSUnavailableError(
                "Piper TTS not available. Install with: pip install piper-tts piper-phonemize"
            )

        try:
            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)

            # Synthesize to raw audio
            raw_audio = self._synthesize_to_raw(text, rate)

            # Save as WAV
            self._raw_to_wav(raw_audio, str(output_path))

            return TTSResult(success=True, audio_file=output_path)

        except TTSUnavailableError:
            raise
        except Exception as e:
            return TTSResult(success=False, error=f"Piper synthesis error: {e}")

    def _raw_to_wav(self, raw_audio: bytes, output_path: str, sample_rate: int = 22050):
        """Convert raw audio bytes to WAV file."""
        with wave.open(output_path, "wb") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)  # 16-bit
            wav_file.setframerate(sample_rate)
            wav_file.writeframes(raw_audio)
