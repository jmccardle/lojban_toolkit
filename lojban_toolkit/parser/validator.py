"""Validation for parsed Lojban sentences.

Provides grammar checking including:
- Place structure validation (correct number of arguments)
- Parse error detection and categorization
- Unknown word detection with spelling suggestions
"""

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Optional, TYPE_CHECKING

from .parse_tree import ParseNode, ParseResult, NodeType

if TYPE_CHECKING:
    from ..dictionary import DictionaryIndex


class IssueSeverity(Enum):
    """Severity level for validation issues."""
    ERROR = auto()      # Definite problem (parse failure, invalid word)
    WARNING = auto()    # Likely problem (excess arguments, missing args)
    INFO = auto()       # Informational (suggestions, alternatives)


@dataclass
class ValidationIssue:
    """A validation issue found in parsed text."""
    severity: IssueSeverity
    message: str
    position: Optional[int] = None  # Character position in original text
    word: Optional[str] = None      # The problematic word
    suggestion: Optional[str] = None  # Suggested fix


@dataclass
class PlaceValidationResult:
    """Result of validating place structure for a bridi."""
    selbri_word: str
    expected_places: int
    actual_sumti: int
    filled_roles: list[str]  # e.g., ["x1", "x2"]
    issues: list[ValidationIssue] = field(default_factory=list)


def validate_place_structure(
    tree: ParseNode,
    index: "DictionaryIndex",
    warn_missing: bool = False
) -> list[ValidationIssue]:
    """Validate place structure usage in parsed text.

    Checks that selbri are used with appropriate number of arguments.

    Args:
        tree: Parsed text (typically TEXT node with BRIDI children)
        index: Dictionary index for place structure lookup
        warn_missing: If True, warn about unfilled places (default False)

    Returns:
        List of validation issues found
    """
    from ..dictionary.models import Gismu

    issues = []

    # Find all bridi in the tree
    bridi_nodes = tree.find_all(NodeType.BRIDI)

    for bridi in bridi_nodes:
        result = _validate_bridi_places(bridi, index, warn_missing)
        issues.extend(result.issues)

    return issues


def _validate_bridi_places(
    bridi: ParseNode,
    index: "DictionaryIndex",
    warn_missing: bool
) -> PlaceValidationResult:
    """Validate place structure for a single bridi."""
    from ..dictionary.models import Gismu

    # Find the selbri
    selbri = bridi.find_first(NodeType.SELBRI)
    if not selbri:
        # No selbri found - might be a fragment
        return PlaceValidationResult(
            selbri_word="",
            expected_places=0,
            actual_sumti=0,
            filled_roles=[],
            issues=[]
        )

    # Get the selbri word - handle tanru by taking the final component
    selbri_word = _extract_selbri_word(selbri)
    if not selbri_word:
        return PlaceValidationResult(
            selbri_word="",
            expected_places=0,
            actual_sumti=0,
            filled_roles=[],
            issues=[]
        )

    # Look up the selbri in dictionary
    valsi = index.lookup_lojban(selbri_word.lower())

    # Collect sumti with roles
    filled_roles = []
    for child in bridi.children:
        if child.role and child.role.startswith("x"):
            filled_roles.append(child.role)

    # Also check for sumti within the bridi structure
    sumti_nodes = bridi.find_all(NodeType.SUMTI)
    for sumti in sumti_nodes:
        if sumti.role and sumti.role.startswith("x") and sumti.role not in filled_roles:
            filled_roles.append(sumti.role)

    # Check gadri phrases that act as sumti
    gadri_nodes = bridi.find_all(NodeType.GADRI_PHRASE)
    for gadri in gadri_nodes:
        if gadri.role and gadri.role.startswith("x") and gadri.role not in filled_roles:
            filled_roles.append(gadri.role)

    # Check name phrases
    name_nodes = bridi.find_all(NodeType.NAME_PHRASE)
    for name in name_nodes:
        if name.role and name.role.startswith("x") and name.role not in filled_roles:
            filled_roles.append(name.role)

    issues = []

    # If we found the word in dictionary and it's a gismu with place structure
    if valsi and isinstance(valsi, Gismu) and valsi.place_structure:
        expected_places = max(valsi.place_structure.keys()) if valsi.place_structure else 0
        actual_sumti = len(filled_roles)

        # Check for excess arguments
        for role in filled_roles:
            role_num = int(role[1:])  # "x2" -> 2
            if role_num > expected_places:
                place_desc = _format_place_structure(valsi.place_structure)
                issues.append(ValidationIssue(
                    severity=IssueSeverity.WARNING,
                    message=f"'{selbri_word}' has {expected_places} place(s) ({place_desc}), but {role} was provided",
                    word=selbri_word,
                    suggestion=f"'{selbri_word}' only accepts x1" + (f"-x{expected_places}" if expected_places > 1 else "")
                ))

        # Optionally warn about missing required places
        if warn_missing and expected_places > 0:
            for i in range(1, expected_places + 1):
                if f"x{i}" not in filled_roles:
                    place_desc = valsi.place_structure.get(i, "")
                    if place_desc:
                        issues.append(ValidationIssue(
                            severity=IssueSeverity.INFO,
                            message=f"'{selbri_word}' x{i} not filled: {place_desc[:50]}",
                            word=selbri_word
                        ))

        return PlaceValidationResult(
            selbri_word=selbri_word,
            expected_places=expected_places,
            actual_sumti=actual_sumti,
            filled_roles=filled_roles,
            issues=issues
        )

    # Word not in dictionary or not a gismu - can't validate places
    # This is okay - lujvo and tanru don't have dictionary place structures
    return PlaceValidationResult(
        selbri_word=selbri_word,
        expected_places=0,
        actual_sumti=len(filled_roles),
        filled_roles=filled_roles,
        issues=[]
    )


def _extract_selbri_word(selbri: ParseNode) -> Optional[str]:
    """Extract the main word from a selbri node.

    For tanru, returns the final (head) word.
    For simple selbri, returns the word itself.
    """
    # Check for tanru - take the last/head component
    tanru = selbri.find_first(NodeType.TANRU)
    if tanru and tanru.children:
        # Last child of tanru is the head
        head = tanru.children[-1]
        if head.node_type == NodeType.TANRU:
            return _extract_selbri_word(head)
        return head.text.strip()

    # Simple selbri - use the text
    text = selbri.text.strip()

    # Handle SE conversion (se klama -> klama)
    parts = text.split()
    if len(parts) >= 2 and parts[0] in ("se", "te", "ve", "xe"):
        return parts[-1]

    # Single word selbri
    if parts:
        return parts[-1]

    return None


def _format_place_structure(places: dict[int, str]) -> str:
    """Format place structure for display."""
    parts = []
    for i in sorted(places.keys()):
        desc = places[i]
        # Truncate long descriptions
        if len(desc) > 30:
            desc = desc[:27] + "..."
        parts.append(f"x{i}={desc}")
    return ", ".join(parts)


def get_place_info(
    selbri_word: str,
    index: "DictionaryIndex"
) -> Optional[dict[int, str]]:
    """Get place structure information for a selbri.

    Args:
        selbri_word: The selbri word to look up
        index: Dictionary index

    Returns:
        Dict mapping place numbers to descriptions, or None if not found
    """
    from ..dictionary.models import Gismu

    valsi = index.lookup_lojban(selbri_word.lower())
    if valsi and isinstance(valsi, Gismu):
        return valsi.place_structure
    return None


def detect_parse_errors(
    text: str,
    result: ParseResult,
    index: Optional["DictionaryIndex"] = None
) -> list[ValidationIssue]:
    """Detect and categorize parse errors.

    Analyzes parse failures and successful parses for issues.

    Args:
        text: Original input text
        result: ParseResult from parsing
        index: Optional dictionary index for spelling suggestions

    Returns:
        List of validation issues found
    """
    issues = []

    if not result.success:
        # Parse failed - categorize the error
        issues.extend(_categorize_parse_failure(text, result))
    else:
        # Parse succeeded - check for unknown words
        if index is not None and result.tree:
            issues.extend(_detect_unknown_words(result.tree, index))

    return issues


def _categorize_parse_failure(text: str, result: ParseResult) -> list[ValidationIssue]:
    """Categorize a parse failure into specific error types."""
    issues = []

    for error_msg in result.errors:
        error_lower = error_msg.lower()

        # Check for common patterns in error messages
        if "kei" in error_lower:
            issues.append(ValidationIssue(
                severity=IssueSeverity.ERROR,
                message="Possible missing 'kei' terminator after nu/ka abstraction",
                suggestion="Add 'kei' to close the abstraction clause"
            ))
        elif "ku" in error_lower:
            issues.append(ValidationIssue(
                severity=IssueSeverity.ERROR,
                message="Possible missing 'ku' terminator after gadri phrase",
                suggestion="Add 'ku' to close the description (lo...ku, le...ku)"
            ))
        elif "vau" in error_lower:
            issues.append(ValidationIssue(
                severity=IssueSeverity.ERROR,
                message="Possible missing 'vau' terminator",
                suggestion="Add 'vau' to close the bridi"
            ))
        else:
            # Generic parse error
            issues.append(ValidationIssue(
                severity=IssueSeverity.ERROR,
                message=f"Parse error: {error_msg[:100]}"
            ))

    # If no specific errors identified, add generic one
    if not issues:
        issues.append(ValidationIssue(
            severity=IssueSeverity.ERROR,
            message="Failed to parse text - check for invalid words or grammar"
        ))

    return issues


def _detect_unknown_words(
    tree: ParseNode,
    index: "DictionaryIndex"
) -> list[ValidationIssue]:
    """Detect words in parsed tree that aren't in the dictionary.

    Args:
        tree: Parsed tree
        index: Dictionary index for lookups

    Returns:
        List of issues for unknown words
    """
    from ..morphology import find_similar_words, classify_word, WordClass

    issues = []
    seen_words = set()

    # Collect all text from terminal nodes
    def collect_words(node: ParseNode):
        # Skip certain node types that don't contain dictionary words
        if node.node_type in (NodeType.TERMINATOR, NodeType.CMEVLA):
            return

        # If this is a leaf node with text, check the word
        if not node.children and node.text:
            words = node.text.lower().split()
            for word in words:
                # Clean the word
                word = word.strip(".,!?")
                if not word or word in seen_words:
                    continue
                seen_words.add(word)

                # Skip cmavo-like short words (they're structural)
                classification = classify_word(word)
                if classification.word_class == WordClass.CMAVO:
                    continue

                # Skip names (cmevla)
                if classification.word_class == WordClass.CMEVLA:
                    continue

                # Check if word is in dictionary
                valsi = index.lookup_lojban(word)
                if valsi is None:
                    # Not in dictionary - might be unknown
                    # Check if it looks like valid Lojban
                    if classification.word_class == WordClass.INVALID:
                        issues.append(ValidationIssue(
                            severity=IssueSeverity.ERROR,
                            message=f"'{word}' is not valid Lojban morphology",
                            word=word
                        ))
                    elif classification.word_class in (WordClass.GISMU, WordClass.LUJVO, WordClass.FUHIVLA):
                        # Looks like a content word but not in dictionary
                        suggestions = find_similar_words(word, index, max_distance=2, limit=3)
                        if suggestions:
                            suggestion_str = ", ".join(s.word for s in suggestions)
                            issues.append(ValidationIssue(
                                severity=IssueSeverity.WARNING,
                                message=f"'{word}' not found in dictionary",
                                word=word,
                                suggestion=f"Did you mean: {suggestion_str}?"
                            ))
                        else:
                            issues.append(ValidationIssue(
                                severity=IssueSeverity.WARNING,
                                message=f"'{word}' not found in dictionary (may be valid lujvo)",
                                word=word
                            ))

        # Recurse into children
        for child in node.children:
            collect_words(child)

    collect_words(tree)
    return issues


def detect_unknown_words(
    text: str,
    index: "DictionaryIndex"
) -> list[ValidationIssue]:
    """Pre-parse check for unknown words in text.

    Useful for checking words before attempting to parse.

    Args:
        text: Input text
        index: Dictionary index

    Returns:
        List of issues for unknown/invalid words
    """
    from ..morphology import split_words, find_similar_words, classify_word, WordClass

    issues = []
    words = split_words(text)

    for word in words:
        # Skip periods and sentence separators
        if word in (".i", ".I") or not word.strip("."):
            continue

        classification = classify_word(word)

        # Skip cmavo
        if classification.word_class == WordClass.CMAVO:
            continue

        # Skip names
        if classification.word_class == WordClass.CMEVLA:
            continue

        # Check invalid morphology
        if classification.word_class == WordClass.INVALID:
            issues.append(ValidationIssue(
                severity=IssueSeverity.ERROR,
                message=f"'{word}' is not valid Lojban morphology",
                word=word
            ))
            continue

        # Check if content word is in dictionary
        valsi = index.lookup_lojban(word)
        if valsi is None:
            suggestions = find_similar_words(word, index, max_distance=2, limit=3)
            if suggestions:
                suggestion_str = ", ".join(s.word for s in suggestions)
                issues.append(ValidationIssue(
                    severity=IssueSeverity.WARNING,
                    message=f"'{word}' not found in dictionary",
                    word=word,
                    suggestion=f"Did you mean: {suggestion_str}?"
                ))

    return issues


def validate_all(
    text: str,
    result: ParseResult,
    index: "DictionaryIndex",
    warn_missing_places: bool = False
) -> list[ValidationIssue]:
    """Run all validation checks on parsed text.

    Combines parse error detection, unknown word detection, and place
    structure validation.

    Args:
        text: Original input text
        result: ParseResult from parsing
        index: Dictionary index
        warn_missing_places: Whether to warn about unfilled place structures

    Returns:
        Combined list of all validation issues, sorted by severity
    """
    issues = []

    # Check for parse errors
    issues.extend(detect_parse_errors(text, result, index))

    # If parse succeeded, validate structure
    if result.success and result.tree:
        issues.extend(validate_place_structure(result.tree, index, warn_missing_places))

    # Sort by severity (ERROR first, then WARNING, then INFO)
    issues.sort(key=lambda i: i.severity.value)

    return issues
