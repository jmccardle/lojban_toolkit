"""Transform camxes-py output to ParseNode trees.

Converts the deeply nested list structure from camxes-py into a cleaner
ParseNode tree with proper node types and role assignments.

Usage:
    from lojban_toolkit.parser import parse
    result = parse("mi klama lo zarci")
    print(result.tree)  # ParseNode tree
    print(result.raw)   # Original camxes output
"""

from typing import Optional
import camxes_py

from .parse_tree import ParseNode, ParseResult, NodeType
from ..dictionary import DictionaryIndex


class CamxesTransformer:
    """Transforms camxes-py output to ParseNode trees."""

    # Selmaho (grammar classes) mapped to node types
    SELMAHO_MAP = {
        # Gadri (articles)
        "LE": NodeType.GADRI_PHRASE,
        "LA": NodeType.NAME_PHRASE,
        # Pronouns
        "KOhA": NodeType.SUMTI,
        # Abstractors
        "NU": NodeType.ABSTRACTION,
        # Connectives
        "A": NodeType.CONNECTIVE,
        "JA": NodeType.CONNECTIVE,
        "GIhA": NodeType.CONNECTIVE,
        "GI": NodeType.CONNECTIVE,
        # Relative clause markers
        "NOI": NodeType.RELATIVE_CLAUSE,
        "GOI": NodeType.RELATIVE_CLAUSE,
        # Tense/aspect
        "PU": NodeType.TENSE,
        "ZAhO": NodeType.TENSE,
        "ZI": NodeType.TENSE,
        # Negation
        "NA": NodeType.NEGATION,
        # Terminators
        "KU": NodeType.TERMINATOR,
        "KEI": NodeType.TERMINATOR,
        "VAU": NodeType.TERMINATOR,
        "KUhO": NodeType.TERMINATOR,
        "GEhU": NodeType.TERMINATOR,
        # Quantifiers
        "PA": NodeType.QUANTIFIER,
        "ROI": NodeType.QUANTIFIER,
        # Indicators (attitudinals)
        "UI": NodeType.INDICATOR,
        "CAI": NodeType.INDICATOR,
    }

    # These selmaho contain the actual text
    TERMINAL_SELMAHO = {
        "KOhA", "BRIVLA", "CMEVLA", "PA", "PU", "NU", "NA",
        "LE", "LA", "A", "JA", "GIhA", "NOI", "GOI", "CU",
        "KU", "KEI", "VAU", "SE", "FA", "ZAhO", "ZI", "ROI",
        "UI", "CAI",  # Attitudinal indicators
    }

    def __init__(self, index: Optional[DictionaryIndex] = None):
        """Initialize transformer with optional dictionary for word info."""
        self.index = index

    def transform(self, camxes_output: list) -> ParseNode:
        """Transform camxes output to ParseNode tree."""
        # Extract text content for the root node
        text = self._extract_all_text(camxes_output)

        # Find the paragraphs/sentences
        sentences = self._find_sentences(camxes_output)

        children = []

        # Extract any leading indicators (before first sentence)
        leading_indicators = self._extract_indicators(camxes_output)
        children.extend(leading_indicators)

        for sentence in sentences:
            bridi = self._transform_sentence(sentence)
            if bridi:
                children.append(bridi)

        return ParseNode(NodeType.TEXT, text, children)

    def _transform_sentence(self, node: list) -> Optional[ParseNode]:
        """Transform a sentence or fragment node to BRIDI."""
        if not isinstance(node, list) or len(node) < 2:
            return None

        rule = node[0] if isinstance(node[0], str) else None
        if rule not in ("sentence", "fragment", "statement", "statement_1", "statement_2", "statement_3"):
            # Try to find sentence in children
            for child in node[1:]:
                if isinstance(child, list):
                    result = self._transform_sentence(child)
                    if result:
                        return result
            return None

        text = self._extract_all_text(node)
        children = []
        sumti_position = 1

        # Find pre-selbri terms (x1, etc.)
        pre_terms = self._find_node(node, "terms")
        if pre_terms:
            for sumti in self._extract_sumti_from_terms(pre_terms):
                sumti.role = f"x{sumti_position}"
                sumti_position += 1
                children.append(sumti)

        # Find selbri (either in bridi_tail or directly)
        bridi_tail = self._find_node(node, "bridi_tail")
        if bridi_tail:
            selbri = self._find_node(bridi_tail, "selbri")
            if selbri:
                selbri_node = self._transform_selbri(selbri)
                if selbri_node:
                    children.append(selbri_node)

            # Find post-selbri terms (x2, x3, etc.)
            tail_terms = self._find_node(bridi_tail, "tail_terms")
            if tail_terms:
                for sumti in self._extract_sumti_from_terms(tail_terms):
                    sumti.role = f"x{sumti_position}"
                    sumti_position += 1
                    children.append(sumti)

        # For fragments without bridi_tail, the pre-terms are the whole content
        if not children and pre_terms:
            # Fragment is just sumti (e.g., "lo gerku")
            for sumti in self._extract_sumti_from_terms(pre_terms):
                sumti.role = f"x{sumti_position}"
                sumti_position += 1
                children.append(sumti)

        if not children:
            return None

        return ParseNode(NodeType.BRIDI, text, children)

    def _transform_selbri(self, node: list) -> Optional[ParseNode]:
        """Transform a selbri node."""
        if not isinstance(node, list):
            return None

        text = self._extract_all_text(node)
        children = []

        # Check for tense markers
        tense = self._find_terminal(node, "PU")
        if tense:
            children.append(ParseNode(NodeType.TENSE, tense, selmaho="PU"))

        # Check for SE conversion
        se = self._find_terminal(node, "SE")
        if se:
            children.append(ParseNode(NodeType.CMAVO, se, selmaho="SE"))

        # Check for negation
        na = self._find_terminal(node, "NA")
        if na:
            children.append(ParseNode(NodeType.NEGATION, na, selmaho="NA"))

        # Find the brivla (content words)
        brivla_nodes = self._find_all_nodes(node, "BRIVLA")
        brivla_texts = []
        for bn in brivla_nodes:
            brivla_text = self._extract_brivla_text(bn)
            if brivla_text:
                brivla_texts.append(brivla_text)

        if len(brivla_texts) > 1:
            # Tanru (compound)
            node_type = NodeType.TANRU
        else:
            node_type = NodeType.SELBRI

        # Add word info from dictionary
        word_info = None
        if self.index and brivla_texts:
            valsi = self.index.lookup_lojban(brivla_texts[-1])  # Head of tanru
            if valsi:
                word_info = {
                    "definition": valsi.definition[:100],
                    "gloss": valsi.glosswords[:3] if valsi.glosswords else []
                }

        return ParseNode(node_type, text, children, word_info=word_info)

    def _transform_sumti(self, node: list) -> Optional[ParseNode]:
        """Transform a sumti node."""
        if not isinstance(node, list):
            return None

        text = self._extract_all_text(node)

        # Check for pronoun (KOhA)
        koha = self._find_terminal(node, "KOhA")
        if koha:
            word_info = {"type": "pronoun"}
            if self.index:
                valsi = self.index.lookup_lojban(koha)
                if valsi:
                    word_info["definition"] = valsi.definition[:100]
            return ParseNode(NodeType.SUMTI, koha, word_info=word_info)

        # Check for name phrase (LA + CMEVLA)
        la = self._find_terminal(node, "LA")
        if la:
            children = [ParseNode(NodeType.CMAVO, la, selmaho="LA")]
            cmevla = self._find_node(node, "CMEVLA")
            if cmevla:
                cmevla_text = self._extract_cmevla_text(cmevla)
                if cmevla_text:
                    children.append(ParseNode(NodeType.CMEVLA, cmevla_text))
            ku = self._find_terminal(node, "KU")
            if ku:
                children.append(ParseNode(NodeType.TERMINATOR, ku, selmaho="KU"))
            return ParseNode(NodeType.NAME_PHRASE, text, children)

        # Check for gadri phrase (LE + selbri)
        le = self._find_terminal(node, "LE")
        if le:
            children = [ParseNode(NodeType.CMAVO, le, selmaho="LE")]

            # Check for quantifier before gadri
            quant = self._find_node(node, "quantifier")
            if quant:
                quant_node = self._transform_quantifier(quant)
                if quant_node:
                    children.insert(0, quant_node)

            # Find inner selbri
            sumti_tail = self._find_node(node, "sumti_tail")
            if sumti_tail:
                inner_selbri = self._find_node(sumti_tail, "selbri")
                if inner_selbri:
                    selbri_node = self._transform_selbri(inner_selbri)
                    if selbri_node:
                        children.append(selbri_node)

                # Check for relative clause
                rel_clause = self._find_node(sumti_tail, "rel_clause") or \
                             self._find_node(sumti_tail, "rel_clauses")
                if rel_clause:
                    rel_node = self._transform_relative_clause(rel_clause)
                    if rel_node:
                        children.append(rel_node)

            ku = self._find_terminal(node, "KU")
            if ku:
                children.append(ParseNode(NodeType.TERMINATOR, ku, selmaho="KU"))

            return ParseNode(NodeType.GADRI_PHRASE, text, children)

        # Check for quantified selbri (like "ro prenu")
        quant = self._find_node(node, "quantifier")
        if quant:
            children = []
            quant_node = self._transform_quantifier(quant)
            if quant_node:
                children.append(quant_node)

            inner_selbri = self._find_node(node, "selbri")
            if inner_selbri:
                selbri_node = self._transform_selbri(inner_selbri)
                if selbri_node:
                    children.append(selbri_node)

            return ParseNode(NodeType.SUMTI, text, children)

        # Check for abstraction (NU + bridi)
        nu = self._find_terminal(node, "NU")
        if nu:
            return self._transform_abstraction(node)

        # Fallback
        return ParseNode(NodeType.SUMTI, text)

    def _transform_quantifier(self, node: list) -> Optional[ParseNode]:
        """Transform a quantifier node."""
        if not isinstance(node, list):
            return None

        text = self._extract_all_text(node)
        pa = self._find_terminal(node, "PA")
        if pa:
            return ParseNode(NodeType.QUANTIFIER, pa, selmaho="PA")

        return ParseNode(NodeType.QUANTIFIER, text)

    def _transform_relative_clause(self, node: list) -> Optional[ParseNode]:
        """Transform a relative clause (poi/noi + bridi)."""
        if not isinstance(node, list):
            return None

        text = self._extract_all_text(node)
        children = []

        # Find NOI (poi, noi, etc.)
        noi = self._find_terminal(node, "NOI")
        if noi:
            children.append(ParseNode(NodeType.CMAVO, noi, selmaho="NOI"))

        # Find the inner bridi/selbri
        inner_bridi = self._find_node(node, "bridi_tail")
        if inner_bridi:
            selbri = self._find_node(inner_bridi, "selbri")
            if selbri:
                selbri_node = self._transform_selbri(selbri)
                if selbri_node:
                    children.append(selbri_node)

        # Look for terminator
        kuho = self._find_terminal(node, "KUhO")
        if kuho:
            children.append(ParseNode(NodeType.TERMINATOR, kuho, selmaho="KUhO"))

        return ParseNode(NodeType.RELATIVE_CLAUSE, text, children)

    def _transform_abstraction(self, node: list) -> Optional[ParseNode]:
        """Transform an abstraction (nu/ka + bridi)."""
        if not isinstance(node, list):
            return None

        text = self._extract_all_text(node)
        children = []

        nu = self._find_terminal(node, "NU")
        if nu:
            children.append(ParseNode(NodeType.CMAVO, nu, selmaho="NU"))

        # Find inner bridi
        inner = self._find_node(node, "bridi_tail") or self._find_node(node, "sentence")
        if inner:
            selbri = self._find_node(inner, "selbri")
            if selbri:
                selbri_node = self._transform_selbri(selbri)
                if selbri_node:
                    children.append(selbri_node)

        kei = self._find_terminal(node, "KEI")
        if kei:
            children.append(ParseNode(NodeType.TERMINATOR, kei, selmaho="KEI"))

        return ParseNode(NodeType.ABSTRACTION, text, children)

    def _extract_indicators(self, node: list) -> list[ParseNode]:
        """Extract attitudinal indicators (UI/CAI) from parse tree.

        Indicators can appear at the start of a sentence or after any word.
        They consist of UI (base attitudinal like .ui, e'a) optionally
        followed by CAI (intensity/question like pei, sai).

        Returns:
            List of INDICATOR ParseNodes, each containing the full indicator
            (e.g., "e'apei" becomes one node with children for e'a and pei)
        """
        results = []
        indicators_nodes = self._find_all_nodes(node, "indicators")

        for indicators_node in indicators_nodes:
            # Only get direct child indicator nodes, not nested ones
            # Structure: ["indicators", [["indicator", ...], ["indicator", ...]]]
            indicator_nodes = self._find_direct_indicators(indicators_node)
            for ind_node in indicator_nodes:
                indicator = self._transform_indicator(ind_node)
                if indicator:
                    results.append(indicator)

        return results

    def _find_direct_indicators(self, indicators_node: list) -> list[list]:
        """Find direct indicator children of an indicators node.

        Only gets immediate children, not nested indicators inside post_clause.
        """
        results = []
        if not isinstance(indicators_node, list) or len(indicators_node) < 2:
            return results

        # Structure: ["indicators", [["indicator", ...], ["indicator", ...]]]
        if indicators_node[0] != "indicators":
            return results

        inner = indicators_node[1]
        if isinstance(inner, list):
            for child in inner:
                if isinstance(child, list) and child and child[0] == "indicator":
                    results.append(child)

        return results

    def _transform_indicator(self, node: list) -> Optional[ParseNode]:
        """Transform a single indicator node (UI + optional CAI).

        Returns None if the indicator only has CAI (no UI), since those
        are suffixes already handled by the parent UI indicator.
        """
        if not isinstance(node, list):
            return None

        children = []
        full_text_parts = []

        # Find UI (base attitudinal) - only in direct UI_clause, not nested
        ui = self._find_direct_terminal(node, "UI")
        if ui:
            full_text_parts.append(ui)
            word_info = None
            if self.index:
                valsi = self.index.lookup_lojban(ui)
                if valsi:
                    word_info = {
                        "definition": valsi.definition[:100],
                        "gloss": valsi.glosswords[:3] if valsi.glosswords else []
                    }
            children.append(ParseNode(NodeType.CMAVO, ui, selmaho="UI", word_info=word_info))

        # Find CAI (intensity/question modifier) - only in direct CAI_clause
        # or in direct post_clause, not deeply nested
        cai = self._find_direct_terminal(node, "CAI")
        if cai:
            full_text_parts.append(cai)
            word_info = None
            if self.index:
                valsi = self.index.lookup_lojban(cai)
                if valsi:
                    word_info = {
                        "definition": valsi.definition[:100],
                        "gloss": valsi.glosswords[:3] if valsi.glosswords else []
                    }
            children.append(ParseNode(NodeType.CMAVO, cai, selmaho="CAI", word_info=word_info))

        # Skip indicators that only have CAI (no UI) - they are suffixes
        # already handled by the parent UI indicator
        if not ui:
            return None

        if not children:
            return None

        full_text = "".join(full_text_parts)  # e'a + pei -> e'apei
        return ParseNode(NodeType.INDICATOR, full_text, children)

    def _find_direct_terminal(self, indicator_node: list, selmaho: str) -> Optional[str]:
        """Find terminal text for UI/CAI at the direct level of an indicator.

        For UI: only looks at direct UI_clause (not nested)
        For CAI: looks at direct CAI_clause AND first indicator in post_clause
                 (for UI+CAI compounds like e'apei where pei is the suffix)
        """
        if not isinstance(indicator_node, list) or len(indicator_node) < 2:
            return None

        # indicator_node structure: ["indicator", [content...]]
        if indicator_node[0] != "indicator":
            # Try to find indicator within
            ind = self._find_node(indicator_node, "indicator")
            if ind:
                indicator_node = ind
            else:
                return None

        # For UI: only look in direct UI_clause (not nested)
        if selmaho == "UI":
            return self._find_terminal_no_nested(indicator_node, selmaho)

        # For CAI: look in direct CAI_clause OR in first indicator of post_clause
        if selmaho == "CAI":
            # First try direct CAI_clause
            result = self._find_terminal_no_nested(indicator_node, selmaho)
            if result:
                return result

            # Then look in post_clause -> indicators -> first indicator
            post_clause = self._find_node(indicator_node, "post_clause")
            if post_clause:
                nested_indicators = self._find_node(post_clause, "indicators")
                if nested_indicators:
                    # Get first indicator in nested indicators
                    first_ind = self._find_direct_indicators(nested_indicators)
                    if first_ind:
                        # Look for CAI in that first indicator (direct only)
                        return self._find_terminal_no_nested(first_ind[0], selmaho)

        return None

    def _find_terminal_no_nested(self, node: list, selmaho: str) -> Optional[str]:
        """Find terminal for selmaho without recursing into nested 'indicators'."""
        if not isinstance(node, list) or not node:
            return None

        # Check if this is the terminal: [selmaho, text]
        if isinstance(node[0], str) and node[0] == selmaho:
            if len(node) >= 2:
                if isinstance(node[1], str):
                    return node[1]
                elif isinstance(node[1], list) and len(node[1]) >= 2:
                    return self._find_terminal_no_nested(node[1], selmaho)

        # Check for clause wrapper: [selmaho_clause, [...]]
        if isinstance(node[0], str) and node[0] == f"{selmaho}_clause":
            for child in node[1:]:
                if isinstance(child, list):
                    result = self._find_terminal_no_nested(child, selmaho)
                    if result:
                        return result

        # Recurse into children, but STOP at nested 'indicators' and 'post_clause'
        for child in node:
            if isinstance(child, list):
                # Don't recurse into nested indicators or post_clause
                if child and child[0] in ("indicators", "post_clause"):
                    continue
                result = self._find_terminal_no_nested(child, selmaho)
                if result:
                    return result

        return None

    def _extract_sumti_from_terms(self, terms_node: list) -> list[ParseNode]:
        """Extract all sumti from a terms node."""
        results = []
        sumti_nodes = self._find_all_nodes(terms_node, "sumti")
        for sn in sumti_nodes:
            sumti = self._transform_sumti(sn)
            if sumti:
                results.append(sumti)
        return results

    def _find_sentences(self, node: list) -> list[list]:
        """Find all sentence and fragment nodes in the parse tree."""
        results = []
        self._find_sentences_recursive(node, results)
        return results

    def _find_sentences_recursive(self, node, results: list):
        """Recursively find sentence and fragment nodes."""
        if not isinstance(node, list) or not node:
            return

        if isinstance(node[0], str) and node[0] in ("sentence", "fragment"):
            results.append(node)
            return

        for child in node:
            if isinstance(child, list):
                self._find_sentences_recursive(child, results)

    def _find_node(self, node: list, rule_name: str) -> Optional[list]:
        """Find first node with given rule name."""
        if not isinstance(node, list) or not node:
            return None

        if isinstance(node[0], str) and node[0] == rule_name:
            return node

        for child in node:
            if isinstance(child, list):
                result = self._find_node(child, rule_name)
                if result:
                    return result
        return None

    def _find_all_nodes(self, node: list, rule_name: str) -> list[list]:
        """Find all nodes with given rule name."""
        results = []
        self._find_all_nodes_recursive(node, rule_name, results)
        return results

    def _find_all_nodes_recursive(self, node, rule_name: str, results: list):
        """Recursively find all nodes with given rule name."""
        if not isinstance(node, list) or not node:
            return

        if isinstance(node[0], str) and node[0] == rule_name:
            results.append(node)
            # Don't recurse into found node for BRIVLA to avoid duplicates
            if rule_name == "BRIVLA":
                return

        for child in node:
            if isinstance(child, list):
                self._find_all_nodes_recursive(child, rule_name, results)

    def _find_terminal(self, node: list, selmaho: str) -> Optional[str]:
        """Find terminal text for a selmaho (e.g., KOhA -> 'mi')."""
        if not isinstance(node, list) or not node:
            return None

        # Check if this is the terminal node: [selmaho, text]
        if isinstance(node[0], str) and node[0] == selmaho:
            # Handle different formats
            if len(node) >= 2:
                if isinstance(node[1], str):
                    return node[1]
                elif isinstance(node[1], list) and len(node[1]) >= 2:
                    return self._find_terminal(node[1], selmaho)

        # Also check for clause wrapper: [selmaho_clause, [[selmaho, text]]]
        if isinstance(node[0], str) and node[0] == f"{selmaho}_clause":
            for child in node[1:]:
                if isinstance(child, list):
                    result = self._find_terminal(child, selmaho)
                    if result:
                        return result

        # Recurse
        for child in node:
            if isinstance(child, list):
                result = self._find_terminal(child, selmaho)
                if result:
                    return result

        return None

    def _extract_brivla_text(self, brivla_node: list) -> Optional[str]:
        """Extract text from a BRIVLA node."""
        # Format: ["BRIVLA", ["gismu", "klama"]] or similar
        if not isinstance(brivla_node, list) or len(brivla_node) < 2:
            return None

        if brivla_node[0] == "BRIVLA":
            inner = brivla_node[1]
            if isinstance(inner, list) and len(inner) >= 2:
                return inner[1]  # ["gismu", "klama"] -> "klama"
            elif isinstance(inner, str):
                return inner

        return None

    def _extract_cmevla_text(self, cmevla_node: list) -> Optional[str]:
        """Extract text from a CMEVLA node."""
        # Format: ["CMEVLA", ["cmevla", "kris"]] or similar
        if not isinstance(cmevla_node, list):
            return None

        if len(cmevla_node) >= 2 and cmevla_node[0] == "CMEVLA":
            inner = cmevla_node[1]
            if isinstance(inner, list) and len(inner) >= 2:
                return inner[1]
            elif isinstance(inner, str):
                return inner

        # Handle nested CMEVLA_clause
        for child in cmevla_node:
            if isinstance(child, list):
                result = self._extract_cmevla_text(child)
                if result:
                    return result

        return None

    # Known camxes rule names (not Lojban words)
    RULE_NAMES = {
        "text", "text_1", "paragraphs", "paragraph", "statement",
        "statement_1", "statement_2", "statement_3", "sentence",
        "terms", "terms_1", "terms_2", "abs_term", "abs_term_1",
        "term", "term_1", "nonabs_terms", "nonabs_terms_1", "nonabs_terms_2",
        "sumti", "sumti_1", "sumti_2", "sumti_3", "sumti_4", "sumti_5", "sumti_6",
        "sumti_tail", "sumti_tail_1",
        "selbri", "selbri_1", "selbri_2", "selbri_3", "selbri_4", "selbri_5", "selbri_6",
        "bridi_tail", "bridi_tail_1", "bridi_tail_2", "bridi_tail_3",
        "tail_terms", "tanru_unit", "tanru_unit_1", "tanru_unit_2",
        "quantifier", "number", "rel_clause", "rel_clauses",
        "gismu", "lujvo", "fuhivla", "cmevla",
        "faho_clause", "tag", "time", "stag", "subsentence",
        "fragment", "prenex", "free", "ek", "jek", "gihek",
        "joik", "interval", "operator",
        "indicators", "indicator", "post_clause",  # Attitudinal indicator rules
    }

    def _is_rule_name(self, s: str) -> bool:
        """Check if string is a grammar rule name, not Lojban text."""
        if not s:
            return True
        # Known rule names
        if s in self.RULE_NAMES:
            return True
        # Rule names with underscores or ending in _clause
        if "_" in s:
            return True
        # Selmaho names: mostly uppercase with optional 'h' (like KOhA, GIhA)
        # These have pattern: consonants are uppercase, vowels lowercase
        upper_count = sum(1 for c in s if c.isupper())
        if upper_count >= 2 and len(s) <= 5:
            return True
        # All uppercase
        if s.isupper():
            return True
        return False

    def _extract_all_text(self, node) -> str:
        """Extract all terminal Lojban text from a node."""
        if isinstance(node, str):
            if self._is_rule_name(node):
                return ""
            # This should be actual Lojban text
            return node

        if isinstance(node, list):
            texts = []
            for child in node:
                text = self._extract_all_text(child)
                if text:
                    texts.append(text)
            return " ".join(texts)

        return ""


def parse(text: str, index: Optional[DictionaryIndex] = None) -> ParseResult:
    """Parse Lojban text and return structured ParseNode tree.

    Args:
        text: Lojban text to parse
        index: Optional dictionary index for word definitions

    Returns:
        ParseResult with success status, tree, and any errors
    """
    try:
        raw = camxes_py.parse(text)
        transformer = CamxesTransformer(index)
        tree = transformer.transform(raw)
        return ParseResult(success=True, tree=tree, raw=raw)
    except Exception as e:
        return ParseResult(success=False, tree=None, errors=[str(e)])


def is_available() -> bool:
    """Check if the parser is available."""
    try:
        import camxes_py
        return True
    except ImportError:
        return False
