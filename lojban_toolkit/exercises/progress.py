"""Progress tracking with SM-2 spaced repetition and persistent storage."""

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from .models import (
    WordStats,
    VocabularyTranche,
    ExerciseAttempt,
    SessionState,
)


# Default storage location
DEFAULT_PROGRESS_PATH = Path.home() / ".lojban_toolkit" / "progress.json"


@dataclass
class ProgressData:
    """Persistent progress data."""
    # Per-word statistics
    word_stats: dict[str, WordStats] = field(default_factory=dict)

    # Vocabulary tranches with unlock state
    tranches: list[VocabularyTranche] = field(default_factory=list)
    current_tranche_id: int = 1

    # Session history (last N sessions)
    session_history: list[dict] = field(default_factory=list)
    max_session_history: int = 100

    # Lifetime stats
    total_exercises: int = 0
    total_correct: int = 0
    total_time_ms: int = 0
    first_session: Optional[str] = None
    last_session: Optional[str] = None

    def get_word_stats(self, word: str) -> WordStats:
        """Get or create stats for a word."""
        if word not in self.word_stats:
            self.word_stats[word] = WordStats(word=word)
        return self.word_stats[word]

    def get_struggling_words(self, min_attempts: int = 3) -> list[WordStats]:
        """Get words the user is struggling with."""
        struggling = []
        for stats in self.word_stats.values():
            if stats.times_seen >= min_attempts and stats.is_struggling:
                struggling.append(stats)
        return sorted(struggling, key=lambda s: s.accuracy)

    def get_words_due_for_review(self) -> list[str]:
        """Get words due for spaced repetition review."""
        now = datetime.now()
        due = []
        for word, stats in self.word_stats.items():
            if stats.next_review and stats.next_review <= now:
                due.append(word)
        return due

    def suggest_new_tranche(self) -> Optional[int]:
        """Suggest unlocking a new tranche if current one is mastered."""
        current = None
        next_locked = None

        for tranche in self.tranches:
            if tranche.tranche_id == self.current_tranche_id:
                current = tranche
            elif not tranche.unlocked and next_locked is None:
                next_locked = tranche

        if current and current.is_mastered(self.word_stats) and next_locked:
            return next_locked.tranche_id

        return None


class ProgressTracker:
    """Manages progress tracking with persistence."""

    def __init__(self, storage_path: Path = DEFAULT_PROGRESS_PATH):
        self._storage_path = storage_path
        self._data: Optional[ProgressData] = None
        self._current_session: Optional[SessionState] = None

    def load(self) -> ProgressData:
        """Load progress from disk."""
        if self._data is not None:
            return self._data

        if self._storage_path.exists():
            try:
                with open(self._storage_path, 'r') as f:
                    raw = json.load(f)
                self._data = self._deserialize(raw)
            except (json.JSONDecodeError, KeyError, TypeError):
                # Corrupted file, start fresh
                self._data = ProgressData()
        else:
            self._data = ProgressData()

        return self._data

    def save(self) -> None:
        """Save progress to disk."""
        if self._data is None:
            return

        self._storage_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._storage_path, 'w') as f:
            json.dump(self._serialize(self._data), f, indent=2)

    def initialize_tranches(self, tranches: list[VocabularyTranche]) -> None:
        """Initialize vocabulary tranches (only if not already set)."""
        data = self.load()
        if not data.tranches:
            data.tranches = tranches
            self.save()

    def start_session(self) -> SessionState:
        """Start a new practice session."""
        import uuid
        self._current_session = SessionState(
            session_id=str(uuid.uuid4())[:8],
            started_at=datetime.now(),
        )
        return self._current_session

    def get_session(self) -> Optional[SessionState]:
        """Get current session."""
        return self._current_session

    def record_attempt(self, attempt: ExerciseAttempt) -> None:
        """Record an exercise attempt and update stats."""
        data = self.load()

        # Update per-word stats
        for word in attempt.words_tested:
            stats = data.get_word_stats(word)
            stats.times_seen += 1
            if attempt.is_correct:
                stats.times_correct += 1
            stats.total_response_time_ms += attempt.response_time_ms
            stats.last_seen = attempt.timestamp

            # Update SM-2 scheduling
            self._update_sm2(stats, attempt.is_correct)

        # Update lifetime stats
        data.total_exercises += 1
        if attempt.is_correct:
            data.total_correct += 1
        data.total_time_ms += attempt.response_time_ms

        if data.first_session is None:
            data.first_session = attempt.timestamp.isoformat()
        data.last_session = attempt.timestamp.isoformat()

        self.save()

    def end_session(self) -> Optional[dict]:
        """End current session and record summary."""
        if self._current_session is None:
            return None

        data = self.load()
        session = self._current_session

        summary = {
            "session_id": session.session_id,
            "started_at": session.started_at.isoformat(),
            "ended_at": datetime.now().isoformat(),
            "exercises_completed": session.exercises_completed,
            "correct_count": session.correct_count,
            "accuracy": session.accuracy,
            "total_time_ms": session.total_time_ms,
            "avg_response_time_ms": session.avg_response_time_ms,
            "total_pause_time_ms": session.total_pause_time_ms,
        }

        data.session_history.append(summary)
        if len(data.session_history) > data.max_session_history:
            data.session_history = data.session_history[-data.max_session_history:]

        self.save()
        self._current_session = None

        return summary

    def unlock_tranche(self, tranche_id: int) -> bool:
        """Unlock a vocabulary tranche."""
        data = self.load()
        for tranche in data.tranches:
            if tranche.tranche_id == tranche_id:
                tranche.unlocked = True
                if tranche_id > data.current_tranche_id:
                    data.current_tranche_id = tranche_id
                self.save()
                return True
        return False

    def get_active_words(self) -> list[str]:
        """Get all words from unlocked tranches."""
        data = self.load()
        words = []
        for tranche in data.tranches:
            if tranche.unlocked:
                words.extend(tranche.words)
        return words

    def get_stats_summary(self) -> dict:
        """Get summary statistics."""
        data = self.load()

        unlocked_tranches = sum(1 for t in data.tranches if t.unlocked)
        total_tranches = len(data.tranches)

        words_learned = sum(
            1 for s in data.word_stats.values()
            if s.times_seen >= 5 and s.accuracy >= 0.8
        )
        words_struggling = len(data.get_struggling_words())
        words_due = len(data.get_words_due_for_review())

        return {
            "total_exercises": data.total_exercises,
            "total_correct": data.total_correct,
            "overall_accuracy": data.total_correct / max(data.total_exercises, 1),
            "total_time_minutes": data.total_time_ms / 60000,
            "tranches_unlocked": unlocked_tranches,
            "tranches_total": total_tranches,
            "words_learned": words_learned,
            "words_struggling": words_struggling,
            "words_due_review": words_due,
            "first_session": data.first_session,
            "last_session": data.last_session,
            "session_count": len(data.session_history),
        }

    def _update_sm2(self, stats: WordStats, is_correct: bool) -> None:
        """Update SM-2 spaced repetition parameters.

        SM-2 Algorithm:
        - Quality 0-2: Reset (incorrect)
        - Quality 3-5: Continue (correct with varying ease)
        - EF = EF + (0.1 - (5-q) * (0.08 + (5-q) * 0.02))
        - Interval: 1, 6, then I(n) = I(n-1) * EF
        """
        if is_correct:
            # Assume quality 4 (correct with some hesitation)
            q = 4
            stats.repetition_count += 1

            if stats.repetition_count == 1:
                stats.interval_days = 1
            elif stats.repetition_count == 2:
                stats.interval_days = 6
            else:
                stats.interval_days = int(stats.interval_days * stats.easiness_factor)

            # Update easiness factor
            stats.easiness_factor = stats.easiness_factor + (
                0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)
            )
            stats.easiness_factor = max(1.3, stats.easiness_factor)
        else:
            # Incorrect - reset
            stats.repetition_count = 0
            stats.interval_days = 1

        # Schedule next review
        stats.next_review = datetime.now() + timedelta(days=stats.interval_days)

    def _serialize(self, data: ProgressData) -> dict:
        """Serialize progress data to JSON-compatible dict."""
        return {
            "word_stats": {
                word: {
                    "word": s.word,
                    "times_seen": s.times_seen,
                    "times_correct": s.times_correct,
                    "total_response_time_ms": s.total_response_time_ms,
                    "last_seen": s.last_seen.isoformat() if s.last_seen else None,
                    "easiness_factor": s.easiness_factor,
                    "interval_days": s.interval_days,
                    "repetition_count": s.repetition_count,
                    "next_review": s.next_review.isoformat() if s.next_review else None,
                }
                for word, s in data.word_stats.items()
            },
            "tranches": [
                {
                    "tranche_id": t.tranche_id,
                    "words": t.words,
                    "description": t.description,
                    "unlocked": t.unlocked,
                    "mastery_threshold": t.mastery_threshold,
                }
                for t in data.tranches
            ],
            "current_tranche_id": data.current_tranche_id,
            "session_history": data.session_history,
            "total_exercises": data.total_exercises,
            "total_correct": data.total_correct,
            "total_time_ms": data.total_time_ms,
            "first_session": data.first_session,
            "last_session": data.last_session,
        }

    def _deserialize(self, raw: dict) -> ProgressData:
        """Deserialize progress data from JSON."""
        word_stats = {}
        for word, s in raw.get("word_stats", {}).items():
            word_stats[word] = WordStats(
                word=s["word"],
                times_seen=s["times_seen"],
                times_correct=s["times_correct"],
                total_response_time_ms=s["total_response_time_ms"],
                last_seen=datetime.fromisoformat(s["last_seen"]) if s.get("last_seen") else None,
                easiness_factor=s.get("easiness_factor", 2.5),
                interval_days=s.get("interval_days", 1),
                repetition_count=s.get("repetition_count", 0),
                next_review=datetime.fromisoformat(s["next_review"]) if s.get("next_review") else None,
            )

        tranches = [
            VocabularyTranche(
                tranche_id=t["tranche_id"],
                words=t["words"],
                description=t["description"],
                unlocked=t.get("unlocked", False),
                mastery_threshold=t.get("mastery_threshold", 0.8),
            )
            for t in raw.get("tranches", [])
        ]

        return ProgressData(
            word_stats=word_stats,
            tranches=tranches,
            current_tranche_id=raw.get("current_tranche_id", 1),
            session_history=raw.get("session_history", []),
            total_exercises=raw.get("total_exercises", 0),
            total_correct=raw.get("total_correct", 0),
            total_time_ms=raw.get("total_time_ms", 0),
            first_session=raw.get("first_session"),
            last_session=raw.get("last_session"),
        )
