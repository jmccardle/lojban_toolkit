"""Lojban word classifier - determine the type of any Lojban word.

Based on the morphology rules from The Complete Lojban Language (CLL).
"""

import re
from enum import Enum, auto
from dataclasses import dataclass
from typing import Optional


class WordClass(Enum):
    """Classification of Lojban words."""
    GISMU = auto()          # Root word: CVCCV or CCVCV
    CMAVO = auto()           # Structure word (particle)
    LUJVO = auto()           # Compound word from rafsi
    FUHIVLA = auto()         # Loanword (stage 3 or 4)
    CMEVLA = auto()          # Name (ends in consonant)
    CMAVO_COMPOUND = auto()  # Compound cmavo (e.g., pu'o)
    INVALID = auto()         # Not a valid Lojban word


@dataclass
class ClassificationResult:
    """Result of word classification."""
    word: str
    word_class: WordClass
    confidence: float  # 0.0 to 1.0
    details: Optional[str] = None


# Lojban phoneme sets
VOWELS = set("aeiou")
CONSONANTS = set("bcdfgjklmnprstvxz")
APOSTROPHE = "'"

# Valid consonant pairs (initial)
VALID_INITIAL_PAIRS = {
    "bl", "br", "cf", "ck", "cl", "cm", "cn", "cp", "cr", "ct",
    "dj", "dr", "dz", "fl", "fr", "gl", "gr", "jb", "jd", "jg",
    "jm", "jv", "kl", "kr", "ml", "mr", "pl", "pr", "sf", "sk",
    "sl", "sm", "sn", "sp", "sr", "st", "tc", "tr", "ts", "vl",
    "vr", "xl", "xr", "zb", "zd", "zg", "zm", "zv",
}

# Valid consonant pairs (medial - between vowels)
VALID_MEDIAL_PAIRS = VALID_INITIAL_PAIRS | {
    "bd", "bg", "bj", "bm", "bn", "bv", "bz",
    "db", "dg", "dl", "dm", "dn", "dv",
    "fc", "fk", "fm", "fn", "fp", "fs", "ft", "fx",
    "gb", "gd", "gj", "gm", "gn", "gv", "gz",
    "jn", "jl",
    "kb", "kc", "kd", "kf", "kg", "kj", "km", "kn", "kp", "ks", "kt", "kv", "kx",
    "lb", "lc", "ld", "lf", "lg", "lj", "lk", "lm", "ln", "lp", "lr", "ls", "lt", "lv", "lx", "lz",
    "mb", "mc", "md", "mf", "mg", "mj", "mk", "mn", "mp", "ms", "mt", "mv", "mx", "mz",
    "nb", "nc", "nd", "nf", "ng", "nj", "nk", "nl", "nm", "np", "nr", "ns", "nt", "nv", "nx", "nz",
    "pc", "pf", "pk", "pm", "pn", "ps", "pt", "px",
    "rb", "rc", "rd", "rf", "rg", "rj", "rk", "rl", "rm", "rn", "rp", "rs", "rt", "rv", "rx", "rz",
    "sb", "sc", "sd", "sg", "sj", "sv", "sx",
    "tb", "tc", "td", "tf", "tg", "tj", "tk", "tm", "tn", "tp", "tv", "tx",
    "vb", "vd", "vg", "vj", "vm", "vn", "vz",
    "xb", "xc", "xd", "xf", "xg", "xj", "xk", "xm", "xn", "xp", "xs", "xt", "xv",
    "zl", "zn", "zr",
}


def classify_word(word: str) -> ClassificationResult:
    """Classify a Lojban word into its morphological category."""
    word = word.lower().strip()

    # Remove leading/trailing periods (used for pauses)
    word = word.strip(".")

    if not word:
        return ClassificationResult(word, WordClass.INVALID, 0.0, "Empty word")

    # Check for invalid characters
    valid_chars = VOWELS | CONSONANTS | {APOSTROPHE, "y"}
    if not all(c in valid_chars for c in word):
        return ClassificationResult(word, WordClass.INVALID, 0.0, "Invalid characters")

    # Check if it's a cmevla (name) - ends in consonant
    if word[-1] in CONSONANTS:
        if _is_valid_cmevla(word):
            return ClassificationResult(word, WordClass.CMEVLA, 0.95, "Ends in consonant")
        return ClassificationResult(word, WordClass.INVALID, 0.0, "Invalid cmevla structure")

    # Check if it's a gismu (5 letters, CVCCV or CCVCV)
    if len(word) == 5:
        if _is_gismu_shape(word):
            return ClassificationResult(word, WordClass.GISMU, 1.0, "5-letter root word")

    # Check if it's a cmavo (short structure word)
    if _is_cmavo_shape(word):
        return ClassificationResult(word, WordClass.CMAVO, 0.95, "Structure word")

    # Check for cmavo compound
    if _is_cmavo_compound(word):
        return ClassificationResult(word, WordClass.CMAVO_COMPOUND, 0.9, "Compound cmavo")

    # Check if it's a lujvo (compound from rafsi)
    if _is_lujvo_shape(word):
        return ClassificationResult(word, WordClass.LUJVO, 0.85, "Compound word")

    # Check if it's a fu'ivla (loanword)
    if _is_fuhivla_shape(word):
        return ClassificationResult(word, WordClass.FUHIVLA, 0.8, "Loanword")

    # Could be a malformed lujvo or fu'ivla
    if len(word) > 5 and word[-1] in VOWELS:
        return ClassificationResult(word, WordClass.LUJVO, 0.5, "Possible lujvo (uncertain)")

    return ClassificationResult(word, WordClass.INVALID, 0.0, "Unknown structure")


def _is_gismu_shape(word: str) -> bool:
    """Check if word has valid gismu shape: CVCCV or CCVCV."""
    if len(word) != 5:
        return False

    # CVCCV pattern
    if (word[0] in CONSONANTS and word[1] in VOWELS and
        word[2] in CONSONANTS and word[3] in CONSONANTS and word[4] in VOWELS):
        # Check consonant cluster validity
        pair = word[2:4]
        if pair in VALID_MEDIAL_PAIRS or pair[0] == pair[1]:
            return True

    # CCVCV pattern
    if (word[0] in CONSONANTS and word[1] in CONSONANTS and
        word[2] in VOWELS and word[3] in CONSONANTS and word[4] in VOWELS):
        # Check initial pair validity
        pair = word[0:2]
        if pair in VALID_INITIAL_PAIRS:
            return True

    return False


def _is_cmavo_shape(word: str) -> bool:
    """Check if word has valid cmavo shape.

    Valid shapes: V, VV, CV, CVV, CV'V, V'V
    Where V = vowel, C = consonant
    """
    # Single vowel
    if len(word) == 1 and word in VOWELS:
        return True

    # Two letters
    if len(word) == 2:
        # VV (diphthong)
        if word[0] in VOWELS and word[1] in VOWELS:
            return True
        # CV
        if word[0] in CONSONANTS and word[1] in VOWELS:
            return True

    # Three letters
    if len(word) == 3:
        # CVV
        if word[0] in CONSONANTS and word[1] in VOWELS and word[2] in VOWELS:
            return True
        # V'V
        if word[0] in VOWELS and word[1] == APOSTROPHE and word[2] in VOWELS:
            return True

    # Four letters: CV'V
    if len(word) == 4:
        if (word[0] in CONSONANTS and word[1] in VOWELS and
            word[2] == APOSTROPHE and word[3] in VOWELS):
            return True

    return False


def _is_cmavo_compound(word: str) -> bool:
    """Check if word is a compound of cmavo (like na'e, pu'o)."""
    # Compounds are typically 3-5 characters with apostrophe
    if APOSTROPHE not in word:
        return False
    if len(word) < 3 or len(word) > 6:
        return False

    # Must end in vowel
    if word[-1] not in VOWELS:
        return False

    # Split on apostrophe and check parts
    parts = word.split(APOSTROPHE)
    if len(parts) != 2:
        return False

    # Each part should look cmavo-ish
    for part in parts:
        if not part:
            return False
        if not (part[-1] in VOWELS or (len(part) == 1 and part in CONSONANTS)):
            # Exception for final part
            if part != parts[-1]:
                return False

    return True


def _is_lujvo_shape(word: str) -> bool:
    """Check if word could be a valid lujvo (compound word).

    Lujvo are built from rafsi (3-4 letter affixes) joined with 'y' or directly.
    They must end in a vowel and be at least 6 letters.
    """
    if len(word) < 6:
        return False
    if word[-1] not in VOWELS:
        return False

    # Should contain valid consonant clusters
    # and possibly 'y' as a hyphen
    # This is a simplified check
    consonant_count = sum(1 for c in word if c in CONSONANTS)
    vowel_count = sum(1 for c in word if c in VOWELS or c == 'y')

    # Rough heuristic: lujvo have reasonable C/V ratio
    if consonant_count < 2 or vowel_count < 2:
        return False

    return True


def _is_fuhivla_shape(word: str) -> bool:
    """Check if word could be a fu'ivla (loanword).

    Stage 3 fu'ivla have a slinku'i (hyphen pattern) after a CVC or CCV rafsi.
    Stage 4 fu'ivla have more complex patterns.
    """
    if len(word) < 5:
        return False
    if word[-1] not in VOWELS:
        return False

    # Check for initial consonant cluster (common in fu'ivla)
    if len(word) > 2 and word[0] in CONSONANTS and word[1] in CONSONANTS:
        pair = word[0:2]
        if pair not in VALID_INITIAL_PAIRS:
            return False  # Invalid initial cluster

    return True


def _is_valid_cmevla(word: str) -> bool:
    """Check if word is a valid cmevla (name)."""
    if not word:
        return False
    if word[-1] not in CONSONANTS:
        return False

    # Names must have at least one vowel
    if not any(c in VOWELS for c in word):
        return False

    # Check for la/lai/doi at start (would conflict with articles)
    if word.startswith(("la", "lai", "doi")):
        # This is actually allowed but typically avoided
        pass

    return True


def is_valid_lojban(word: str) -> bool:
    """Quick check if a word is valid Lojban."""
    result = classify_word(word)
    return result.word_class != WordClass.INVALID
