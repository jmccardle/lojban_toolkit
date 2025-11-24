"""Lujvo decomposition and word splitting for Lojban text."""

import re
from dataclasses import dataclass
from typing import Optional

from .classifier import VOWELS, CONSONANTS, APOSTROPHE


@dataclass
class DecompositionResult:
    """Result of lujvo decomposition."""
    lujvo: str
    rafsi_chain: list[str]
    source_words: list[str]  # The gismu/cmavo each rafsi comes from
    confidence: float


def decompose_lujvo(
    lujvo: str,
    rafsi_map: Optional[dict[str, str]] = None
) -> DecompositionResult:
    """Decompose a lujvo into its component rafsi.

    Args:
        lujvo: The compound word to decompose
        rafsi_map: Optional mapping of rafsi -> source gismu/cmavo

    Returns:
        DecompositionResult with the rafsi chain and source words
    """
    lujvo = lujvo.lower().strip()
    rafsi_chain = []
    source_words = []
    pos = 0

    while pos < len(lujvo):
        # Try to match rafsi patterns (longest first)
        matched = False

        # 5-letter rafsi (full gismu at end)
        if pos + 5 == len(lujvo):
            candidate = lujvo[pos:pos+5]
            if _is_gismu_rafsi(candidate):
                rafsi_chain.append(candidate)
                if rafsi_map and candidate in rafsi_map:
                    source_words.append(rafsi_map[candidate])
                else:
                    source_words.append(candidate)
                pos += 5
                matched = True
                continue

        # 4-letter rafsi (CVCC, CCVC)
        if pos + 4 <= len(lujvo):
            candidate = lujvo[pos:pos+4]
            if _is_4_letter_rafsi(candidate):
                rafsi_chain.append(candidate)
                if rafsi_map and candidate in rafsi_map:
                    source_words.append(rafsi_map[candidate])
                else:
                    source_words.append(candidate)
                pos += 4
                matched = True
                continue

        # 3-letter rafsi (CVC, CCV, CVV)
        if pos + 3 <= len(lujvo):
            candidate = lujvo[pos:pos+3]
            if _is_3_letter_rafsi(candidate):
                rafsi_chain.append(candidate)
                if rafsi_map and candidate in rafsi_map:
                    source_words.append(rafsi_map[candidate])
                else:
                    source_words.append(candidate)
                pos += 3
                matched = True
                continue

        # Hyphen 'y' between rafsi
        if lujvo[pos] == 'y':
            pos += 1
            continue

        # Hyphen "r" or "n" before certain patterns
        if lujvo[pos] in ('r', 'n') and pos + 1 < len(lujvo):
            pos += 1
            continue

        # If nothing matched, something's wrong
        if not matched:
            # Return partial result
            break

    confidence = 1.0 if pos == len(lujvo) else pos / len(lujvo)

    return DecompositionResult(
        lujvo=lujvo,
        rafsi_chain=rafsi_chain,
        source_words=source_words,
        confidence=confidence,
    )


def _is_3_letter_rafsi(s: str) -> bool:
    """Check if string is a valid 3-letter rafsi: CVC, CCV, or CVV."""
    if len(s) != 3:
        return False

    # CVC
    if s[0] in CONSONANTS and s[1] in VOWELS and s[2] in CONSONANTS:
        return True
    # CCV
    if s[0] in CONSONANTS and s[1] in CONSONANTS and s[2] in VOWELS:
        return True
    # CVV (includes CV'V collapsed)
    if s[0] in CONSONANTS and s[1] in VOWELS and s[2] in VOWELS:
        return True

    return False


def _is_4_letter_rafsi(s: str) -> bool:
    """Check if string is a valid 4-letter rafsi: CVCC or CCVC."""
    if len(s) != 4:
        return False

    # CVCC
    if (s[0] in CONSONANTS and s[1] in VOWELS and
        s[2] in CONSONANTS and s[3] in CONSONANTS):
        return True
    # CCVC
    if (s[0] in CONSONANTS and s[1] in CONSONANTS and
        s[2] in VOWELS and s[3] in CONSONANTS):
        return True

    return False


def _is_gismu_rafsi(s: str) -> bool:
    """Check if string could be a gismu used as final rafsi."""
    if len(s) != 5:
        return False

    # CVCCV
    if (s[0] in CONSONANTS and s[1] in VOWELS and
        s[2] in CONSONANTS and s[3] in CONSONANTS and s[4] in VOWELS):
        return True
    # CCVCV
    if (s[0] in CONSONANTS and s[1] in CONSONANTS and
        s[2] in VOWELS and s[3] in CONSONANTS and s[4] in VOWELS):
        return True

    return False


def split_words(text: str) -> list[str]:
    """Split Lojban text into individual words.

    Handles:
    - Whitespace separation
    - Periods as word boundaries (pauses)
    - Cmavo that may be written together
    """
    # Normalize whitespace
    text = text.strip()

    # Split on whitespace and periods
    # But preserve periods attached to words (like .i)
    tokens = []

    # First pass: split on whitespace
    raw_tokens = text.split()

    for token in raw_tokens:
        # Handle periods
        token = token.strip()
        if not token:
            continue

        # Leading period (pause/hesitation)
        if token.startswith('.') and len(token) > 1:
            # Keep it attached (it's part of the word, like .i or .ai)
            pass

        # Trailing period (sentence end) - usually not attached in Lojban
        if token.endswith('.') and len(token) > 1 and not token.startswith('.'):
            token = token[:-1]

        if token:
            tokens.append(token.lower())

    return tokens


def tokenize_lojban(text: str) -> list[tuple[str, str]]:
    """Tokenize Lojban text into (word, word_type) pairs.

    This is a more sophisticated tokenizer that also attempts to
    split concatenated cmavo.
    """
    from .classifier import classify_word, WordClass

    words = split_words(text)
    result = []

    for word in words:
        classification = classify_word(word)

        # If it's a long cmavo-looking thing, try to split it
        if (classification.word_class == WordClass.INVALID and
            len(word) > 4 and
            all(c in VOWELS | CONSONANTS | {APOSTROPHE} for c in word)):

            # Try to split into cmavo
            sub_cmavo = _try_split_cmavo(word)
            if sub_cmavo:
                for cm in sub_cmavo:
                    result.append((cm, "cmavo"))
                continue

        result.append((word, classification.word_class.name.lower()))

    return result


def _try_split_cmavo(word: str) -> Optional[list[str]]:
    """Try to split a string into multiple cmavo.

    E.g., 'lenu' -> ['le', 'nu'], 'loinu' -> ['lo', 'i', 'nu']
    """
    # Common cmavo for greedy matching (longer first)
    common_cmavo = [
        # 4-letter
        "pu'o", "ba'o", "ca'o", "za'a", "nu'o",
        # 3-letter
        "poi", "noi", "voi", "goi",
        "kei", "ku'o", "vau", "boi",
        "le'i", "lo'i", "la'i",
        # 2-letter
        "le", "lo", "la", "li",
        "nu", "ka", "ni", "du'u", "si'o",
        "pu", "ba", "ca", "za", "ze", "zo",
        "fa", "fe", "fi", "fo", "fu",
        "se", "te", "ve", "xe",
        "na", "ja", "je", "jo", "ju",
        "gi", "go", "ga", "ge", "gu",
        "cu", "be", "ne", "pe",
        "ke", "ki", "ko", "ku",
        "mi", "do", "ti", "ta", "tu",
        "ma", "mo", "xu",
        "zo", "lu", "li'u",
        # 1-letter
        "i", "a", "e", "o", "u",
    ]

    result = []
    pos = 0
    word = word.lower()

    while pos < len(word):
        matched = False

        for cmavo in common_cmavo:
            if word[pos:].startswith(cmavo):
                result.append(cmavo)
                pos += len(cmavo)
                matched = True
                break

        if not matched:
            # Try single letter if it's a vowel (could be attitudinal)
            if word[pos] in VOWELS:
                result.append(word[pos])
                pos += 1
            else:
                # Can't split cleanly
                return None

    return result if result else None
