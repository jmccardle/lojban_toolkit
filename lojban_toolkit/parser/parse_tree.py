"""Parse tree data structures for Lojban sentences.

Defines the output format for parsed Lojban text. These structures are
populated by transforming camxes-py output.

Node Types:
- TEXT: Root node containing one or more sentences
- BRIDI: A complete sentence (predication)
- SELBRI: Predicate (verb/relation)
- SUMTI: Argument (noun phrase)
- TANRU: Compound selbri (modifier + head)
- GADRI_PHRASE: Article phrase (lo/le + selbri)
- NAME_PHRASE: Name phrase (la + cmevla)
- CMEVLA: Name word
- ABSTRACTION: Abstraction (nu/ka/etc. + bridi)
- CONNECTIVE: Logical connective (.e, .a, je, ja)
- RELATIVE_CLAUSE: Relative clause (poi/noi + bridi)
- QUANTIFIER: Quantifier (ro, su'o, numbers)
- TENSE: Tense marker (pu/ca/ba)
- NEGATION: Negation (na)
- TERMINATOR: Elidable terminator (ku, kei, vau)
- CMAVO: Structure word (catch-all)
- INDICATOR: Attitudinal indicator (UI like .ui, .ei, e'a + CAI like pei, sai)
"""

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Optional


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
    CONNECTIVE = auto()     # Logical connective
    RELATIVE_CLAUSE = auto()  # poi/noi + bridi
    QUANTIFIER = auto()     # ro, su'o, numbers
    TENSE = auto()          # Tense marker
    NEGATION = auto()       # na negation
    TERMINATOR = auto()     # Elidable terminator
    CMAVO = auto()          # Structure word
    INDICATOR = auto()      # Attitudinal indicator (UI/CAI)


@dataclass
class ParseNode:
    """A node in the parse tree."""
    node_type: NodeType
    text: str
    children: list["ParseNode"] = field(default_factory=list)
    role: Optional[str] = None  # x1, x2, etc. for sumti
    word_info: Optional[dict] = None  # Dictionary info if available
    selmaho: Optional[str] = None  # Grammar class for cmavo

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
        if self.selmaho:
            result["selmaho"] = self.selmaho
        if self.children:
            result["children"] = [c.to_dict() for c in self.children]
        if self.word_info:
            result["info"] = self.word_info
        return result

    def find_all(self, node_type: NodeType) -> list["ParseNode"]:
        """Find all descendant nodes of a given type."""
        results = []
        if self.node_type == node_type:
            results.append(self)
        for child in self.children:
            results.extend(child.find_all(node_type))
        return results

    def find_first(self, node_type: NodeType) -> Optional["ParseNode"]:
        """Find first descendant node of a given type."""
        if self.node_type == node_type:
            return self
        for child in self.children:
            found = child.find_first(node_type)
            if found:
                return found
        return None


@dataclass
class ParseResult:
    """Result of parsing."""
    success: bool
    tree: Optional[ParseNode]
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    raw: Optional[list] = None  # Original camxes output if needed
