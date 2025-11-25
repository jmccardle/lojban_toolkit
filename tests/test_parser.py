"""Tests for the Lojban parser (camxes-py backed with ParseNode output)."""

import pytest
from lojban_toolkit.parser import parse, NodeType, ParseNode, is_available


class TestParserAvailability:
    """Test parser availability."""

    def test_is_available(self):
        """Parser should be available when camxes-py is installed."""
        assert is_available() is True


class TestBasicParsing:
    """Test basic sentence parsing."""

    def test_simple_bridi(self):
        """Parse a simple bridi with sumti + selbri."""
        result = parse("mi klama")
        assert result.success
        assert result.tree.node_type == NodeType.TEXT
        bridi = result.tree.children[0]
        assert bridi.node_type == NodeType.BRIDI
        assert bridi.text == "mi klama"
        # mi should be x1, klama should be selbri
        assert len(bridi.children) == 2
        assert bridi.children[0].text == "mi"
        assert bridi.children[0].role == "x1"
        assert "klama" in bridi.children[1].text
        assert bridi.children[1].node_type == NodeType.SELBRI

    def test_bridi_with_post_sumti(self):
        """Parse bridi with sumti after selbri."""
        result = parse("mi klama lo zarci")
        assert result.success
        bridi = result.tree.children[0]
        assert len(bridi.children) == 3
        assert bridi.children[0].role == "x1"
        assert bridi.children[2].role == "x2"
        assert bridi.children[2].node_type == NodeType.GADRI_PHRASE

    def test_multiple_post_sumti(self):
        """Parse bridi with multiple post-selbri sumti."""
        result = parse("mi dunda lo cukta do")
        assert result.success
        bridi = result.tree.children[0]
        # mi (x1), dunda (selbri), lo cukta (x2), do (x3)
        assert len(bridi.children) == 4
        assert bridi.children[0].role == "x1"
        assert bridi.children[2].role == "x2"
        assert bridi.children[3].role == "x3"

    def test_empty_input(self):
        """Empty input parses as empty text (valid per camxes grammar)."""
        result = parse("")
        assert result.success
        # Empty text produces empty tree
        assert result.tree is not None
        assert len(result.tree.children) == 0

    def test_whitespace_only(self):
        """Whitespace-only input parses as empty text."""
        result = parse("   ")
        assert result.success
        assert len(result.tree.children) == 0


class TestGadriPhrases:
    """Test gadri (article) phrase parsing."""

    def test_lo_phrase(self):
        """Parse lo + selbri."""
        result = parse("lo gerku cu klama")
        assert result.success
        bridi = result.tree.children[0]
        gadri_phrase = bridi.children[0]
        assert gadri_phrase.node_type == NodeType.GADRI_PHRASE
        assert gadri_phrase.children[0].text == "lo"
        assert "gerku" in gadri_phrase.children[1].text

    def test_le_phrase(self):
        """Parse le + selbri."""
        result = parse("le mlatu cu klama")
        assert result.success
        bridi = result.tree.children[0]
        gadri_phrase = bridi.children[0]
        assert gadri_phrase.node_type == NodeType.GADRI_PHRASE
        assert gadri_phrase.children[0].text == "le"

    def test_gadri_with_ku(self):
        """Parse gadri phrase with ku terminator."""
        result = parse("lo gerku ku klama")
        assert result.success
        bridi = result.tree.children[0]
        gadri_phrase = bridi.children[0]
        assert gadri_phrase.node_type == NodeType.GADRI_PHRASE
        # Should contain ku in the text
        assert "ku" in bridi.text


class TestNamePhrases:
    """Test la + cmevla (name) parsing."""

    def test_simple_name(self):
        """Parse la + simple name."""
        result = parse("la kris klama")
        assert result.success
        bridi = result.tree.children[0]
        name_phrase = bridi.children[0]
        assert name_phrase.node_type == NodeType.NAME_PHRASE
        assert name_phrase.children[0].text == "la"
        assert name_phrase.children[1].node_type == NodeType.CMEVLA
        assert name_phrase.children[1].text == "kris"

    def test_name_with_pause_dots(self):
        """Parse name with pause-dot notation."""
        result = parse("la .bab. citka")
        assert result.success
        bridi = result.tree.children[0]
        name_phrase = bridi.children[0]
        assert name_phrase.node_type == NodeType.NAME_PHRASE
        # The name should contain "bab"
        assert "bab" in name_phrase.text

    def test_name_various_endings(self):
        """Test various consonant-ending names."""
        names = ["djein", "meris", "djordj", "pit", "sem"]
        for name in names:
            result = parse(f"la {name} klama")
            assert result.success, f"Failed to parse 'la {name}'"
            bridi = result.tree.children[0]
            assert bridi.children[0].node_type == NodeType.NAME_PHRASE

    def test_name_in_object_position(self):
        """Parse name as object of verb."""
        result = parse("mi tavla la djein")
        assert result.success
        bridi = result.tree.children[0]
        assert len(bridi.children) == 3
        assert bridi.children[2].node_type == NodeType.NAME_PHRASE
        assert bridi.children[2].role == "x2"

    def test_two_names(self):
        """Parse sentence with two names."""
        result = parse("la meris prami la djordj")
        assert result.success
        bridi = result.tree.children[0]
        assert bridi.children[0].node_type == NodeType.NAME_PHRASE
        assert "meris" in bridi.children[0].text
        assert bridi.children[2].node_type == NodeType.NAME_PHRASE
        assert "djordj" in bridi.children[2].text


class TestPronouns:
    """Test pronoun parsing."""

    def test_common_pronouns(self):
        """Test common pronouns are recognized."""
        pronouns = ["mi", "do", "ti", "ta", "tu", "ri"]
        for pronoun in pronouns:
            result = parse(f"{pronoun} klama")
            assert result.success, f"Failed to parse pronoun '{pronoun}'"
            bridi = result.tree.children[0]
            assert bridi.children[0].node_type == NodeType.SUMTI
            assert bridi.children[0].text == pronoun

    def test_ko_imperative(self):
        """Test ko (you, as imperative)."""
        result = parse("ko klama")
        assert result.success
        bridi = result.tree.children[0]
        assert bridi.children[0].text == "ko"

    def test_ma_question(self):
        """Test ma (what/who question)."""
        result = parse("ma klama")
        assert result.success
        bridi = result.tree.children[0]
        assert bridi.children[0].text == "ma"


class TestTenses:
    """Test tense marker parsing."""

    def test_past_tense(self):
        """Test pu (past tense)."""
        result = parse("mi pu klama")
        assert result.success
        bridi = result.tree.children[0]
        selbri = bridi.children[1]
        assert selbri.node_type == NodeType.SELBRI
        # Should have tense in children or text
        assert "pu" in selbri.text or any(c.node_type == NodeType.TENSE for c in selbri.children)

    def test_present_tense(self):
        """Test ca (present tense)."""
        result = parse("mi ca klama")
        assert result.success
        bridi = result.tree.children[0]
        selbri = bridi.children[1]
        assert "ca" in selbri.text or any(c.text == "ca" for c in selbri.children)

    def test_future_tense(self):
        """Test ba (future tense)."""
        result = parse("mi ba klama")
        assert result.success
        bridi = result.tree.children[0]
        selbri = bridi.children[1]
        assert "ba" in selbri.text or any(c.text == "ba" for c in selbri.children)


class TestQuantifiers:
    """Test quantifier parsing (full grammar support)."""

    def test_ro_quantifier(self):
        """Test ro (all) quantifier."""
        result = parse("ro prenu cu morta")
        assert result.success
        bridi = result.tree.children[0]
        sumti = bridi.children[0]
        assert "ro" in sumti.text
        # Should have quantifier in children
        assert any(c.node_type == NodeType.QUANTIFIER for c in sumti.children)

    def test_su_o_quantifier(self):
        """Test su'o (some/at least one) quantifier."""
        result = parse("su'o prenu cu klama")
        assert result.success
        bridi = result.tree.children[0]
        assert "su'o" in bridi.text


class TestConnectives:
    """Test logical connective parsing (full grammar support)."""

    def test_e_connective(self):
        """Test .e (and) connective."""
        result = parse("lo gerku .e lo mlatu cu klama")
        assert result.success
        # Should parse successfully with the connective
        assert ".e" in result.tree.children[0].text or "e" in result.tree.children[0].text


class TestRelativeClauses:
    """Test relative clause parsing (full grammar support)."""

    def test_poi_relative_clause(self):
        """Test poi (restrictive) relative clause."""
        result = parse("lo gerku poi blabi cu klama")
        assert result.success
        bridi = result.tree.children[0]
        # Should contain poi in the text
        assert "poi" in bridi.text

    def test_noi_relative_clause(self):
        """Test noi (non-restrictive) relative clause."""
        result = parse("la kris noi blabi cu klama")
        assert result.success
        bridi = result.tree.children[0]
        assert "noi" in bridi.text


class TestTanru:
    """Test tanru (compound selbri) parsing."""

    def test_simple_tanru(self):
        """Test two-word tanru."""
        result = parse("lo blanu gerku cu klama")
        assert result.success
        bridi = result.tree.children[0]
        gadri = bridi.children[0]
        # Should have both words
        assert "blanu" in gadri.text
        assert "gerku" in gadri.text

    def test_tanru_in_bridi(self):
        """Test tanru as main predicate."""
        result = parse("ti blanu gerku")
        assert result.success
        bridi = result.tree.children[0]
        # The selbri should contain both words
        selbri = bridi.children[1]
        assert "blanu" in selbri.text or "gerku" in selbri.text


class TestSEConversion:
    """Test SE (place reordering) parsing."""

    def test_se_conversion(self):
        """Test se conversion."""
        result = parse("ti se klama mi")
        assert result.success
        bridi = result.tree.children[0]
        # Should have se in the text
        assert "se" in bridi.text

    def test_te_conversion(self):
        """Test te conversion."""
        result = parse("lo zarci te klama mi")
        assert result.success


class TestSentenceSeparator:
    """Test sentence separator handling."""

    def test_sentence_separator(self):
        """Test .i sentence separator."""
        result = parse("mi klama .i do klama")
        assert result.success
        # Should have two bridi
        assert len(result.tree.children) == 2


class TestFragments:
    """Test fragment parsing (sumti without selbri)."""

    def test_gadri_fragment(self):
        """Test gadri phrase as fragment."""
        result = parse("lo gerku")
        assert result.success
        bridi = result.tree.children[0]
        # Should have the sumti
        assert bridi.children[0].node_type == NodeType.GADRI_PHRASE

    def test_name_fragment(self):
        """Test name phrase as fragment."""
        result = parse("la kris")
        assert result.success
        bridi = result.tree.children[0]
        assert bridi.children[0].node_type == NodeType.NAME_PHRASE


class TestParserAPI:
    """Test parser API and helpers."""

    def test_parse_function(self):
        """Test the convenience parse() function."""
        result = parse("mi klama")
        assert result.success
        assert result.tree is not None
        assert result.raw is not None  # Should have raw camxes output

    def test_parser_with_index(self):
        """Test parser with dictionary index for word info."""
        from lojban_toolkit.dictionary import DictionaryIndex
        index = DictionaryIndex().load_all()
        result = parse("mi klama", index=index)
        assert result.success
        # Selbri should have word_info from dictionary
        bridi = result.tree.children[0]
        selbri = bridi.children[1]
        assert selbri.word_info is not None
        assert "definition" in selbri.word_info

    def test_parse_result_to_dict(self):
        """Test JSON serialization of parse tree."""
        result = parse("mi klama")
        tree_dict = result.tree.to_dict()
        assert tree_dict["type"] == "text"
        assert "children" in tree_dict

    def test_find_all_nodes(self):
        """Test ParseNode.find_all() helper."""
        result = parse("mi klama lo zarci")
        sumti_nodes = result.tree.find_all(NodeType.SUMTI)
        assert len(sumti_nodes) >= 1  # At least "mi"

    def test_find_first_node(self):
        """Test ParseNode.find_first() helper."""
        result = parse("mi klama")
        selbri = result.tree.find_first(NodeType.SELBRI)
        assert selbri is not None
        assert "klama" in selbri.text


class TestRobustness:
    """Test parser robustness with various inputs."""

    def test_mixed_case(self):
        """Parser should handle mixed case (lowercases internally)."""
        result = parse("Mi Klama")
        assert result.success

    def test_extra_whitespace(self):
        """Parser should handle extra whitespace."""
        result = parse("  mi   klama  ")
        assert result.success

    def test_punctuation_handling(self):
        """Parser should handle periods in names."""
        result = parse("la .djein. klama")
        assert result.success

    def test_apostrophe_cmavo(self):
        """Parser should handle apostrophe in cmavo."""
        result = parse("lo'e gerku cu klama")
        assert result.success

    def test_real_corpus_sentences(self):
        """Test with realistic corpus sentences."""
        sentences = [
            "mi tavla do",
            "lo gerku cu klama",
            "la kris pu dunda le cukta le ninmu",
            "mi djica lo nu klama",
            "do se tavla mi",
        ]
        for sentence in sentences:
            result = parse(sentence)
            assert result.success, f"Failed to parse: {sentence}"


class TestRawOutput:
    """Test access to raw camxes output."""

    def test_raw_output_available(self):
        """Raw camxes output should be available in result."""
        result = parse("mi klama")
        assert result.raw is not None
        assert isinstance(result.raw, list)
        assert result.raw[0] == "text"
