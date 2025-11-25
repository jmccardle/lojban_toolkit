"""espeak-ng TTS backend for Lojban."""

import shutil
import subprocess
from pathlib import Path
from typing import Optional

from .engine import TTSEngine, TTSBackend, TTSResult, TTSError, TTSUnavailableError


class EspeakEngine(TTSEngine):
    """TTS engine using espeak-ng with Lojban voice.

    Requires:
        apt install espeak-ng espeak-ng-data-jbo

    The espeak-ng `jbo` voice provides reasonable Lojban pronunciation.
    """

    def __init__(self):
        self._espeak_path: Optional[str] = None
        self._has_jbo_voice: Optional[bool] = None

    @property
    def backend(self) -> TTSBackend:
        return TTSBackend.ESPEAK

    @property
    def is_available(self) -> bool:
        """Check if espeak-ng with jbo voice is installed."""
        if self._espeak_path is None:
            self._espeak_path = shutil.which("espeak-ng") or ""

        if not self._espeak_path:
            return False

        if self._has_jbo_voice is None:
            self._has_jbo_voice = self._check_jbo_voice()

        return self._has_jbo_voice

    def _check_jbo_voice(self) -> bool:
        """Check if the jbo voice is available."""
        try:
            result = subprocess.run(
                ["espeak-ng", "--voices"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            return "jbo" in result.stdout
        except (subprocess.SubprocessError, FileNotFoundError):
            return False

    def _get_speed(self, rate: float) -> int:
        """Convert rate multiplier to espeak speed value.

        espeak-ng uses words-per-minute, default is ~175.
        We use 160 as base for clearer pronunciation.
        """
        base_speed = 160
        # Clamp rate to reasonable range
        rate = max(0.3, min(3.0, rate))
        return int(base_speed * rate)

    def speak(self, text: str, rate: float = 1.0) -> TTSResult:
        """Speak Lojban text to default audio output."""
        if not self.is_available:
            raise TTSUnavailableError(
                "espeak-ng with jbo voice not available. "
                "Install with: apt install espeak-ng espeak-ng-data-jbo"
            )

        speed = self._get_speed(rate)

        try:
            result = subprocess.run(
                [
                    "espeak-ng",
                    "-v", "jbo",
                    "-s", str(speed),
                    text,
                ],
                capture_output=True,
                text=True,
                timeout=60,
            )

            if result.returncode != 0:
                return TTSResult(
                    success=False,
                    error=f"espeak-ng failed: {result.stderr}",
                )

            return TTSResult(success=True)

        except subprocess.TimeoutExpired:
            return TTSResult(success=False, error="espeak-ng timed out")
        except subprocess.SubprocessError as e:
            return TTSResult(success=False, error=f"espeak-ng error: {e}")

    def save(self, text: str, output_path: Path, rate: float = 1.0) -> TTSResult:
        """Save Lojban speech to a WAV file."""
        if not self.is_available:
            raise TTSUnavailableError(
                "espeak-ng with jbo voice not available. "
                "Install with: apt install espeak-ng espeak-ng-data-jbo"
            )

        speed = self._get_speed(rate)
        output_path = Path(output_path)

        # Ensure parent directory exists
        output_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            result = subprocess.run(
                [
                    "espeak-ng",
                    "-v", "jbo",
                    "-s", str(speed),
                    "-w", str(output_path),
                    text,
                ],
                capture_output=True,
                text=True,
                timeout=60,
            )

            if result.returncode != 0:
                return TTSResult(
                    success=False,
                    error=f"espeak-ng failed: {result.stderr}",
                )

            if not output_path.exists():
                return TTSResult(
                    success=False,
                    error=f"Output file not created: {output_path}",
                )

            return TTSResult(success=True, audio_file=output_path)

        except subprocess.TimeoutExpired:
            return TTSResult(success=False, error="espeak-ng timed out")
        except subprocess.SubprocessError as e:
            return TTSResult(success=False, error=f"espeak-ng error: {e}")
