"""Tatoeba parallel corpus loader for English-Lojban sentence pairs."""

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Optional


@dataclass
class SentencePair:
    """A parallel sentence pair from Tatoeba."""
    english_id: str
    english: str
    lojban_id: str
    lojban: str

    def __hash__(self):
        return hash((self.english_id, self.lojban_id))


def load_tatoeba(path: Path) -> list[SentencePair]:
    """Load sentence pairs from Tatoeba TSV export.

    Expected format (tab-separated):
    english_id  english_text  lojban_id  lojban_text

    Handles the format from tatoeba.org sentence pair downloads.
    """
    pairs = []

    with open(path, "r", encoding="utf-8") as f:
        # Try to detect format
        first_line = f.readline()
        f.seek(0)

        # Check if it's tab-separated
        if "\t" in first_line:
            reader = csv.reader(f, delimiter="\t")
        else:
            reader = csv.reader(f)

        for row in reader:
            if len(row) < 4:
                continue

            # Handle BOM if present
            english_id = row[0].lstrip("\ufeff").strip()
            english = row[1].strip()
            lojban_id = row[2].strip()
            lojban = row[3].strip()

            # Skip if either sentence is empty
            if not english or not lojban:
                continue

            # Skip header row if present
            if english_id.lower() in ("id", "english_id", "sentence_id"):
                continue

            pairs.append(SentencePair(
                english_id=english_id,
                english=english,
                lojban_id=lojban_id,
                lojban=lojban,
            ))

    return pairs


def iter_tatoeba(path: Path) -> Iterator[SentencePair]:
    """Iterate over sentence pairs without loading all into memory."""
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.reader(f, delimiter="\t")

        for row in reader:
            if len(row) < 4:
                continue

            english_id = row[0].lstrip("\ufeff").strip()
            english = row[1].strip()
            lojban_id = row[2].strip()
            lojban = row[3].strip()

            if not english or not lojban:
                continue

            if english_id.lower() in ("id", "english_id", "sentence_id"):
                continue

            yield SentencePair(
                english_id=english_id,
                english=english,
                lojban_id=lojban_id,
                lojban=lojban,
            )


def search_pairs(
    pairs: list[SentencePair],
    query: str,
    search_english: bool = True,
    search_lojban: bool = True,
    limit: int = 10,
) -> list[SentencePair]:
    """Search sentence pairs by substring match."""
    query = query.lower()
    results = []

    for pair in pairs:
        if len(results) >= limit:
            break

        matched = False
        if search_english and query in pair.english.lower():
            matched = True
        if search_lojban and query in pair.lojban.lower():
            matched = True

        if matched:
            results.append(pair)

    return results


def filter_by_word(pairs: list[SentencePair], word: str) -> list[SentencePair]:
    """Filter pairs that contain a specific Lojban word."""
    word = word.lower()
    return [p for p in pairs if word in p.lojban.lower().split()]
