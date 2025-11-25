"""Word frequency analysis and vocabulary tranche generation."""

from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from ..corpus.tatoeba import load_tatoeba, SentencePair
from ..morphology.decompose import split_words
from ..dictionary import DictionaryIndex
from ..dictionary.models import WordType
from .models import VocabularyTranche


# Default tranche size
TRANCHE_SIZE = 15


@dataclass
class WordFrequency:
    """Frequency data for a single word."""
    word: str
    count: int
    rank: int
    cumulative_coverage: float  # Percentage of corpus covered up to this word
    word_type: Optional[WordType] = None


class FrequencyAnalyzer:
    """Analyze word frequencies from corpus data."""

    def __init__(self, index: Optional[DictionaryIndex] = None):
        self._index = index
        self._frequencies: dict[str, WordFrequency] = {}
        self._ranked_words: list[str] = []
        self._total_occurrences: int = 0

    def analyze_corpus(self, pairs: list[SentencePair]) -> "FrequencyAnalyzer":
        """Analyze word frequencies from sentence pairs."""
        word_counts = Counter()

        for pair in pairs:
            words = split_words(pair.lojban)
            word_counts.update(words)

        self._total_occurrences = sum(word_counts.values())
        self._ranked_words = []
        self._frequencies = {}

        cumulative = 0
        for rank, (word, count) in enumerate(word_counts.most_common(), 1):
            cumulative += count
            coverage = cumulative / self._total_occurrences

            word_type = None
            if self._index:
                valsi = self._index.lookup_lojban(word)
                if valsi:
                    word_type = valsi.word_type

            self._frequencies[word] = WordFrequency(
                word=word,
                count=count,
                rank=rank,
                cumulative_coverage=coverage,
                word_type=word_type,
            )
            self._ranked_words.append(word)

        return self

    def analyze_from_path(self, corpus_path: Path) -> "FrequencyAnalyzer":
        """Load corpus and analyze frequencies."""
        pairs = load_tatoeba(corpus_path)
        return self.analyze_corpus(pairs)

    def get_frequency(self, word: str) -> Optional[WordFrequency]:
        """Get frequency data for a word."""
        return self._frequencies.get(word.lower())

    def get_rank(self, word: str) -> Optional[int]:
        """Get frequency rank for a word (1 = most common)."""
        freq = self._frequencies.get(word.lower())
        return freq.rank if freq else None

    def get_top_words(self, n: int) -> list[str]:
        """Get top N most frequent words."""
        return self._ranked_words[:n]

    def words_for_coverage(self, target_coverage: float) -> list[str]:
        """Get minimum words needed to reach target coverage (0.0-1.0)."""
        result = []
        for word in self._ranked_words:
            result.append(word)
            if self._frequencies[word].cumulative_coverage >= target_coverage:
                break
        return result

    @property
    def total_unique_words(self) -> int:
        """Total unique words in corpus."""
        return len(self._frequencies)

    @property
    def total_occurrences(self) -> int:
        """Total word occurrences in corpus."""
        return self._total_occurrences

    def generate_tranches(
        self,
        tranche_size: int = TRANCHE_SIZE,
        max_tranches: int = 30,
    ) -> list[VocabularyTranche]:
        """Generate vocabulary tranches from frequency data.

        Organizes words into groups optimized for learning:
        - Each tranche has ~5 cmavo + ~10 brivla for balanced learning
        - Words ordered by frequency within each category
        """
        tranches = []
        used_words = set()

        # Separate cmavo and brivla for better tranche organization
        cmavo_words = []
        brivla_words = []

        for word in self._ranked_words:
            freq = self._frequencies[word]

            # Skip very rare words and names
            if freq.count < 5:
                continue

            # Skip names (cmevla) - they're proper nouns
            if freq.word_type == WordType.CMEVLA:
                continue

            # Skip punctuation-like words
            if word.startswith('.') and word.endswith('.'):
                continue

            if freq.word_type in (WordType.CMAVO,):
                cmavo_words.append(word)
            elif freq.word_type in (WordType.GISMU, WordType.LUJVO, WordType.FUHIVLA):
                brivla_words.append(word)

        # Build tranches: each has 5 cmavo + 10 brivla for balanced learning
        cmavo_idx = 0
        brivla_idx = 0
        cmavo_per_tranche = 5
        brivla_per_tranche = 10

        while len(tranches) < max_tranches:
            chunk = []
            description_parts = []

            # Add cmavo (5 per tranche)
            cmavo_to_add = min(cmavo_per_tranche, len(cmavo_words) - cmavo_idx)
            if cmavo_to_add > 0:
                chunk.extend(cmavo_words[cmavo_idx:cmavo_idx + cmavo_to_add])
                cmavo_idx += cmavo_to_add
                description_parts.append("grammar")

            # Add brivla (10 per tranche)
            brivla_to_add = min(brivla_per_tranche, len(brivla_words) - brivla_idx)
            if brivla_to_add > 0:
                chunk.extend(brivla_words[brivla_idx:brivla_idx + brivla_to_add])
                brivla_idx += brivla_to_add
                description_parts.append("vocabulary")

            if not chunk:
                break

            tranches.append(VocabularyTranche(
                tranche_id=len(tranches) + 1,
                words=chunk,
                description=f"Level {len(tranches) + 1}: {' + '.join(description_parts)}",
                unlocked=(len(tranches) == 0),  # First tranche unlocked
            ))
            used_words.update(chunk)

        return tranches


def create_default_tranches(
    corpus_path: Path,
    index: Optional[DictionaryIndex] = None,
) -> list[VocabularyTranche]:
    """Create default vocabulary tranches from Tatoeba corpus."""
    analyzer = FrequencyAnalyzer(index)
    analyzer.analyze_from_path(corpus_path)
    return analyzer.generate_tranches()
