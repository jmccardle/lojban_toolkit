"""Corpus module - parallel text loading and management."""

from .tatoeba import load_tatoeba, SentencePair, search_pairs

__all__ = ["load_tatoeba", "SentencePair", "search_pairs"]
