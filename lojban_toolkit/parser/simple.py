"""Simplified Lojban parser for common sentence patterns.

This is a pragmatic parser that handles the most common Lojban structures
without the full complexity of the official PEG grammar. Designed for
learning and basic analysis, not complete coverage.

Handles:
- Basic bridi: [sumti]* selbri [sumti]*
- Gadri phrases: lo/le/la + selbri
- Simple tanru: selbri selbri (2-word compounds)
- Abstractors: nu/ka/ni + bridi
- Basic tenses: pu/ca/ba
- Terminators: ku, kei, vau
"""

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Optional, Union

from ..morphology import split_words, classify_word, WordClass
from ..dictionary import DictionaryIndex


class NodeType(Enum):
    """Types of parse tree nodes."""
    TEXT = auto()           # Root node
    BRIDI = auto()          # A complete sentence
    SELBRI = auto()         # Predicate (verb/relation)
    SUMTI = auto()          # Argument (noun phrase)
    TANRU = auto()          # Compound selbri
    GADRI_PHRASE = auto()   # lo/le + selbri
    NAME_PHRASE = auto()    # la + cmevla (proper name)
    CMEVLA = auto()         # Name word (ends in consonant)
    ABSTRACTION = auto()    # nu/ka/ni + bridi
    TENSE = auto()          # Tense marker
    CMAVO = auto()          # Structure word
    TERMINATOR = auto()     # Elidable terminator


@dataclass
class ParseNode:
    """A node in the parse tree."""
    node_type: NodeType
    text: str
    children: list["ParseNode"] = field(default_factory=list)
    role: Optional[str] = None  # x1, x2, etc. for sumti
    word_info: Optional[dict] = None

    def __repr__(self):
        if self.children:
            child_repr = ", ".join(repr(c) for c in self.children)
            return f"{self.node_type.name}({self.text!r}, [{child_repr}])"
        return f"{self.node_type.name}({self.text!r})"

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        result = {
            "type": self.node_type.name.lower(),
            "text": self.text,
        }
        if self.role:
            result["role"] = self.role
        if self.children:
            result["children"] = [c.to_dict() for c in self.children]
        if self.word_info:
            result["info"] = self.word_info
        return result


@dataclass
class ParseResult:
    """Result of parsing."""
    success: bool
    tree: Optional[ParseNode]
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class SimpleLojbanParser:
    """A simplified parser for common Lojban patterns."""

    # Gadri (articles/descriptors)
    GADRI = {"lo", "le", "la", "lo'e", "le'e", "la'e", "lo'i", "le'i", "la'i"}

    # Name gadri (take cmevla, not selbri)
    NAME_GADRI = {"la", "la'i", "la'e"}

    # Abstractors
    ABSTRACTORS = {"nu", "ka", "ni", "du'u", "si'o", "su'u", "li'i", "jei", "za'i", "mu'e", "pu'u"}

    # Tense markers
    TENSES = {"pu", "ca", "ba", "za", "ze", "zi"}

    # Terminators
    TERMINATORS = {"ku", "kei", "vau", "ku'o", "ge'u", "be'o", "fe'u"}

    # Sentence separators
    SEPARATORS = {".i", "i"}

    # SE conversion
    SE = {"se", "te", "ve", "xe"}

    # Pronouns
    PRONOUNS = {"mi", "do", "ti", "ta", "tu", "ko'a", "ko'e", "ko'i", "ko'o", "ko'u",
                "ri", "ra", "ru", "zo'e", "da", "de", "di", "ko", "ma"}

    def __init__(self, index: Optional[DictionaryIndex] = None):
        self.index = index

    def parse(self, text: str) -> ParseResult:
        """Parse Lojban text into a tree structure."""
        words = split_words(text)

        if not words:
            return ParseResult(False, None, ["Empty input"])

        try:
            tree, remaining = self._parse_text(words)
            if remaining:
                return ParseResult(
                    True, tree,
                    warnings=[f"Unparsed words remaining: {' '.join(remaining)}"]
                )
            return ParseResult(True, tree)
        except Exception as e:
            return ParseResult(False, None, [str(e)])

    def _parse_text(self, words: list[str]) -> tuple[ParseNode, list[str]]:
        """Parse a complete text (possibly multiple sentences)."""
        sentences = []
        remaining = words[:]

        while remaining:
            # Skip sentence separators
            if remaining[0] in self.SEPARATORS:
                remaining = remaining[1:]
                continue

            # Parse a sentence
            bridi, remaining = self._parse_bridi(remaining)
            if bridi:
                sentences.append(bridi)
            else:
                break

        text = " ".join(words[:len(words) - len(remaining)])
        return ParseNode(NodeType.TEXT, text, sentences), remaining

    def _parse_bridi(self, words: list[str]) -> tuple[Optional[ParseNode], list[str]]:
        """Parse a bridi (sentence): [sumti]* selbri [sumti]*"""
        if not words:
            return None, words

        original = words[:]
        remaining = words[:]
        pre_sumti = []
        post_sumti = []
        selbri = None
        sumti_position = 1  # x1, x2, etc.

        # Parse pre-selbri sumti (x1, x2 with fa/fe/fi/fo/fu)
        while remaining:
            word = remaining[0]

            # Check for sentence boundary
            if word in self.SEPARATORS:
                break

            # Try to parse a sumti
            sumti, remaining = self._parse_sumti(remaining)
            if sumti:
                sumti.role = f"x{sumti_position}"
                sumti_position += 1
                pre_sumti.append(sumti)
                continue

            # Try to parse selbri
            selbri, remaining = self._parse_selbri(remaining)
            if selbri:
                break

            # Skip unknown word
            remaining = remaining[1:]

        if not selbri:
            # No selbri found - might be a fragment
            if pre_sumti:
                text = " ".join(original[:len(original) - len(remaining)])
                return ParseNode(NodeType.BRIDI, text, pre_sumti), remaining
            return None, original

        # Parse post-selbri sumti (x2, x3, etc.)
        while remaining:
            word = remaining[0]

            # Check for sentence boundary
            if word in self.SEPARATORS:
                break

            # Skip terminators
            if word in self.TERMINATORS:
                remaining = remaining[1:]
                continue

            # Try to parse a sumti
            sumti, remaining = self._parse_sumti(remaining)
            if sumti:
                sumti.role = f"x{sumti_position}"
                sumti_position += 1
                post_sumti.append(sumti)
            else:
                break

        text = " ".join(original[:len(original) - len(remaining)])
        children = pre_sumti + [selbri] + post_sumti
        return ParseNode(NodeType.BRIDI, text, children), remaining

    def _parse_sumti(self, words: list[str]) -> tuple[Optional[ParseNode], list[str]]:
        """Parse a sumti (argument/noun phrase)."""
        if not words:
            return None, words

        word = words[0]

        # Pronoun
        if word in self.PRONOUNS:
            node = ParseNode(NodeType.SUMTI, word)
            node.word_info = {"type": "pronoun"}
            return node, words[1:]

        # Gadri phrase: lo/le/la + selbri
        if word in self.GADRI:
            return self._parse_gadri_phrase(words)

        # Abstraction: nu/ka + bridi
        if word in self.ABSTRACTORS:
            return self._parse_abstraction(words)

        return None, words

    def _is_cmevla(self, word: str) -> bool:
        """Check if a word is a cmevla (name word ending in consonant).

        Handles pause-dot notation like .bab. or .meris.
        """
        if not word:
            return False
        # Strip pause dots
        stripped = word.strip(".")
        if not stripped:
            return False
        # Cmevla end in a consonant
        vowels = set("aeiouAEIOU")
        return stripped[-1].lower() not in vowels and stripped[-1].isalpha()

    def _parse_gadri_phrase(self, words: list[str]) -> tuple[Optional[ParseNode], list[str]]:
        """Parse gadri + selbri [+ ku] or la + cmevla."""
        if not words or words[0] not in self.GADRI:
            return None, words

        gadri = words[0]
        remaining = words[1:]
        children = [ParseNode(NodeType.CMAVO, gadri, word_info={"type": "gadri"})]

        # Handle name gadri (la + cmevla)
        if gadri in self.NAME_GADRI and remaining:
            # Check if next word is a cmevla (name ending in consonant)
            if self._is_cmevla(remaining[0]):
                name = remaining[0]
                remaining = remaining[1:]
                children.append(ParseNode(NodeType.CMEVLA, name, word_info={"type": "name"}))

                # Check for ku terminator
                if remaining and remaining[0] == "ku":
                    children.append(ParseNode(NodeType.TERMINATOR, "ku"))
                    remaining = remaining[1:]

                text = " ".join(words[:len(words) - len(remaining)])
                return ParseNode(NodeType.NAME_PHRASE, text, children), remaining

        # Otherwise parse as selbri (lo/le + brivla)
        if remaining:
            selbri, remaining = self._parse_selbri(remaining)
            if selbri:
                children.append(selbri)

        # Check for ku terminator
        if remaining and remaining[0] == "ku":
            children.append(ParseNode(NodeType.TERMINATOR, "ku"))
            remaining = remaining[1:]

        text = " ".join(words[:len(words) - len(remaining)])
        return ParseNode(NodeType.GADRI_PHRASE, text, children), remaining

    def _parse_abstraction(self, words: list[str]) -> tuple[Optional[ParseNode], list[str]]:
        """Parse abstraction: nu/ka + bridi [+ kei]."""
        if not words or words[0] not in self.ABSTRACTORS:
            return None, words

        abstractor = words[0]
        remaining = words[1:]
        children = [ParseNode(NodeType.CMAVO, abstractor, word_info={"type": "abstractor"})]

        # Parse the inner bridi
        if remaining:
            bridi, remaining = self._parse_bridi(remaining)
            if bridi:
                children.append(bridi)

        # Check for kei terminator
        if remaining and remaining[0] == "kei":
            children.append(ParseNode(NodeType.TERMINATOR, "kei"))
            remaining = remaining[1:]

        text = " ".join(words[:len(words) - len(remaining)])
        return ParseNode(NodeType.ABSTRACTION, text, children), remaining

    def _parse_selbri(self, words: list[str]) -> tuple[Optional[ParseNode], list[str]]:
        """Parse a selbri (predicate)."""
        if not words:
            return None, words

        word = words[0]
        remaining = words[1:]

        # Check for tense marker
        tense = None
        if word in self.TENSES:
            tense = ParseNode(NodeType.TENSE, word)
            if remaining:
                word = remaining[0]
                remaining = remaining[1:]
            else:
                return None, words

        # Check for SE conversion
        se = None
        if word in self.SE:
            se = ParseNode(NodeType.CMAVO, word, word_info={"type": "se"})
            if remaining:
                word = remaining[0]
                remaining = remaining[1:]
            else:
                return None, words

        # Check if word is a brivla (gismu, lujvo, or fu'ivla)
        classification = classify_word(word)
        if classification.word_class not in (WordClass.GISMU, WordClass.LUJVO, WordClass.FUHIVLA):
            return None, words

        # Build selbri node
        selbri_words = [word]
        children = []
        if tense:
            children.append(tense)
        if se:
            children.append(se)

        # Check for tanru (compound selbri) - simplified: just 2-word tanru
        if remaining:
            next_classification = classify_word(remaining[0])
            if next_classification.word_class in (WordClass.GISMU, WordClass.LUJVO, WordClass.FUHIVLA):
                # It's a tanru
                selbri_words.append(remaining[0])
                remaining = remaining[1:]

        text = " ".join(selbri_words)

        # Add word info if we have a dictionary
        word_info = None
        if self.index:
            valsi = self.index.lookup_lojban(word)
            if valsi:
                word_info = {
                    "definition": valsi.definition[:100],
                    "gloss": valsi.glosswords[:3] if valsi.glosswords else []
                }

        node = ParseNode(
            NodeType.TANRU if len(selbri_words) > 1 else NodeType.SELBRI,
            text,
            children,
            word_info=word_info
        )
        return node, remaining


def parse(text: str, index: Optional[DictionaryIndex] = None) -> ParseResult:
    """Convenience function to parse Lojban text."""
    parser = SimpleLojbanParser(index)
    return parser.parse(text)
