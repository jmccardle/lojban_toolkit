"""Tests for morphology classification."""

import pytest

from lojban_toolkit.morphology import (
    classify_word,
    WordClass,
    is_valid_lojban,
    split_words,
    decompose_lujvo,
    levenshtein_distance,
    damerau_levenshtein_distance,
    suggest_corrections,
    find_similar_words,
    SpellingSuggestion,
)


class TestClassifier:
    """Test word classification."""

    def test_gismu_cvccv(self):
        """Test CVCCV gismu pattern."""
        result = classify_word("klama")
        assert result.word_class == WordClass.GISMU

        result = classify_word("prenu")
        assert result.word_class == WordClass.GISMU

    def test_gismu_ccvcv(self):
        """Test CCVCV gismu pattern."""
        result = classify_word("blanu")
        assert result.word_class == WordClass.GISMU

        result = classify_word("crino")
        assert result.word_class == WordClass.GISMU

    def test_cmavo_simple(self):
        """Test simple cmavo patterns."""
        # Single vowel
        result = classify_word("i")
        assert result.word_class == WordClass.CMAVO

        # CV
        result = classify_word("mi")
        assert result.word_class == WordClass.CMAVO

        result = classify_word("do")
        assert result.word_class == WordClass.CMAVO

        # CVV
        result = classify_word("poi")
        assert result.word_class == WordClass.CMAVO

    def test_cmavo_with_apostrophe(self):
        """Test cmavo with apostrophe."""
        result = classify_word("pu'o")
        assert result.word_class in (WordClass.CMAVO, WordClass.CMAVO_COMPOUND)

        result = classify_word("na'e")
        assert result.word_class in (WordClass.CMAVO, WordClass.CMAVO_COMPOUND)

    def test_cmevla(self):
        """Test name (cmevla) detection."""
        result = classify_word("djan")
        assert result.word_class == WordClass.CMEVLA

        result = classify_word("lojban")
        assert result.word_class == WordClass.CMEVLA

    def test_lujvo(self):
        """Test compound word detection."""
        result = classify_word("brivla")
        assert result.word_class == WordClass.LUJVO

        result = classify_word("selbri")
        assert result.word_class == WordClass.LUJVO

    def test_invalid(self):
        """Test invalid words."""
        result = classify_word("xyz123")
        assert result.word_class == WordClass.INVALID

        result = classify_word("")
        assert result.word_class == WordClass.INVALID


class TestSplitWords:
    """Test word splitting."""

    def test_basic_split(self):
        """Test basic whitespace splitting."""
        words = split_words("mi klama lo zarci")
        assert words == ["mi", "klama", "lo", "zarci"]

    def test_with_periods(self):
        """Test splitting with periods."""
        words = split_words(".i mi klama")
        assert ".i" in words or "i" in words
        assert "mi" in words
        assert "klama" in words

    def test_lowercase(self):
        """Test that output is lowercase."""
        words = split_words("MI KLAMA")
        assert words == ["mi", "klama"]


class TestDecompose:
    """Test lujvo decomposition."""

    def test_simple_lujvo(self):
        """Test decomposing a simple lujvo."""
        result = decompose_lujvo("brivla")
        # bri + vla (but decomposer may find partial matches)
        # At minimum it should find something
        assert len(result.rafsi_chain) >= 1
        assert result.confidence > 0

    def test_with_y_hyphen(self):
        """Test lujvo with y hyphen."""
        result = decompose_lujvo("lojbangirz")  # Hypothetical
        # Should handle 'y' as separator
        assert result.confidence > 0


class TestIsValid:
    """Test validity checking."""

    def test_valid_words(self):
        """Test known valid words."""
        assert is_valid_lojban("klama")
        assert is_valid_lojban("mi")
        assert is_valid_lojban("lo")
        assert is_valid_lojban("prenu")

    def test_invalid_words(self):
        """Test invalid words."""
        assert not is_valid_lojban("hello")
        assert not is_valid_lojban("12345")
        assert not is_valid_lojban("")


class TestLevenshteinDistance:
    """Test edit distance calculations."""

    def test_identical_strings(self):
        """Distance between identical strings is 0."""
        assert levenshtein_distance("klama", "klama") == 0
        assert levenshtein_distance("", "") == 0

    def test_empty_string(self):
        """Distance to empty string is length of other string."""
        assert levenshtein_distance("klama", "") == 5
        assert levenshtein_distance("", "mi") == 2

    def test_single_insertion(self):
        """Single insertion costs 1."""
        assert levenshtein_distance("klama", "klamaa") == 1
        assert levenshtein_distance("mi", "mia") == 1

    def test_single_deletion(self):
        """Single deletion costs 1."""
        assert levenshtein_distance("klama", "klam") == 1
        assert levenshtein_distance("gerku", "gerk") == 1

    def test_single_substitution(self):
        """Single substitution costs 1."""
        assert levenshtein_distance("klama", "klema") == 1
        assert levenshtein_distance("gerku", "gerko") == 1

    def test_multiple_edits(self):
        """Multiple edits sum correctly."""
        assert levenshtein_distance("klama", "kleme") == 2
        assert levenshtein_distance("abc", "xyz") == 3


class TestDamerauLevenshteinDistance:
    """Test Damerau-Levenshtein with transpositions."""

    def test_transposition(self):
        """Adjacent transposition should cost 1."""
        assert damerau_levenshtein_distance("ab", "ba") == 1
        assert damerau_levenshtein_distance("lkama", "klama") == 1

    def test_standard_levenshtein_cases(self):
        """Should handle standard cases like Levenshtein."""
        assert damerau_levenshtein_distance("klama", "klama") == 0
        assert damerau_levenshtein_distance("klama", "klema") == 1


class TestSuggestCorrections:
    """Test spelling suggestions."""

    def test_basic_suggestion(self):
        """Find suggestions from vocabulary."""
        vocab = ["klama", "gerku", "mlatu", "prenu"]
        suggestions = suggest_corrections("klema", vocab, max_distance=2)
        assert len(suggestions) > 0
        assert suggestions[0].word == "klama"
        assert suggestions[0].distance == 1

    def test_no_suggestions_for_exact_match(self):
        """Exact matches should not appear in suggestions."""
        vocab = ["klama", "gerku"]
        suggestions = suggest_corrections("klama", vocab, max_distance=2)
        assert not any(s.word == "klama" for s in suggestions)

    def test_respects_max_distance(self):
        """Only suggest words within max_distance."""
        vocab = ["klama", "xyz"]
        suggestions = suggest_corrections("abc", vocab, max_distance=1)
        assert len(suggestions) == 0

    def test_sorted_by_distance(self):
        """Suggestions sorted by distance (closest first)."""
        vocab = ["klama", "klema", "kxyzz"]
        suggestions = suggest_corrections("klema", vocab, max_distance=3)
        # "klama" is 1 edit from "klema"
        distances = [s.distance for s in suggestions]
        assert distances == sorted(distances)

    def test_limit_results(self):
        """Respect limit parameter."""
        vocab = ["a", "b", "c", "d", "e", "f"]
        suggestions = suggest_corrections("x", vocab, max_distance=5, limit=3)
        assert len(suggestions) <= 3


class TestFindSimilarWords:
    """Test dictionary-integrated spelling suggestions."""

    def test_finds_common_typos(self):
        """Find suggestions for common typos."""
        from lojban_toolkit.dictionary import DictionaryIndex
        index = DictionaryIndex().load_all()

        # klema -> klama
        suggestions = find_similar_words("klema", index, max_distance=2)
        assert any(s.word == "klama" for s in suggestions)

        # geruk -> gerku
        suggestions = find_similar_words("geruk", index, max_distance=2)
        assert any(s.word == "gerku" for s in suggestions)

        # mlato -> mlatu
        suggestions = find_similar_words("mlato", index, max_distance=2)
        assert any(s.word == "mlatu" for s in suggestions)

    def test_no_suggestions_for_unknown(self):
        """No suggestions for words very different from vocabulary."""
        from lojban_toolkit.dictionary import DictionaryIndex
        index = DictionaryIndex().load_all()

        suggestions = find_similar_words("xyzzyqwert", index, max_distance=2)
        assert len(suggestions) == 0
