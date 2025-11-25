"""Morphology module - word classification and analysis for Lojban."""

from .classifier import classify_word, WordClass, is_valid_lojban
from .decompose import decompose_lujvo, split_words
from .spelling import (
    suggest_corrections,
    find_similar_words,
    levenshtein_distance,
    damerau_levenshtein_distance,
    SpellingSuggestion,
)

__all__ = [
    "classify_word",
    "WordClass",
    "is_valid_lojban",
    "decompose_lujvo",
    "split_words",
    "suggest_corrections",
    "find_similar_words",
    "levenshtein_distance",
    "damerau_levenshtein_distance",
    "SpellingSuggestion",
]
