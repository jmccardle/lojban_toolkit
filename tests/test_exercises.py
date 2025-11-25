"""Tests for the interactive exercises module."""

import pytest
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from lojban_toolkit.exercises import (
    Exercise,
    ExerciseType,
    Difficulty,
    ExerciseAttempt,
    WordStats,
    VocabularyTranche,
    SessionState,
    FrequencyAnalyzer,
    ProgressTracker,
    ExerciseGenerator,
    AnswerChecker,
    CheckResult,
)
from lojban_toolkit.dictionary import DictionaryIndex
from lojban_toolkit.corpus.tatoeba import load_tatoeba, SentencePair


@pytest.fixture(scope="module")
def index():
    """Load dictionary index once for all tests."""
    return DictionaryIndex().load_all()


@pytest.fixture(scope="module")
def corpus_pairs():
    """Load Tatoeba corpus once for all tests."""
    corpus_path = Path("/home/john/Development/lojban_tech/Sentence pairs in English-Lojban - 2025-11-24.tsv")
    if corpus_path.exists():
        return load_tatoeba(corpus_path)
    return []


@pytest.fixture(scope="module")
def generator(corpus_pairs, index):
    """Create exercise generator."""
    if not corpus_pairs:
        pytest.skip("Corpus not available")
    return ExerciseGenerator(corpus_pairs, index)


class TestWordStats:
    """Test WordStats data class."""

    def test_initial_values(self):
        """Fresh stats should have zero values."""
        stats = WordStats(word="klama")
        assert stats.times_seen == 0
        assert stats.times_correct == 0
        assert stats.accuracy == 0.0
        assert not stats.is_struggling

    def test_accuracy_calculation(self):
        """Accuracy should be correct/seen ratio."""
        stats = WordStats(word="klama", times_seen=10, times_correct=7)
        assert stats.accuracy == 0.7

    def test_struggling_detection(self):
        """Low accuracy after multiple attempts should flag struggling."""
        stats = WordStats(word="klama", times_seen=5, times_correct=2)
        assert stats.accuracy == 0.4
        assert stats.is_struggling

    def test_not_struggling_with_few_attempts(self):
        """Should not flag struggling with insufficient data."""
        stats = WordStats(word="klama", times_seen=2, times_correct=0)
        assert not stats.is_struggling  # Not enough data


class TestVocabularyTranche:
    """Test vocabulary tranche functionality."""

    def test_empty_tranche_mastery(self):
        """Empty tranche should have zero mastery."""
        tranche = VocabularyTranche(tranche_id=1, words=[], description="Empty")
        assert tranche.mastery_level({}) == 0.0

    def test_tranche_mastery_calculation(self):
        """Mastery should reflect word stats accuracy."""
        tranche = VocabularyTranche(
            tranche_id=1,
            words=["lo", "mi", "do"],
            description="Test",
        )
        word_stats = {
            "lo": WordStats(word="lo", times_seen=5, times_correct=5),
            "mi": WordStats(word="mi", times_seen=5, times_correct=4),
            # "do" not tested yet
        }
        mastery = tranche.mastery_level(word_stats)
        # Only 2 words have 3+ attempts, avg accuracy = (1.0 + 0.8) / 2 = 0.9
        assert mastery == pytest.approx(0.9, rel=0.1)

    def test_tranche_mastery_requires_minimum_exposure(self):
        """Words need minimum exposure to count toward mastery."""
        tranche = VocabularyTranche(
            tranche_id=1,
            words=["lo", "mi"],
            description="Test",
        )
        word_stats = {
            "lo": WordStats(word="lo", times_seen=2, times_correct=2),  # Too few
            "mi": WordStats(word="mi", times_seen=5, times_correct=4),
        }
        # Only "mi" counts (lo has <3 attempts)
        mastery = tranche.mastery_level(word_stats)
        assert mastery == pytest.approx(0.8, rel=0.1)


class TestSessionState:
    """Test session state management."""

    def test_session_creation(self):
        """New session should be initialized correctly."""
        session = SessionState(
            session_id="test",
            started_at=datetime.now(),
        )
        assert session.exercises_completed == 0
        assert session.correct_count == 0
        assert not session.is_paused

    def test_pause_and_resume(self):
        """Pause should track time correctly."""
        session = SessionState(
            session_id="test",
            started_at=datetime.now(),
        )

        session.pause()
        assert session.is_paused

        import time
        time.sleep(0.1)

        session.resume()
        assert not session.is_paused
        assert session.total_pause_time_ms > 0

    def test_exercise_timing(self):
        """Exercise timing should be tracked."""
        session = SessionState(
            session_id="test",
            started_at=datetime.now(),
        )

        session.start_exercise()
        import time
        time.sleep(0.1)

        response_time = session.complete_exercise(is_correct=True)
        assert response_time > 50  # At least 50ms
        assert session.exercises_completed == 1
        assert session.correct_count == 1


class TestFrequencyAnalyzer:
    """Test frequency analysis."""

    def test_analyze_simple_corpus(self):
        """Should correctly count word frequencies."""
        pairs = [
            SentencePair("1", "Hello", "1", "coi mi"),
            SentencePair("2", "I go", "2", "mi klama"),
            SentencePair("3", "You go", "3", "do klama"),
        ]

        analyzer = FrequencyAnalyzer()
        analyzer.analyze_corpus(pairs)

        # "mi" appears twice, "klama" appears twice
        assert analyzer.get_rank("mi") is not None
        assert analyzer.get_rank("klama") is not None
        assert analyzer.total_unique_words == 4  # coi, mi, klama, do

    def test_top_words(self):
        """Should return most frequent words."""
        pairs = [
            SentencePair("1", "test", "1", "lo lo lo mi do"),
        ]

        analyzer = FrequencyAnalyzer()
        analyzer.analyze_corpus(pairs)

        top = analyzer.get_top_words(2)
        assert "lo" in top  # Most frequent


class TestExerciseGenerator:
    """Test exercise generation."""

    def test_translation_generation(self, generator):
        """Should generate translation exercises."""
        exercise = generator.generate_translation(to_lojban=True)
        assert exercise is not None
        assert exercise.exercise_type == ExerciseType.TRANSLATION_TO_LOJBAN
        assert exercise.prompt  # Has English prompt
        assert exercise.correct_answers  # Has Lojban answer

    def test_translation_to_english(self, generator):
        """Should generate Lojban->English translation."""
        exercise = generator.generate_translation(to_lojban=False)
        assert exercise is not None
        assert exercise.exercise_type == ExerciseType.TRANSLATION_TO_ENGLISH

    def test_fill_blank_sumti(self, generator):
        """Should generate fill-in-blank for sumti."""
        exercise = generator.generate_fill_blank(blank_selbri=False)
        # May return None if no suitable sentences found
        if exercise:
            assert exercise.exercise_type == ExerciseType.FILL_BLANK_SUMTI
            assert "___" in exercise.prompt

    def test_fill_blank_selbri(self, generator):
        """Should generate fill-in-blank for selbri."""
        exercise = generator.generate_fill_blank(blank_selbri=True)
        if exercise:
            assert exercise.exercise_type == ExerciseType.FILL_BLANK_SELBRI
            assert "___" in exercise.prompt

    def test_multiple_choice(self, generator):
        """Should generate multiple choice exercises."""
        exercise = generator.generate_multiple_choice(target_word="klama")
        if exercise:
            assert exercise.exercise_type == ExerciseType.MULTIPLE_CHOICE
            assert "klama" in exercise.prompt
            assert len(exercise.correct_answers) > 0

    def test_word_order(self, generator):
        """Should generate word ordering exercises."""
        exercise = generator.generate_word_order()
        if exercise:
            assert exercise.exercise_type == ExerciseType.WORD_ORDER
            assert "Words:" in exercise.prompt


class TestAnswerChecker:
    """Test answer checking."""

    @pytest.fixture
    def checker(self, index):
        return AnswerChecker(index)

    def test_exact_match(self, checker):
        """Exact match should be correct."""
        exercise = Exercise(
            id="test",
            exercise_type=ExerciseType.TRANSLATION_TO_LOJBAN,
            difficulty=Difficulty.BEGINNER,
            prompt="I go",
            correct_answers=["mi klama"],
            target_words=["mi", "klama"],
        )

        result = checker.check(exercise, "mi klama")
        assert result.is_correct
        assert result.partial_credit == 1.0

    def test_case_insensitive_match(self, checker):
        """Match should be case insensitive."""
        exercise = Exercise(
            id="test",
            exercise_type=ExerciseType.TRANSLATION_TO_LOJBAN,
            difficulty=Difficulty.BEGINNER,
            prompt="I go",
            correct_answers=["mi klama"],
            target_words=["mi", "klama"],
        )

        result = checker.check(exercise, "MI KLAMA")
        assert result.is_correct

    def test_partial_credit(self, checker):
        """Partial matches should get partial credit."""
        exercise = Exercise(
            id="test",
            exercise_type=ExerciseType.TRANSLATION_TO_LOJBAN,
            difficulty=Difficulty.BEGINNER,
            prompt="I go to the store",
            correct_answers=["mi klama lo zarci"],
            target_words=["mi", "klama", "lo", "zarci"],
        )

        # Missing "lo zarci"
        result = checker.check(exercise, "mi klama")
        assert not result.is_correct
        assert result.partial_credit > 0  # Got some words right

    def test_multiple_choice_number(self, checker):
        """Multiple choice should accept number answers."""
        exercise = Exercise(
            id="test",
            exercise_type=ExerciseType.MULTIPLE_CHOICE,
            difficulty=Difficulty.BEGINNER,
            prompt="What does 'klama' mean?\n  1. go\n  2. eat",
            correct_answers=["1", "go"],
            target_words=["klama"],
        )

        result = checker.check(exercise, "1")
        assert result.is_correct

    def test_fill_blank_correct(self, checker):
        """Fill in blank should check exact word."""
        exercise = Exercise(
            id="test",
            exercise_type=ExerciseType.FILL_BLANK_SUMTI,
            difficulty=Difficulty.BEGINNER,
            prompt="___ klama lo zarci",
            correct_answers=["mi"],
            target_words=["mi"],
        )

        result = checker.check(exercise, "mi")
        assert result.is_correct


class TestProgressTracker:
    """Test progress tracking and persistence."""

    @pytest.fixture
    def temp_progress_path(self):
        """Create temporary progress file."""
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
            return Path(f.name)

    def test_empty_progress(self, temp_progress_path):
        """Fresh tracker should have no data."""
        tracker = ProgressTracker(temp_progress_path)
        data = tracker.load()

        assert data.total_exercises == 0
        assert len(data.word_stats) == 0
        assert len(data.tranches) == 0

    def test_record_attempt(self, temp_progress_path):
        """Recording attempt should update stats."""
        tracker = ProgressTracker(temp_progress_path)

        attempt = ExerciseAttempt(
            exercise_id="test",
            timestamp=datetime.now(),
            user_answer="mi klama",
            is_correct=True,
            response_time_ms=5000,
            words_tested=["mi", "klama"],
        )

        tracker.record_attempt(attempt)
        data = tracker.load()

        assert data.total_exercises == 1
        assert data.total_correct == 1
        assert "mi" in data.word_stats
        assert data.word_stats["mi"].times_seen == 1
        assert data.word_stats["mi"].times_correct == 1

    def test_sm2_scheduling(self, temp_progress_path):
        """SM-2 should schedule next review."""
        tracker = ProgressTracker(temp_progress_path)

        # Record correct answer
        attempt = ExerciseAttempt(
            exercise_id="test",
            timestamp=datetime.now(),
            user_answer="klama",
            is_correct=True,
            response_time_ms=3000,
            words_tested=["klama"],
        )

        tracker.record_attempt(attempt)
        data = tracker.load()

        stats = data.word_stats["klama"]
        assert stats.next_review is not None
        assert stats.interval_days >= 1

    def test_persistence(self, temp_progress_path):
        """Data should persist across tracker instances."""
        # First tracker records data
        tracker1 = ProgressTracker(temp_progress_path)
        attempt = ExerciseAttempt(
            exercise_id="test",
            timestamp=datetime.now(),
            user_answer="test",
            is_correct=True,
            response_time_ms=1000,
            words_tested=["klama"],
        )
        tracker1.record_attempt(attempt)

        # Second tracker should see the data
        tracker2 = ProgressTracker(temp_progress_path)
        data = tracker2.load()

        assert data.total_exercises == 1
        assert "klama" in data.word_stats


class TestTranchesGeneration:
    """Test vocabulary tranche generation."""

    def test_tranches_created(self, corpus_pairs, index):
        """Should create vocabulary tranches from corpus."""
        if not corpus_pairs:
            pytest.skip("Corpus not available")

        analyzer = FrequencyAnalyzer(index)
        analyzer.analyze_corpus(corpus_pairs)
        tranches = analyzer.generate_tranches(tranche_size=15, max_tranches=5)

        assert len(tranches) > 0
        assert tranches[0].unlocked  # First tranche unlocked
        assert not tranches[1].unlocked if len(tranches) > 1 else True

    def test_tranche_words_ordered_by_frequency(self, corpus_pairs, index):
        """Tranche words should be ordered by frequency."""
        if not corpus_pairs:
            pytest.skip("Corpus not available")

        analyzer = FrequencyAnalyzer(index)
        analyzer.analyze_corpus(corpus_pairs)
        tranches = analyzer.generate_tranches(tranche_size=15, max_tranches=3)

        # First tranche should contain most common words
        first_words = set(tranches[0].words)
        common_words = {"lo", "mi", "do", "cu", "la", "pu", "nu"}
        overlap = first_words.intersection(common_words)

        # At least some common words should be in first tranche
        assert len(overlap) >= 3
