"""Bidirectional dictionary index for Lojban ↔ English lookups."""

import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from .models import Valsi, Gismu, Cmavo, Rafsi, WordType
from .loaders import (
    load_gismu,
    load_cmavo,
    load_rafsi,
    load_jbovlaste,
    load_noralujv,
    load_engdict,
    DEFAULT_GISMU_PATH,
    DEFAULT_CMAVO_PATH,
    DEFAULT_RAFSI_PATH,
)


@dataclass
class SearchResult:
    """A single search result with relevance score."""
    valsi: Valsi
    score: float
    match_type: str  # 'exact', 'glossword', 'keyword', 'definition', 'stem'

    def __lt__(self, other):
        return self.score > other.score  # Higher score = better match


class DictionaryIndex:
    """Bidirectional index for Lojban vocabulary lookup.

    Supports:
    - Lojban → English (direct lookup)
    - English → Lojban (reverse lookup via glosswords, keywords, definitions)
    - Rafsi → source gismu
    - Stemmed English lookups
    """

    def __init__(self):
        # Primary storage: word -> Valsi
        self._lojban_index: dict[str, Valsi] = {}

        # Reverse indexes: English term -> list of (Valsi, match_type)
        self._glossword_index: dict[str, list[Valsi]] = defaultdict(list)
        self._keyword_index: dict[str, list[Valsi]] = defaultdict(list)
        self._stem_index: dict[str, list[Valsi]] = defaultdict(list)

        # Rafsi lookup
        self._rafsi_index: dict[str, Rafsi] = {}

        # Selmaho (grammar class) index
        self._selmaho_index: dict[str, list[Valsi]] = defaultdict(list)

    def load_all(
        self,
        gismu_path: Path = DEFAULT_GISMU_PATH,
        cmavo_path: Path = DEFAULT_CMAVO_PATH,
        rafsi_path: Path = DEFAULT_RAFSI_PATH,
        jbovlaste_path: Optional[Path] = None,
        noralujv_path: Optional[Path] = None,
        engdict_path: Optional[Path] = None,
    ) -> "DictionaryIndex":
        """Load all dictionary sources and build indexes.

        Args:
            gismu_path: Path to gismu.txt (default: /usr/share/lojban/gismu.txt)
            cmavo_path: Path to cmavo.txt (default: /usr/share/lojban/cmavo.txt)
            rafsi_path: Path to rafsi.txt (default: /usr/share/lojban/rafsi.txt)
            jbovlaste_path: Optional path to jbovlaste-en.xml for richer data
            noralujv_path: Optional path to NORALUJV.txt for lujvo definitions
            engdict_path: Optional path to ENGDICT.GIS for English keywords
        """

        # Load from lojban-common files
        if gismu_path.exists():
            for gismu in load_gismu(gismu_path):
                self._add_valsi(gismu)

        if cmavo_path.exists():
            for cmavo in load_cmavo(cmavo_path):
                self._add_valsi(cmavo)

        if rafsi_path.exists():
            self._rafsi_index = load_rafsi(rafsi_path)

        # Load from jbovlaste XML (richer data, may override some entries)
        if jbovlaste_path and jbovlaste_path.exists():
            for valsi in load_jbovlaste(jbovlaste_path):
                self._add_valsi(valsi, override=True)

        # Load lujvo definitions from NORALUJV.txt
        if noralujv_path and noralujv_path.exists():
            for lujvo in load_noralujv(noralujv_path):
                # Only add if not already present (jbovlaste takes priority)
                if lujvo.word.lower() not in self._lojban_index:
                    self._add_valsi(lujvo)

        # Enhance entries with additional English keywords from ENGDICT
        if engdict_path and engdict_path.exists():
            for lojban_word, keywords in load_engdict(engdict_path):
                valsi = self._lojban_index.get(lojban_word.lower())
                if valsi:
                    for kw in keywords:
                        normalized = self._normalize_english(kw)
                        if normalized and normalized not in [
                            self._normalize_english(k) for k in valsi.keywords
                        ]:
                            valsi.keywords.append(kw)
                            # Also add to keyword index
                            if valsi not in self._keyword_index[normalized]:
                                self._keyword_index[normalized].append(valsi)

        return self

    def _add_valsi(self, valsi: Valsi, override: bool = False) -> None:
        """Add a valsi to all relevant indexes."""
        word = valsi.word.lower()

        # Add to primary index
        if override or word not in self._lojban_index:
            # If overriding and existing is a Gismu, preserve place structure
            existing = self._lojban_index.get(word)
            if override and existing and isinstance(existing, Gismu):
                # Keep the Gismu with its place structure, but update other fields
                if valsi.glosswords:
                    existing.glosswords = valsi.glosswords
                if valsi.keywords:
                    existing.keywords = valsi.keywords
                if valsi.notes:
                    existing.notes = valsi.notes
                # Keep definition if jbovlaste has richer one
                if valsi.definition and len(valsi.definition) > len(existing.definition):
                    existing.definition = valsi.definition
                valsi = existing  # Use the merged Gismu
            self._lojban_index[word] = valsi

        # Index by glosswords
        for gw in valsi.glosswords:
            normalized = self._normalize_english(gw)
            if normalized and valsi not in self._glossword_index[normalized]:
                self._glossword_index[normalized].append(valsi)

            # Also index stemmed form
            stemmed = self._stem_english(normalized)
            if stemmed and stemmed != normalized:
                if valsi not in self._stem_index[stemmed]:
                    self._stem_index[stemmed].append(valsi)

        # Index by keywords
        for kw in valsi.keywords:
            normalized = self._normalize_english(kw)
            if normalized and valsi not in self._keyword_index[normalized]:
                self._keyword_index[normalized].append(valsi)

            stemmed = self._stem_english(normalized)
            if stemmed and stemmed != normalized:
                if valsi not in self._stem_index[stemmed]:
                    self._stem_index[stemmed].append(valsi)

        # Index by selmaho
        if valsi.selmaho:
            if valsi not in self._selmaho_index[valsi.selmaho]:
                self._selmaho_index[valsi.selmaho].append(valsi)

    def lookup_lojban(self, word: str) -> Optional[Valsi]:
        """Look up a Lojban word directly.

        Handles period-prefix normalization for cmavo (attitudinals).
        E.g., 'ei' will also check '.ei', and '.ui' will also check 'ui'.
        """
        word = word.lower()

        # Try exact match first
        result = self._lojban_index.get(word)
        if result:
            return result

        # Try with/without period prefix for cmavo
        if word.startswith('.'):
            # Try without period
            result = self._lojban_index.get(word[1:])
        else:
            # Try with period prefix
            result = self._lojban_index.get('.' + word)

        return result

    def lookup_english(self, term: str, limit: int = 10) -> list[SearchResult]:
        """Look up English term and return matching Lojban words, ranked by relevance."""
        results: list[SearchResult] = []
        seen: set[str] = set()
        normalized = self._normalize_english(term)
        stemmed = self._stem_english(normalized)

        # Exact glossword match (highest score)
        for valsi in self._glossword_index.get(normalized, []):
            if valsi.word not in seen:
                results.append(SearchResult(valsi, score=100.0, match_type="glossword"))
                seen.add(valsi.word)

        # Exact keyword match
        for valsi in self._keyword_index.get(normalized, []):
            if valsi.word not in seen:
                results.append(SearchResult(valsi, score=80.0, match_type="keyword"))
                seen.add(valsi.word)

        # Stemmed match
        if stemmed and stemmed != normalized:
            for valsi in self._stem_index.get(stemmed, []):
                if valsi.word not in seen:
                    results.append(SearchResult(valsi, score=60.0, match_type="stem"))
                    seen.add(valsi.word)

        # Definition substring search (lower priority)
        if len(results) < limit:
            for valsi in self._lojban_index.values():
                if valsi.word in seen:
                    continue
                if normalized in valsi.definition.lower():
                    results.append(SearchResult(valsi, score=30.0, match_type="definition"))
                    seen.add(valsi.word)
                    if len(results) >= limit * 2:
                        break

        results.sort()
        return results[:limit]

    def lookup_rafsi(self, rafsi: str) -> Optional[str]:
        """Look up a rafsi and return the source gismu/cmavo."""
        r = self._rafsi_index.get(rafsi)
        return r.source if r else None

    def lookup_selmaho(self, selmaho: str) -> list[Valsi]:
        """Get all cmavo in a given grammar class (selmaho)."""
        return self._selmaho_index.get(selmaho.upper(), [])

    def search(self, query: str, limit: int = 10) -> list[SearchResult]:
        """Smart search: detect if query is Lojban or English and search accordingly."""
        query = query.strip()

        # If it looks like Lojban (contains apostrophe, or matches word patterns)
        if self._looks_lojban(query):
            valsi = self.lookup_lojban(query)
            if valsi:
                return [SearchResult(valsi, score=100.0, match_type="exact")]
            # Try as rafsi
            source = self.lookup_rafsi(query)
            if source:
                valsi = self.lookup_lojban(source)
                if valsi:
                    return [SearchResult(valsi, score=90.0, match_type="rafsi")]

        # Search as English
        return self.lookup_english(query, limit)

    def _looks_lojban(self, text: str) -> bool:
        """Heuristic to detect if text is likely Lojban."""
        text = text.lower()
        # Contains apostrophe (common in Lojban, rare in English single words)
        if "'" in text and len(text.split()) == 1:
            return True
        # Matches gismu pattern: CVCCV or CCVCV
        if re.match(r"^[bcdfgjklmnprstvxz][aeiou][bcdfgjklmnprstvxz]{2}[aeiou]$", text):
            return True
        # Matches cmavo pattern: V, CV, CVV, etc.
        if re.match(r"^\.?[bcdfgjklmnprstvxz]?[aeiou]'?[aeiou]?$", text):
            return True
        # Is in our index
        if text in self._lojban_index:
            return True
        return False

    @staticmethod
    def _normalize_english(text: str) -> str:
        """Normalize English text for indexing/searching."""
        # Lowercase, strip, remove extra whitespace
        text = text.lower().strip()
        text = re.sub(r"\s+", " ", text)
        # Remove parenthetical notes
        text = re.sub(r"\s*\([^)]*\)\s*", " ", text)
        return text.strip()

    @staticmethod
    def _stem_english(word: str) -> str:
        """Simple English stemmer (Porter-lite).

        For full stemming, use NLTK or spaCy, but this handles common cases.
        """
        word = word.lower()

        # Common suffixes to remove
        suffixes = [
            ("ingly", ""),
            ("edly", ""),
            ("ness", ""),
            ("ment", ""),
            ("tion", ""),
            ("sion", ""),
            ("able", ""),
            ("ible", ""),
            ("ful", ""),
            ("less", ""),
            ("ing", ""),
            ("ed", ""),
            ("er", ""),
            ("est", ""),
            ("ly", ""),
            ("es", ""),
            ("s", ""),
        ]

        for suffix, replacement in suffixes:
            if word.endswith(suffix) and len(word) > len(suffix) + 2:
                return word[:-len(suffix)] + replacement

        return word

    def __len__(self) -> int:
        return len(self._lojban_index)

    def __contains__(self, word: str) -> bool:
        return word.lower() in self._lojban_index

    @property
    def stats(self) -> dict[str, int]:
        """Return statistics about the loaded dictionary."""
        type_counts = defaultdict(int)
        for valsi in self._lojban_index.values():
            type_counts[valsi.word_type.name] += 1

        return {
            "total_words": len(self._lojban_index),
            "glosswords_indexed": len(self._glossword_index),
            "keywords_indexed": len(self._keyword_index),
            "stems_indexed": len(self._stem_index),
            "rafsi": len(self._rafsi_index),
            "selmaho_classes": len(self._selmaho_index),
            **dict(type_counts),
        }
