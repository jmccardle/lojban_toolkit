"""Answer validation for exercises."""

from dataclasses import dataclass
from typing import Optional

from ..morphology.decompose import split_words
from ..morphology.spelling import find_similar_words
from ..dictionary import DictionaryIndex
from .models import Exercise, ExerciseType


@dataclass
class CheckResult:
    """Result of checking an answer."""
    is_correct: bool
    feedback: str
    partial_credit: float = 0.0  # 0.0 to 1.0
    suggestion: Optional[str] = None


class AnswerChecker:
    """Check user answers against correct answers."""

    def __init__(self, index: Optional[DictionaryIndex] = None):
        self._index = index

    def check(self, exercise: Exercise, user_answer: str) -> CheckResult:
        """Check a user's answer against the exercise."""
        user_answer = user_answer.strip()

        if not user_answer:
            return CheckResult(
                is_correct=False,
                feedback="No answer provided.",
            )

        # Dispatch by exercise type
        if exercise.exercise_type in (
            ExerciseType.TRANSLATION_TO_LOJBAN,
            ExerciseType.TRANSLATION_TO_ENGLISH,
        ):
            return self._check_translation(exercise, user_answer)

        elif exercise.exercise_type in (
            ExerciseType.FILL_BLANK_SUMTI,
            ExerciseType.FILL_BLANK_SELBRI,
        ):
            return self._check_fill_blank(exercise, user_answer)

        elif exercise.exercise_type == ExerciseType.MULTIPLE_CHOICE:
            return self._check_multiple_choice(exercise, user_answer)

        elif exercise.exercise_type == ExerciseType.WORD_ORDER:
            return self._check_word_order(exercise, user_answer)

        return CheckResult(
            is_correct=False,
            feedback="Unknown exercise type.",
        )

    def _check_translation(self, exercise: Exercise, user_answer: str) -> CheckResult:
        """Check translation exercises with fuzzy matching."""
        user_normalized = self._normalize(user_answer)

        # Exact match
        for correct in exercise.correct_answers:
            if user_normalized == self._normalize(correct):
                return CheckResult(
                    is_correct=True,
                    feedback="Correct!",
                    partial_credit=1.0,
                )

        # Check word overlap for partial credit
        if exercise.exercise_type == ExerciseType.TRANSLATION_TO_LOJBAN:
            return self._check_lojban_translation(exercise, user_answer)
        else:
            return self._check_english_translation(exercise, user_answer)

    def _check_lojban_translation(self, exercise: Exercise, user_answer: str) -> CheckResult:
        """Check Lojban translation with word-level analysis."""
        user_words = set(split_words(user_answer))
        correct_text = exercise.correct_answers[0]
        correct_words = set(split_words(correct_text))

        # Calculate overlap
        overlap = user_words.intersection(correct_words)
        overlap_ratio = len(overlap) / max(len(correct_words), 1)

        # Check for typos in non-matching words
        typo_suggestions = []
        wrong_words = user_words - correct_words
        for word in wrong_words:
            if self._index:
                suggestions = find_similar_words(word, self._index, max_distance=2, limit=3)
                if suggestions and suggestions[0].word in correct_words:
                    typo_suggestions.append(f"'{word}' -> '{suggestions[0].word}'?")

        if overlap_ratio >= 0.8:
            return CheckResult(
                is_correct=False,
                feedback=f"Very close! You got {len(overlap)}/{len(correct_words)} words.",
                partial_credit=overlap_ratio,
                suggestion=f"Correct: {correct_text}",
            )
        elif overlap_ratio >= 0.5:
            feedback = f"Partially correct ({len(overlap)}/{len(correct_words)} words)."
            if typo_suggestions:
                feedback += f" Possible typos: {', '.join(typo_suggestions)}"
            return CheckResult(
                is_correct=False,
                feedback=feedback,
                partial_credit=overlap_ratio,
                suggestion=f"Correct: {correct_text}",
            )
        else:
            feedback = "Not quite."
            if typo_suggestions:
                feedback += f" Check: {', '.join(typo_suggestions)}"
            return CheckResult(
                is_correct=False,
                feedback=feedback,
                partial_credit=overlap_ratio,
                suggestion=f"Correct: {correct_text}",
            )

    def _check_english_translation(self, exercise: Exercise, user_answer: str) -> CheckResult:
        """Check English translation with flexible matching.

        Accepts answers that use glosswords or definition words from the
        Lojban words being tested, not just the exact Tatoeba translation.
        """
        user_words = set(self._normalize(user_answer).split())
        correct_text = exercise.correct_answers[0]
        correct_words = set(self._normalize(correct_text).split())

        # Remove common words for comparison
        stop_words = {
            'a', 'an', 'the', 'is', 'are', 'was', 'were', 'be', 'been', 'being',
            'to', 'of', 'in', 'on', 'at', 'for', 'with', 'by', 'from', 'as',
            'it', 'its', 'this', 'that', 'these', 'those', 'and', 'or', 'but',
            'if', 'then', 'so', 'than', 'when', 'where', 'how', 'what', 'who',
            'which', 'there', 'here', 'very', 'just', 'also', 'only', 'even',
            'do', 'does', 'did', 'have', 'has', 'had', 'will', 'would', 'could',
            'should', 'may', 'might', 'must', 'can', 'not', "don't", "doesn't",
            "isn't", "aren't", "wasn't", "weren't", "won't", "wouldn't",
        }
        user_content = user_words - stop_words
        correct_content = correct_words - stop_words

        if not correct_content:
            correct_content = correct_words

        # Build expanded acceptable words from glosswords and definitions
        acceptable_words = set(correct_content)
        if self._index and exercise.target_words:
            for lojban_word in exercise.target_words:
                valsi = self._index.lookup_lojban(lojban_word)
                if valsi:
                    # Add all glosswords
                    for gw in valsi.glosswords:
                        acceptable_words.update(self._normalize(gw).split())
                    # Add significant words from definition (skip stop words)
                    def_words = set(self._normalize(valsi.definition).split()) - stop_words
                    # Only add longer words from definition to avoid noise
                    acceptable_words.update(w for w in def_words if len(w) >= 4)

        # Check overlap with expanded acceptable words
        overlap = user_content.intersection(acceptable_words)
        overlap_ratio = len(overlap) / max(len(user_content), 1)

        # Also check original overlap for partial credit calculation
        original_overlap = user_content.intersection(correct_content)
        original_ratio = len(original_overlap) / max(len(correct_content), 1)

        if overlap_ratio >= 0.6 or original_ratio >= 0.7:
            return CheckResult(
                is_correct=True,
                feedback="Correct!",
                partial_credit=1.0,
            )
        elif overlap_ratio >= 0.3 or original_ratio >= 0.4:
            return CheckResult(
                is_correct=False,
                feedback="Partially correct. Key words are there.",
                partial_credit=max(overlap_ratio, original_ratio),
                suggestion=f"Expected: {correct_text}",
            )
        else:
            return CheckResult(
                is_correct=False,
                feedback="Not quite the meaning.",
                partial_credit=max(overlap_ratio, original_ratio),
                suggestion=f"Expected: {correct_text}",
            )

    def _check_fill_blank(self, exercise: Exercise, user_answer: str) -> CheckResult:
        """Check fill-in-the-blank exercises."""
        user_normalized = self._normalize(user_answer)

        # Check exact match
        for correct in exercise.correct_answers:
            if user_normalized == self._normalize(correct):
                return CheckResult(
                    is_correct=True,
                    feedback="Correct!",
                    partial_credit=1.0,
                )

        # Check for close spelling
        correct_word = exercise.correct_answers[0]
        if self._index:
            suggestions = find_similar_words(user_answer, self._index, max_distance=2, limit=3)
            if suggestions and suggestions[0].word.lower() == correct_word.lower():
                return CheckResult(
                    is_correct=False,
                    feedback=f"Close! Check your spelling.",
                    partial_credit=0.5,
                    suggestion=f"Correct: {correct_word}",
                )

        return CheckResult(
            is_correct=False,
            feedback="Incorrect.",
            partial_credit=0.0,
            suggestion=f"Correct: {correct_word}",
        )

    def _check_multiple_choice(self, exercise: Exercise, user_answer: str) -> CheckResult:
        """Check multiple choice exercises."""
        user_normalized = self._normalize(user_answer)

        for correct in exercise.correct_answers:
            if user_normalized == self._normalize(correct):
                return CheckResult(
                    is_correct=True,
                    feedback="Correct!",
                    partial_credit=1.0,
                )

        return CheckResult(
            is_correct=False,
            feedback="Incorrect.",
            partial_credit=0.0,
            suggestion=f"Correct: {exercise.correct_answers[1] if len(exercise.correct_answers) > 1 else exercise.correct_answers[0]}",
        )

    def _check_word_order(self, exercise: Exercise, user_answer: str) -> CheckResult:
        """Check word ordering exercises."""
        user_words = split_words(user_answer)

        # Check exact order match
        for correct in exercise.correct_answers:
            correct_words = split_words(correct)
            if user_words == correct_words:
                return CheckResult(
                    is_correct=True,
                    feedback="Correct!",
                    partial_credit=1.0,
                )

        # Check if all words are present (just wrong order)
        correct_text = exercise.correct_answers[0]
        correct_words = split_words(correct_text)

        user_set = set(user_words)
        correct_set = set(correct_words)

        if user_set == correct_set:
            # All words present, just wrong order
            # Check how many are in right position
            matches = sum(1 for u, c in zip(user_words, correct_words) if u == c)
            partial = matches / len(correct_words)

            return CheckResult(
                is_correct=False,
                feedback=f"Words correct, but wrong order ({matches}/{len(correct_words)} in place).",
                partial_credit=partial,
                suggestion=f"Correct: {correct_text}",
            )
        else:
            # Missing or extra words
            missing = correct_set - user_set
            extra = user_set - correct_set

            feedback_parts = []
            if missing:
                feedback_parts.append(f"Missing: {', '.join(missing)}")
            if extra:
                feedback_parts.append(f"Extra: {', '.join(extra)}")

            return CheckResult(
                is_correct=False,
                feedback=" ".join(feedback_parts) or "Incorrect words.",
                partial_credit=0.0,
                suggestion=f"Correct: {correct_text}",
            )

    @staticmethod
    def _normalize(text: str) -> str:
        """Normalize text for comparison."""
        # Lowercase, strip, collapse whitespace
        text = text.lower().strip()
        text = ' '.join(text.split())
        # Remove common punctuation
        for char in '.,!?;:':
            text = text.replace(char, '')
        return text
