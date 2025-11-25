"""Text-to-speech module for Lojban.

Provides TTS functionality with multiple backends:
- espeak-ng: Always available if installed (apt install espeak-ng espeak-ng-data-jbo)
- piper: Optional higher-quality synthesis (requires piper-tts package)

Usage:
    from lojban_toolkit.tts import get_engine, speak, save

    # Auto-select best available engine
    engine = get_engine()
    engine.speak("mi klama lo zarci")
    engine.save("coi", Path("hello.wav"))

    # Convenience functions
    speak("coi ro do")
    save("mi prami do", Path("love.wav"))
"""

from pathlib import Path
from typing import Optional

from .engine import TTSEngine, TTSBackend, TTSResult, TTSError, TTSUnavailableError
from .espeak import EspeakEngine

__all__ = [
    "get_engine",
    "speak",
    "save",
    "TTSEngine",
    "TTSBackend",
    "TTSResult",
    "TTSError",
    "TTSUnavailableError",
    "EspeakEngine",
]

# Cached engine instance
_default_engine: Optional[TTSEngine] = None


def get_engine(backend: Optional[TTSBackend] = None) -> TTSEngine:
    """Get a TTS engine instance.

    Args:
        backend: Specific backend to use, or None for auto-detection.
                 Auto-detection prefers Piper if available, falls back to espeak.

    Returns:
        TTSEngine instance

    Raises:
        TTSUnavailableError: If requested backend is not available
    """
    global _default_engine

    if backend == TTSBackend.ESPEAK:
        engine = EspeakEngine()
        if not engine.is_available:
            raise TTSUnavailableError(
                "espeak-ng with jbo voice not available. "
                "Install with: apt install espeak-ng espeak-ng-data-jbo"
            )
        return engine

    if backend == TTSBackend.PIPER:
        # Try to import piper engine
        try:
            from .piper import PiperEngine, PIPER_AVAILABLE, PIPER_VOICE_MODEL_ENV
            if not PIPER_AVAILABLE:
                raise TTSUnavailableError(
                    "Piper packages not installed. Install with: pip install piper-tts piper-phonemize"
                )
            engine = PiperEngine()
            if not engine.is_available:
                raise TTSUnavailableError(
                    f"Piper voice model not found. Set {PIPER_VOICE_MODEL_ENV}:\n"
                    f"  export {PIPER_VOICE_MODEL_ENV}=/path/to/model.onnx"
                )
            return engine
        except ImportError:
            raise TTSUnavailableError(
                "Piper TTS module not available. Install with: pip install piper-tts piper-phonemize"
            )

    # Auto-detect: try Piper first, fall back to espeak
    if _default_engine is not None:
        return _default_engine

    # Try Piper first (better quality)
    try:
        from .piper import PiperEngine
        piper = PiperEngine()
        if piper.is_available:
            _default_engine = piper
            return _default_engine
    except ImportError:
        pass

    # Fall back to espeak
    espeak = EspeakEngine()
    if espeak.is_available:
        _default_engine = espeak
        return _default_engine

    raise TTSUnavailableError(
        "No TTS engine available. Install espeak-ng: apt install espeak-ng espeak-ng-data-jbo"
    )


def speak(text: str, rate: float = 1.0, backend: Optional[TTSBackend] = None) -> TTSResult:
    """Speak Lojban text to default audio output.

    Convenience function that auto-selects the best available engine.

    Args:
        text: Lojban text to speak
        rate: Speech rate multiplier (0.5 = half speed, 2.0 = double)
        backend: Specific backend to use, or None for auto-detection

    Returns:
        TTSResult with success status
    """
    engine = get_engine(backend)
    return engine.speak(text, rate)


def save(text: str, output_path: Path, rate: float = 1.0, backend: Optional[TTSBackend] = None) -> TTSResult:
    """Save Lojban speech to a WAV file.

    Convenience function that auto-selects the best available engine.

    Args:
        text: Lojban text to speak
        output_path: Path to save WAV file
        rate: Speech rate multiplier
        backend: Specific backend to use, or None for auto-detection

    Returns:
        TTSResult with success status and audio_file path
    """
    engine = get_engine(backend)
    return engine.save(text, output_path, rate)
