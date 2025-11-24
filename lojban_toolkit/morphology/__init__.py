"""Morphology module - word classification and analysis for Lojban."""

from .classifier import classify_word, WordClass, is_valid_lojban
from .decompose import decompose_lujvo, split_words

__all__ = [
    "classify_word",
    "WordClass",
    "is_valid_lojban",
    "decompose_lujvo",
    "split_words",
]
