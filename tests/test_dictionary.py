"""Tests for dictionary loading and indexing."""

import pytest
from pathlib import Path

from lojban_toolkit.dictionary import (
    DictionaryIndex,
    load_gismu,
    load_cmavo,
    load_rafsi,
    Gismu,
    Cmavo,
    WordType,
)


class TestLoaders:
    """Test dictionary file loaders."""

    def test_load_gismu(self):
        """Test loading gismu from lojban-common."""
        gismu_path = Path("/usr/share/lojban/gismu.txt")
        if not gismu_path.exists():
            pytest.skip("lojban-common not installed")

        gismu_list = load_gismu(gismu_path)
        assert len(gismu_list) > 1000  # Should have ~1300+ gismu

        # Check a known gismu
        klama = next((g for g in gismu_list if g.word == "klama"), None)
        assert klama is not None
        assert klama.word_type == WordType.GISMU
        assert "go" in klama.definition.lower() or "come" in klama.definition.lower()

    def test_load_cmavo(self):
        """Test loading cmavo from lojban-common."""
        cmavo_path = Path("/usr/share/lojban/cmavo.txt")
        if not cmavo_path.exists():
            pytest.skip("lojban-common not installed")

        cmavo_list = load_cmavo(cmavo_path)
        assert len(cmavo_list) > 500  # Should have many cmavo

    def test_load_rafsi(self):
        """Test loading rafsi mappings."""
        rafsi_path = Path("/usr/share/lojban/rafsi.txt")
        if not rafsi_path.exists():
            pytest.skip("lojban-common not installed")

        rafsi_map = load_rafsi(rafsi_path)
        assert len(rafsi_map) > 1000

        # Check known rafsi
        assert "kla" in rafsi_map
        assert rafsi_map["kla"].source == "klama"


class TestDictionaryIndex:
    """Test the bidirectional dictionary index."""

    @pytest.fixture
    def index(self):
        """Create a loaded dictionary index."""
        idx = DictionaryIndex()
        idx.load_all()
        return idx

    def test_lookup_lojban(self, index):
        """Test direct Lojban word lookup."""
        valsi = index.lookup_lojban("klama")
        assert valsi is not None
        assert valsi.word == "klama"

    def test_lookup_english(self, index):
        """Test English to Lojban lookup."""
        results = index.lookup_english("come")
        assert len(results) > 0
        # klama should be among the results for "come"
        words = [r.valsi.word for r in results]
        assert "klama" in words

    def test_search_auto(self, index):
        """Test auto-detection search."""
        # Lojban word
        results = index.search("prenu")
        assert len(results) > 0
        assert results[0].valsi.word == "prenu"

        # English word
        results = index.search("person")
        assert len(results) > 0

    def test_rafsi_lookup(self, index):
        """Test rafsi to source lookup."""
        source = index.lookup_rafsi("kla")
        assert source == "klama"

    def test_stats(self, index):
        """Test statistics generation."""
        stats = index.stats
        assert "total_words" in stats
        assert stats["total_words"] > 0
