"""Spelling suggestions using edit distance for Lojban words.

Provides fuzzy matching for unknown words to suggest corrections.
Handles Lojban-specific considerations like apostrophe variations.
"""

from typing import Optional
from dataclasses import dataclass


@dataclass
class SpellingSuggestion:
    """A spelling suggestion with its edit distance."""
    word: str
    distance: int

    def __lt__(self, other):
        return self.distance < other.distance


def levenshtein_distance(s1: str, s2: str) -> int:
    """Calculate Levenshtein edit distance between two strings.

    Operations: insert, delete, substitute (each costs 1).

    Args:
        s1: First string
        s2: Second string

    Returns:
        Minimum number of edits to transform s1 into s2
    """
    if len(s1) < len(s2):
        return levenshtein_distance(s2, s1)

    if len(s2) == 0:
        return len(s1)

    # Use two rows for space efficiency
    previous_row = range(len(s2) + 1)

    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            # Cost is 0 if characters match, 1 otherwise
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row

    return previous_row[-1]


def damerau_levenshtein_distance(s1: str, s2: str) -> int:
    """Calculate Damerau-Levenshtein distance (includes transpositions).

    Operations: insert, delete, substitute, transpose adjacent chars (each costs 1).
    Better for typos where adjacent characters are swapped.

    Args:
        s1: First string
        s2: Second string

    Returns:
        Minimum number of edits to transform s1 into s2
    """
    len1, len2 = len(s1), len(s2)

    # Create distance matrix
    d = [[0] * (len2 + 1) for _ in range(len1 + 1)]

    for i in range(len1 + 1):
        d[i][0] = i
    for j in range(len2 + 1):
        d[0][j] = j

    for i in range(1, len1 + 1):
        for j in range(1, len2 + 1):
            cost = 0 if s1[i-1] == s2[j-1] else 1

            d[i][j] = min(
                d[i-1][j] + 1,      # deletion
                d[i][j-1] + 1,      # insertion
                d[i-1][j-1] + cost  # substitution
            )

            # Transposition
            if i > 1 and j > 1 and s1[i-1] == s2[j-2] and s1[i-2] == s2[j-1]:
                d[i][j] = min(d[i][j], d[i-2][j-2] + cost)

    return d[len1][len2]


def normalize_lojban(word: str) -> str:
    """Normalize a Lojban word for comparison.

    Handles:
    - Lowercase conversion
    - Apostrophe normalization (h → ')
    - Pause dot removal for comparison
    """
    word = word.lower()
    # Some old texts use 'h' for apostrophe
    word = word.replace('h', "'")
    # Remove pause dots for comparison (but keep internal structure)
    word = word.strip('.')
    return word


def suggest_corrections(
    word: str,
    vocabulary: list[str],
    max_distance: int = 2,
    limit: int = 5,
    use_damerau: bool = True
) -> list[SpellingSuggestion]:
    """Find spelling suggestions for an unknown word.

    Args:
        word: The unknown word to find suggestions for
        vocabulary: List of valid words to search
        max_distance: Maximum edit distance to consider (default 2)
        limit: Maximum number of suggestions to return
        use_damerau: Use Damerau-Levenshtein (includes transpositions)

    Returns:
        List of SpellingSuggestion sorted by distance (closest first)
    """
    word = normalize_lojban(word)
    distance_fn = damerau_levenshtein_distance if use_damerau else levenshtein_distance

    suggestions = []

    for candidate in vocabulary:
        normalized = normalize_lojban(candidate)

        # Quick length check to skip obviously different words
        if abs(len(normalized) - len(word)) > max_distance:
            continue

        dist = distance_fn(word, normalized)

        if dist <= max_distance and dist > 0:  # dist > 0 excludes exact matches
            suggestions.append(SpellingSuggestion(candidate, dist))

    # Sort by distance, then alphabetically for ties
    suggestions.sort(key=lambda s: (s.distance, s.word))

    return suggestions[:limit]


def find_similar_words(
    word: str,
    index: "DictionaryIndex",
    max_distance: int = 2,
    limit: int = 5
) -> list[SpellingSuggestion]:
    """Find similar words from the dictionary index.

    Convenience function that extracts vocabulary from DictionaryIndex.

    Args:
        word: The unknown word to find suggestions for
        index: DictionaryIndex instance
        max_distance: Maximum edit distance to consider
        limit: Maximum number of suggestions to return

    Returns:
        List of SpellingSuggestion sorted by distance
    """
    # Get all Lojban words from the index
    vocabulary = list(index._lojban_index.keys())
    return suggest_corrections(word, vocabulary, max_distance, limit)
