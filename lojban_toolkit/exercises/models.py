"""Exercise data models with timing and progression support."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto
from typing import Optional


class ExerciseType(Enum):
    """Types of exercises available."""
    TRANSLATION_TO_LOJBAN = auto()    # English -> Lojban
    TRANSLATION_TO_ENGLISH = auto()   # Lojban -> English
    FILL_BLANK_SUMTI = auto()         # Fill in missing sumti
    FILL_BLANK_SELBRI = auto()        # Fill in missing selbri
    MULTIPLE_CHOICE = auto()          # Vocabulary recognition
    WORD_ORDER = auto()               # Arrange words correctly


class Difficulty(Enum):
    """Difficulty levels based on vocabulary tranches and grammar complexity."""
    BEGINNER = 1      # Tranche 1-2 (top 30 words)
    ELEMENTARY = 2    # Tranche 3-4 (top 60 words)
    INTERMEDIATE = 3  # Tranche 5-8 (top 120 words)
    ADVANCED = 4      # Tranche 9-16 (top 240 words)
    EXPERT = 5        # Full vocabulary


@dataclass
class Exercise:
    """A single exercise instance."""
    id: str                           # Unique identifier
    exercise_type: ExerciseType
    difficulty: Difficulty
    prompt: str                       # What the user sees
    correct_answers: list[str]        # Acceptable answers
    hint: Optional[str] = None        # Optional hint
    source_pair_id: Optional[str] = None  # Tatoeba pair ID if applicable

    # Words being tested (for tracking)
    target_words: list[str] = field(default_factory=list)

    # For fill-in-blank
    blank_position: Optional[int] = None
    context_before: Optional[str] = None
    context_after: Optional[str] = None

    # For TTS: Lojban text to speak aloud
    lojban_text: Optional[str] = None


@dataclass
class ExerciseAttempt:
    """Record of a single exercise attempt with timing."""
    exercise_id: str
    timestamp: datetime
    user_answer: str
    is_correct: bool
    response_time_ms: int             # Time from display to answer
    hesitation_count: int = 0         # Number of pauses/edits

    # Words involved (for per-word tracking)
    words_tested: list[str] = field(default_factory=list)


@dataclass
class WordStats:
    """Statistics for a single word."""
    word: str
    times_seen: int = 0
    times_correct: int = 0
    total_response_time_ms: int = 0
    last_seen: Optional[datetime] = None

    # SM-2 spaced repetition fields
    easiness_factor: float = 2.5      # EF (2.5 default, min 1.3)
    interval_days: int = 1            # Days until next review
    repetition_count: int = 0         # Consecutive correct answers
    next_review: Optional[datetime] = None

    @property
    def accuracy(self) -> float:
        """Percentage correct."""
        if self.times_seen == 0:
            return 0.0
        return self.times_correct / self.times_seen

    @property
    def avg_response_time_ms(self) -> float:
        """Average response time in milliseconds."""
        if self.times_seen == 0:
            return 0.0
        return self.total_response_time_ms / self.times_seen

    @property
    def is_struggling(self) -> bool:
        """Heuristic: struggling if accuracy < 70% or slow responses."""
        if self.times_seen < 3:
            return False  # Not enough data
        return self.accuracy < 0.7 or self.avg_response_time_ms > 10000


@dataclass
class VocabularyTranche:
    """A group of ~15 words to learn together."""
    tranche_id: int
    words: list[str]
    description: str                  # e.g., "Essential cmavo", "Common verbs"
    unlocked: bool = False
    mastery_threshold: float = 0.8    # 80% accuracy to master

    def mastery_level(self, word_stats: dict[str, WordStats]) -> float:
        """Calculate mastery level for this tranche (0.0 - 1.0)."""
        if not self.words:
            return 0.0

        total_accuracy = 0.0
        tested_count = 0

        for word in self.words:
            stats = word_stats.get(word)
            if stats and stats.times_seen >= 3:  # Minimum exposure
                total_accuracy += stats.accuracy
                tested_count += 1

        if tested_count == 0:
            return 0.0
        return total_accuracy / tested_count

    def is_mastered(self, word_stats: dict[str, WordStats]) -> bool:
        """Check if tranche is mastered (all words tested, accuracy >= threshold)."""
        for word in self.words:
            stats = word_stats.get(word)
            if not stats or stats.times_seen < 5:  # Need minimum exposure
                return False
            if stats.accuracy < self.mastery_threshold:
                return False
        return True


@dataclass
class SessionState:
    """State of an active practice session."""
    session_id: str
    started_at: datetime
    exercises_completed: int = 0
    correct_count: int = 0
    total_time_ms: int = 0

    # Pause tracking
    is_paused: bool = False
    pause_started_at: Optional[datetime] = None
    total_pause_time_ms: int = 0

    # Current exercise timing
    current_exercise_started_at: Optional[datetime] = None

    def pause(self) -> None:
        """Pause the session."""
        if not self.is_paused:
            self.is_paused = True
            self.pause_started_at = datetime.now()

    def resume(self) -> None:
        """Resume the session."""
        if self.is_paused and self.pause_started_at:
            pause_duration = datetime.now() - self.pause_started_at
            self.total_pause_time_ms += int(pause_duration.total_seconds() * 1000)
            self.is_paused = False
            self.pause_started_at = None

    def start_exercise(self) -> None:
        """Mark the start of a new exercise."""
        self.current_exercise_started_at = datetime.now()

    def complete_exercise(self, is_correct: bool) -> int:
        """Complete current exercise, return response time in ms."""
        if self.current_exercise_started_at is None:
            return 0

        response_time = datetime.now() - self.current_exercise_started_at
        response_time_ms = int(response_time.total_seconds() * 1000)

        self.exercises_completed += 1
        if is_correct:
            self.correct_count += 1
        self.total_time_ms += response_time_ms
        self.current_exercise_started_at = None

        return response_time_ms

    @property
    def accuracy(self) -> float:
        """Session accuracy."""
        if self.exercises_completed == 0:
            return 0.0
        return self.correct_count / self.exercises_completed

    @property
    def avg_response_time_ms(self) -> float:
        """Average response time excluding pauses."""
        if self.exercises_completed == 0:
            return 0.0
        return self.total_time_ms / self.exercises_completed
