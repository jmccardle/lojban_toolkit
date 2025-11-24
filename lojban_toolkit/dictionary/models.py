"""Data models for Lojban vocabulary items."""

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Optional


class WordType(Enum):
    """Classification of Lojban word types."""
    GISMU = auto()      # Root words (5 letters: CVCCV or CCVCV)
    CMAVO = auto()      # Structure words (grammatical particles)
    LUJVO = auto()      # Compound words built from rafsi
    FUHIVLA = auto()    # Loanwords
    CMEVLA = auto()     # Names (end in consonant)
    UNKNOWN = auto()


@dataclass
class Rafsi:
    """A rafsi (affix) used in lujvo construction."""
    rafsi: str              # The rafsi form (3-4 letters)
    source: str             # The gismu or cmavo it derives from

    def __hash__(self):
        return hash(self.rafsi)

    def __eq__(self, other):
        if isinstance(other, Rafsi):
            return self.rafsi == other.rafsi
        return False


@dataclass
class Valsi:
    """Base class for any Lojban word (valsi)."""
    word: str                           # The word itself
    word_type: WordType                 # Classification
    definition: str                     # English definition
    glosswords: list[str] = field(default_factory=list)  # Short English equivalents
    keywords: list[str] = field(default_factory=list)    # Searchable English terms
    notes: Optional[str] = None         # Additional notes/cross-references
    selmaho: Optional[str] = None       # Grammar class (for cmavo)

    def __hash__(self):
        return hash(self.word)

    def __eq__(self, other):
        if isinstance(other, Valsi):
            return self.word == other.word
        return False


@dataclass
class Gismu(Valsi):
    """A gismu (root word) with place structure."""
    rafsi_forms: list[str] = field(default_factory=list)  # Associated rafsi
    place_structure: dict[int, str] = field(default_factory=dict)  # x1, x2, etc.
    etymology: Optional[str] = None     # Source languages hint

    def __post_init__(self):
        self.word_type = WordType.GISMU


@dataclass
class Cmavo(Valsi):
    """A cmavo (structure word/grammatical particle)."""
    compound_forms: list[str] = field(default_factory=list)  # e.g., a'a -> a'acu'i, a'anai

    def __post_init__(self):
        self.word_type = WordType.CMAVO


@dataclass
class Lujvo(Valsi):
    """A lujvo (compound word)."""
    components: list[str] = field(default_factory=list)  # Rafsi chain
    tanru: Optional[str] = None  # The tanru it compresses

    def __post_init__(self):
        self.word_type = WordType.LUJVO


@dataclass
class PlaceStructure:
    """Represents the place structure (sumti slots) of a selbri."""
    places: dict[int, str]  # x1 -> description, x2 -> description, etc.

    @classmethod
    def from_definition(cls, definition: str) -> "PlaceStructure":
        """Parse place structure from a definition string like
        'x1 is a dog of breed x2'."""
        import re
        places = {}
        # Match patterns like "x1 is...", "x2 from...", etc.
        pattern = r'\$?x_?(\d)\$?\s+(?:is\s+)?([^x$]+?)(?=\s*[\$x]_?\d|$)'
        for match in re.finditer(pattern, definition, re.IGNORECASE):
            place_num = int(match.group(1))
            place_desc = match.group(2).strip().rstrip(',;.')
            places[place_num] = place_desc
        return cls(places=places)

    def __str__(self) -> str:
        return "; ".join(f"x{k}: {v}" for k, v in sorted(self.places.items()))
