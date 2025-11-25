"""TTS engine base class and common types."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum, auto
from pathlib import Path
from typing import Optional


class TTSBackend(Enum):
    """Available TTS backends."""
    ESPEAK = auto()
    PIPER = auto()


@dataclass
class TTSResult:
    """Result of a TTS operation."""
    success: bool
    error: Optional[str] = None
    audio_file: Optional[Path] = None


class TTSEngine(ABC):
    """Abstract base class for TTS engines."""

    @property
    @abstractmethod
    def backend(self) -> TTSBackend:
        """Return the backend type."""
        pass

    @property
    @abstractmethod
    def is_available(self) -> bool:
        """Check if this engine is available on the system."""
        pass

    @abstractmethod
    def speak(self, text: str, rate: float = 1.0) -> TTSResult:
        """Speak text to default audio output.

        Args:
            text: Lojban text to speak
            rate: Speech rate multiplier (0.5 = half speed, 2.0 = double)

        Returns:
            TTSResult with success status
        """
        pass

    @abstractmethod
    def save(self, text: str, output_path: Path, rate: float = 1.0) -> TTSResult:
        """Save spoken text to a WAV file.

        Args:
            text: Lojban text to speak
            output_path: Path to save WAV file
            rate: Speech rate multiplier

        Returns:
            TTSResult with success status and audio_file path
        """
        pass

    def __repr__(self) -> str:
        available = "available" if self.is_available else "unavailable"
        return f"{self.__class__.__name__}({available})"


class TTSError(Exception):
    """Error during TTS operation."""
    pass


class TTSUnavailableError(TTSError):
    """TTS engine not available on this system."""
    pass
