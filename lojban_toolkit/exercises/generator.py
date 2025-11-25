"""Exercise generation from Tatoeba corpus and dictionary."""

import hashlib
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from ..corpus.tatoeba import load_tatoeba, SentencePair
from ..dictionary import DictionaryIndex
from ..morphology.decompose import split_words
from ..parser import parse, NodeType
from .models import (
    Exercise,
    ExerciseType,
    Difficulty,
)
from .frequency import FrequencyAnalyzer


@dataclass
class GeneratorConfig:
    """Configuration for exercise generation."""
    min_words: int = 2          # Minimum words in sentence
    max_words: int = 15         # Maximum words in sentence
    require_parse: bool = True  # Only use parseable sentences


class ExerciseGenerator:
    """Generate exercises from corpus and dictionary data."""

    def __init__(
        self,
        pairs: list[SentencePair],
        index: DictionaryIndex,
        frequency: Optional[FrequencyAnalyzer] = None,
    ):
        self._pairs = pairs
        self._index = index
        self._frequency = frequency

        # Pre-filter pairs by word count
        self._pairs_by_length: dict[int, list[SentencePair]] = {}
        for pair in pairs:
            word_count = len(split_words(pair.lojban))
            if word_count not in self._pairs_by_length:
                self._pairs_by_length[word_count] = []
            self._pairs_by_length[word_count].append(pair)

        # Cache for filtered pairs (vocab_hash -> filtered_pairs)
        self._filtered_cache: dict[str, list[SentencePair]] = {}

    @classmethod
    def from_paths(
        cls,
        corpus_path: Path,
        index: Optional[DictionaryIndex] = None,
    ) -> "ExerciseGenerator":
        """Create generator from file paths."""
        pairs = load_tatoeba(corpus_path)

        if index is None:
            index = DictionaryIndex().load_all()

        frequency = FrequencyAnalyzer(index)
        frequency.analyze_corpus(pairs)

        return cls(pairs, index, frequency)

    def generate_translation(
        self,
        to_lojban: bool = True,
        target_words: Optional[list[str]] = None,
        difficulty: Optional[Difficulty] = None,
        config: Optional[GeneratorConfig] = None,
    ) -> Optional[Exercise]:
        """Generate a translation exercise.

        Args:
            to_lojban: If True, English->Lojban. If False, Lojban->English.
            target_words: Prefer sentences containing these words.
            difficulty: Target difficulty level.
            config: Generation configuration.
        """
        config = config or GeneratorConfig()

        # Select candidate pairs
        candidates = self._filter_pairs(target_words, difficulty, config)
        if not candidates:
            return None

        pair = random.choice(candidates)
        words = split_words(pair.lojban)

        exercise_type = (
            ExerciseType.TRANSLATION_TO_LOJBAN if to_lojban
            else ExerciseType.TRANSLATION_TO_ENGLISH
        )

        if to_lojban:
            prompt = pair.english
            correct_answers = [pair.lojban]
            hint = self._make_translation_hint(pair.lojban, words)
        else:
            prompt = pair.lojban
            correct_answers = [pair.english]
            hint = self._make_english_hint(words)

        return Exercise(
            id=self._make_id(pair, exercise_type),
            exercise_type=exercise_type,
            difficulty=self._estimate_difficulty(words),
            prompt=prompt,
            correct_answers=correct_answers,
            hint=hint,
            source_pair_id=pair.lojban_id,
            target_words=words,
            lojban_text=pair.lojban,  # For TTS
        )

    def generate_fill_blank(
        self,
        blank_selbri: bool = False,
        target_words: Optional[list[str]] = None,
        difficulty: Optional[Difficulty] = None,
        config: Optional[GeneratorConfig] = None,
    ) -> Optional[Exercise]:
        """Generate a fill-in-the-blank exercise.

        Args:
            blank_selbri: If True, remove selbri. If False, remove sumti.
            target_words: Prefer sentences containing these words.
            difficulty: Target difficulty level.
            config: Generation configuration.
        """
        config = config or GeneratorConfig()
        candidates = self._filter_pairs(target_words, difficulty, config)

        # Try candidates until we find one we can parse and blank
        random.shuffle(candidates)

        for pair in candidates[:50]:  # Limit attempts
            words = split_words(pair.lojban)

            # Try to parse and find blankable element
            result = parse(pair.lojban, self._index)
            if not result.success:
                continue

            # Find selbri or sumti to blank
            if blank_selbri:
                targets = result.tree.find_all(NodeType.SELBRI)
                exercise_type = ExerciseType.FILL_BLANK_SELBRI
            else:
                targets = result.tree.find_all(NodeType.SUMTI)
                exercise_type = ExerciseType.FILL_BLANK_SUMTI

            # Filter to single-word targets for simplicity
            blankable = [t for t in targets if len(split_words(t.text)) == 1]
            if not blankable:
                continue

            target = random.choice(blankable)
            blank_word = split_words(target.text)[0]

            # Create blanked sentence
            blanked = pair.lojban.replace(blank_word, "___", 1)

            # Find position
            blank_pos = pair.lojban.find(blank_word)
            context_before = pair.lojban[:blank_pos].strip()
            context_after = pair.lojban[blank_pos + len(blank_word):].strip()

            # Get hint from dictionary
            hint = None
            valsi = self._index.lookup_lojban(blank_word)
            if valsi:
                if valsi.glosswords:
                    hint = f"Meaning: {', '.join(valsi.glosswords[:3])}"

            return Exercise(
                id=self._make_id(pair, exercise_type),
                exercise_type=exercise_type,
                difficulty=self._estimate_difficulty(words),
                prompt=f"{blanked}\n({pair.english})",
                correct_answers=[blank_word],
                hint=hint,
                source_pair_id=pair.lojban_id,
                target_words=[blank_word],
                blank_position=blank_pos,
                context_before=context_before,
                context_after=context_after,
                lojban_text=pair.lojban,  # For TTS
            )

        return None

    def generate_multiple_choice(
        self,
        target_word: Optional[str] = None,
        num_choices: int = 4,
        difficulty: Optional[Difficulty] = None,
    ) -> Optional[Exercise]:
        """Generate a vocabulary multiple choice exercise.

        Shows a Lojban word and asks for the correct English meaning.
        """
        # Select target word
        if target_word is None:
            # Pick a random word from frequency list
            if self._frequency:
                top_words = self._frequency.get_top_words(200)
                target_word = random.choice(top_words)
            else:
                return None

        valsi = self._index.lookup_lojban(target_word)
        if not valsi or not valsi.glosswords:
            return None

        correct_answer = valsi.glosswords[0]

        # Generate distractors from semantically unrelated words
        distractors = []
        attempts = 0
        while len(distractors) < num_choices - 1 and attempts < 100:
            attempts += 1
            if self._frequency:
                candidate = random.choice(self._frequency.get_top_words(300))
            else:
                continue

            candidate_valsi = self._index.lookup_lojban(candidate)
            if candidate_valsi and candidate_valsi.glosswords:
                distractor = candidate_valsi.glosswords[0]
                if distractor != correct_answer and distractor not in distractors:
                    distractors.append(distractor)

        if len(distractors) < num_choices - 1:
            return None

        # Shuffle choices
        all_choices = [correct_answer] + distractors
        random.shuffle(all_choices)

        # Format prompt with numbered choices
        choices_text = "\n".join(f"  {i+1}. {c}" for i, c in enumerate(all_choices))
        prompt = f"What does '{target_word}' mean?\n{choices_text}"

        # Correct answer could be number or text
        correct_idx = all_choices.index(correct_answer)
        correct_answers = [
            str(correct_idx + 1),
            correct_answer,
            correct_answer.lower(),
        ]

        return Exercise(
            id=f"mcq_{target_word}",
            exercise_type=ExerciseType.MULTIPLE_CHOICE,
            difficulty=difficulty or Difficulty.BEGINNER,
            prompt=prompt,
            correct_answers=correct_answers,
            hint=f"It's a {valsi.word_type.name.lower()}" if valsi.word_type else None,
            target_words=[target_word],
            lojban_text=target_word,  # For TTS
        )

    def generate_word_order(
        self,
        target_words: Optional[list[str]] = None,
        difficulty: Optional[Difficulty] = None,
        config: Optional[GeneratorConfig] = None,
    ) -> Optional[Exercise]:
        """Generate a word ordering exercise.

        Shows scrambled words and asks user to arrange them correctly.
        """
        config = config or GeneratorConfig()
        config = GeneratorConfig(
            min_words=max(3, config.min_words),  # Need at least 3 words
            max_words=min(8, config.max_words),  # Keep it manageable
            require_parse=True,
        )

        candidates = self._filter_pairs(target_words, difficulty, config)
        if not candidates:
            return None

        pair = random.choice(candidates)
        words = split_words(pair.lojban)

        # Shuffle words
        shuffled = words.copy()
        while shuffled == words:  # Ensure actually shuffled
            random.shuffle(shuffled)

        prompt = f"Arrange these words to translate:\n\"{pair.english}\"\n\nWords: {' | '.join(shuffled)}"

        return Exercise(
            id=self._make_id(pair, ExerciseType.WORD_ORDER),
            exercise_type=ExerciseType.WORD_ORDER,
            difficulty=self._estimate_difficulty(words),
            prompt=prompt,
            correct_answers=[pair.lojban, " ".join(words)],
            hint=f"First word: {words[0]}" if words else None,
            source_pair_id=pair.lojban_id,
            target_words=words,
            lojban_text=pair.lojban,  # For TTS (correct answer)
        )

    def generate_exercise(
        self,
        exercise_type: Optional[ExerciseType] = None,
        target_words: Optional[list[str]] = None,
        difficulty: Optional[Difficulty] = None,
    ) -> Optional[Exercise]:
        """Generate a random exercise of any type.

        Args:
            exercise_type: Specific type, or None for random.
            target_words: Prefer exercises with these words.
            difficulty: Target difficulty.
        """
        if exercise_type is None:
            exercise_type = random.choice(list(ExerciseType))

        if exercise_type == ExerciseType.TRANSLATION_TO_LOJBAN:
            return self.generate_translation(to_lojban=True, target_words=target_words, difficulty=difficulty)
        elif exercise_type == ExerciseType.TRANSLATION_TO_ENGLISH:
            return self.generate_translation(to_lojban=False, target_words=target_words, difficulty=difficulty)
        elif exercise_type == ExerciseType.FILL_BLANK_SELBRI:
            return self.generate_fill_blank(blank_selbri=True, target_words=target_words, difficulty=difficulty)
        elif exercise_type == ExerciseType.FILL_BLANK_SUMTI:
            return self.generate_fill_blank(blank_selbri=False, target_words=target_words, difficulty=difficulty)
        elif exercise_type == ExerciseType.MULTIPLE_CHOICE:
            word = target_words[0] if target_words else None
            return self.generate_multiple_choice(target_word=word, difficulty=difficulty)
        elif exercise_type == ExerciseType.WORD_ORDER:
            return self.generate_word_order(target_words=target_words, difficulty=difficulty)

        return None

    def _filter_pairs(
        self,
        target_words: Optional[list[str]],
        difficulty: Optional[Difficulty],
        config: GeneratorConfig,
    ) -> list[SentencePair]:
        """Filter pairs by criteria, preferring sentences with more known words."""
        # Create cache key from parameters
        cache_key = None
        if target_words:
            # Use frozenset hash for vocab, plus difficulty
            vocab_key = hash(frozenset(target_words[:100]))  # Limit for hash stability
            diff_key = difficulty.value if difficulty else 0
            cache_key = f"{vocab_key}_{diff_key}_{config.min_words}_{config.max_words}"

            if cache_key in self._filtered_cache:
                return self._filtered_cache[cache_key]

        # Start with length-filtered pairs
        candidates = []
        for length in range(config.min_words, config.max_words + 1):
            candidates.extend(self._pairs_by_length.get(length, []))

        # Filter by difficulty
        if difficulty:
            candidates = [
                p for p in candidates
                if self._estimate_difficulty(split_words(p.lojban)) == difficulty
            ]

        # Score and sort by vocabulary coverage if target_words provided
        if target_words:
            target_set = set(w.lower() for w in target_words)

            def score_pair(pair: SentencePair) -> float:
                """Score by percentage of words in target vocabulary."""
                words = split_words(pair.lojban)
                if not words:
                    return 0.0
                known = sum(1 for w in words if w in target_set)
                return known / len(words)

            # Score all candidates
            scored = [(score_pair(p), p) for p in candidates]

            # Filter to those with at least 30% known words
            scored = [(s, p) for s, p in scored if s >= 0.3]

            # Sort by score (highest first) and take top candidates
            scored.sort(key=lambda x: -x[0])

            # Return top 500 best-matching sentences (enough variety, but prioritized)
            candidates = [p for _, p in scored[:500]]

            # Cache the result
            if cache_key:
                self._filtered_cache[cache_key] = candidates

        return candidates

    def _estimate_difficulty(self, words: list[str]) -> Difficulty:
        """Estimate difficulty based on word frequency and count."""
        if len(words) <= 3:
            return Difficulty.BEGINNER
        elif len(words) <= 5:
            return Difficulty.ELEMENTARY
        elif len(words) <= 8:
            return Difficulty.INTERMEDIATE
        elif len(words) <= 12:
            return Difficulty.ADVANCED
        else:
            return Difficulty.EXPERT

    def _make_id(self, pair: SentencePair, exercise_type: ExerciseType) -> str:
        """Create unique exercise ID."""
        content = f"{pair.lojban_id}_{exercise_type.name}"
        return hashlib.md5(content.encode()).hexdigest()[:12]

    def _make_translation_hint(self, lojban: str, words: list[str]) -> str:
        """Create hint for translation exercise."""
        hints = []
        for word in words[:3]:  # First 3 words
            valsi = self._index.lookup_lojban(word)
            if valsi and valsi.glosswords:
                hints.append(f"{word}={valsi.glosswords[0]}")
        return ", ".join(hints) if hints else "Use the dictionary"

    def _make_english_hint(self, words: list[str]) -> str:
        """Create hint for Lojban->English translation."""
        hints = []
        for word in words[:3]:
            valsi = self._index.lookup_lojban(word)
            if valsi and valsi.glosswords:
                hints.append(valsi.glosswords[0])
        return f"Key words: {', '.join(hints)}" if hints else ""
