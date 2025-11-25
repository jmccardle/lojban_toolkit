"""Parser module - Lojban sentence parsing.

This module provides full PEG grammar parsing via camxes-py with a clean
ParseNode output format.

Usage:
    from lojban_toolkit.parser import parse
    result = parse("mi klama lo zarci")

    if result.success:
        print(result.tree)  # ParseNode tree
        for bridi in result.tree.children:
            print(f"Sentence: {bridi.text}")
            for child in bridi.children:
                print(f"  {child.role or child.node_type.name}: {child.text}")

    # With dictionary integration for word definitions
    from lojban_toolkit.dictionary import DictionaryIndex
    index = DictionaryIndex().load_all()
    result = parse("mi klama", index=index)
    selbri = result.tree.find_first(NodeType.SELBRI)
    print(selbri.word_info)  # {'definition': '...', 'gloss': [...]}
"""

from .parse_tree import (
    ParseNode,
    ParseResult,
    NodeType,
)
from .transform import (
    parse,
    is_available,
    CamxesTransformer,
)
from .validator import (
    ValidationIssue,
    IssueSeverity,
    PlaceValidationResult,
    validate_place_structure,
    get_place_info,
    detect_parse_errors,
    detect_unknown_words,
    validate_all,
)

__all__ = [
    "ParseNode",
    "ParseResult",
    "NodeType",
    "parse",
    "is_available",
    "CamxesTransformer",
    "ValidationIssue",
    "IssueSeverity",
    "PlaceValidationResult",
    "validate_place_structure",
    "get_place_info",
    "detect_parse_errors",
    "detect_unknown_words",
    "validate_all",
]
