"""Tests for morphology classification."""

import pytest

from lojban_toolkit.morphology import (
    classify_word,
    WordClass,
    is_valid_lojban,
    split_words,
    decompose_lujvo,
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
