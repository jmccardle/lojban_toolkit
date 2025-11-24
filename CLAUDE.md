# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Development Environment

Always work within the virtual environment:
```bash
source .venv/bin/activate
```

## Essential Commands

### Testing
```bash
# Run all tests
pytest tests/

# Run specific test file
pytest tests/test_dictionary.py

# Run with verbose output
pytest tests/ -v

# Run specific test
pytest tests/test_dictionary.py::TestDictionaryIndex::test_lookup_lojban
```

### Development
```bash
# Install in editable mode
pip install -e .

# With NLP features (spaCy)
pip install -e ".[nlp]"

# With dev dependencies
pip install -e ".[dev]"

# Run CLI command
lojban parse "mi klama lo zarci"
```

### Linting (future)
```bash
# Ruff is configured but not yet integrated into workflow
ruff check .
ruff format .
```

## Architecture Overview

### Core Modules

**dictionary/** - Bidirectional Lojban↔English lookup
- `models.py`: Data classes (Valsi, Gismu, Cmavo, Rafsi) and WordType enum
- `loaders.py`: Parsers for fixed-width dictionary files and jbovlaste XML
- `index.py`: DictionaryIndex class with stemming-based English lookup and Lojban lookup via word keys

**morphology/** - Word classification and tokenization
- `classifier.py`: Pattern-based classification (GISMU/CMAVO/LUJVO/FUHIVLA/CMEVLA) using phonotactic rules
- `decompose.py`: Lujvo (compound word) decomposition into rafsi chains, and Lojban text tokenization

**parser/** - Simplified sentence parser (not full PEG)
- `simple.py`: SimpleLojbanParser handles common patterns: bridi (x1 selbri x2 x3...), gadri phrases (lo/le + selbri), name phrases (la + cmevla), abstractors (nu/ka + bridi), tenses, tanru
- Builds ParseNode trees with NodeType enum (TEXT, BRIDI, SELBRI, SUMTI, GADRI_PHRASE, NAME_PHRASE, CMEVLA, ABSTRACTION, etc.)
- Key insight: `la` takes cmevla (names ending in consonants), while `lo`/`le` take selbri (brivla)

**corpus/** - Parallel text corpus
- `tatoeba.py`: Loads Tatoeba TSV format (English↔Lojban sentence pairs) for example searches

**cli.py** - Rich-formatted terminal interface with commands: explode, search, define, classify, examples, stats, parse

### Data Dependencies

The toolkit expects these external resources:

1. **lojban-common package** (system-wide):
   - `/usr/share/lojban/gismu.txt` - 1450 root words (fixed-width format)
   - `/usr/share/lojban/cmavo.txt` - structure words with selmaho classes
   - `/usr/share/lojban/rafsi.txt` - affixes for compound formation

2. **jbovlaste XML** (optional, checked paths):
   - `/home/john/Development/lojban_tech/jbovlaste-en.xml`
   - `./jbovlaste-en.xml`
   - `../jbovlaste-en.xml`
   - Provides richer definitions, glosswords, notes

3. **Tatoeba corpus** (optional):
   - Default: `/home/john/Development/lojban_tech/Sentence pairs in English-Lojban - 2025-11-24.tsv`
   - TSV format: eng_id, english_text, jbo_id, lojban_text

### Key Design Patterns

**Dictionary Index Loading:**
```python
index = DictionaryIndex()
index.load_all(jbovlaste_path=Path("jbovlaste-en.xml"))
# Merges gismu/cmavo/rafsi from system files + jbovlaste XML
# Builds _lojban_index (word → Valsi) and _english_index (stem → [Valsi])
```

**Morphological Classification:**
The classifier uses phonotactic rules, not dictionary lookup:
- GISMU: CVCCV or CCVCV patterns (e.g., "klama")
- CMAVO: short structure words, often with apostrophes (e.g., "lo", "le", "la'i")
- CMEVLA: names ending in consonants (e.g., "kris", ".bab.")
- LUJVO: compounds with valid rafsi chains (e.g., "brivla" = bri+vla)
- FUHIVLA: loanwords with consonant clusters (e.g., "kompjuter")

**Parser Structure:**
- Recursive descent with explicit word list consumption: `(ParseNode, remaining_words)`
- Handles elidable terminators (ku, kei, vau) but doesn't require them
- Sumti role assignment (x1, x2, x3...) tracks place structure during bridi parsing
- NAME_PHRASE vs GADRI_PHRASE distinction based on cmevla detection

## Lojban-Specific Concepts

**Selbri** = predicate (verb/relation), implemented by brivla (gismu, lujvo, fu'ivla)

**Sumti** = argument (noun phrase), can be:
- Pronouns (mi, do, ti, ta)
- Gadri phrases (lo/le + selbri)
- Name phrases (la + cmevla)
- Abstractions (nu/ka + bridi)

**Bridi** = sentence with selbri and optional sumti filling x1, x2, x3... places

**Rafsi** = affixes used in lujvo construction (e.g., "bri" from "bridi", "vla" from "valsi")

**Selmaho** = grammatical class for cmavo (e.g., "LA" for name descriptors, "NU" for abstractors)

## Parser Limitations

SimpleLojbanParser handles ~80% of common sentences but is NOT a full PEG implementation:
- No support for: connectives (logical AND/OR), relative clauses, numbered places (fa/fe/fi), quantifiers, complex tanru chains
- Tanru limited to 2-word compounds
- No grammar checking or error recovery (returns ParseResult with warnings/errors)
- For full grammar: see camxes-py (currently incompatible with Python 3.11+ due to parsimonious dependency issues)

## Testing Notes

- Tests use lojban-common system files, so `sudo apt install lojban-common` is required
- Dictionary tests verify gismu.txt loading (expect ~1450 entries), cmavo lookup, rafsi→source mapping
- Morphology tests check classification confidence thresholds, lujvo decomposition with y-hyphens
- No parser tests yet (Phase 2 just completed)

## Future Phases (Roadmap Context)

- Phase 3: Grammar checking, autocorrect using edit distance
- Phase 4: Interactive exercises with Tatoeba corpus
- Phase 5: TTS integration (espeak-ng has `jbo` voice)
- Phase 6: STT via Whisper fine-tuning
- Phase 7: Semantic parsing to FOL (first-order logic) for NLI experiments with yale-nlp/FOLIO dataset

## Important Conventions

- All Lojban text is lowercase internally (split_words() lowercases)
- Word classification uses phonotactic patterns, not dictionary presence
- Parser methods return `(Optional[ParseNode], remaining_words)` tuple
- DictionaryIndex.lookup_english() uses simple Porter-lite stemming (not full NLP pipeline by default)
- CLI uses Rich library for colored output; _print_tree() handles ParseNode visualization
