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

**parser/** - Full PEG grammar parsing via camxes-py with clean ParseNode output
- `parse_tree.py`: Data structures (ParseNode, ParseResult, NodeType enum)
- `transform.py`: CamxesTransformer converts camxes-py nested lists to ParseNode trees
- Uses forked camxes-py (v0.10.1) with Python 3.11+ / parsimonious 0.11 compatibility
- Supports full Lojban grammar: quantifiers, connectives, relative clauses, complex tanru
- Builds ParseNode trees with role assignment (x1, x2, x3...) and dictionary integration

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
```python
from lojban_toolkit.parser import parse, NodeType

result = parse("mi klama lo zarci")
if result.success:
    for bridi in result.tree.children:
        for child in bridi.children:
            print(f"{child.role}: {child.text} ({child.node_type.name})")
# x1: mi (SUMTI)
# SELBRI: klama (SELBRI)
# x2: lo zarci (GADRI_PHRASE)
```
- CamxesTransformer walks camxes-py nested lists, extracts structure
- Assigns roles (x1, x2, x3...) based on position relative to selbri
- ParseNode.find_all() and find_first() for tree traversal
- result.raw contains original camxes output for advanced use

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

## Parser Notes

The parser uses camxes-py (forked) for full PEG grammar support:
- Parses all valid Lojban including quantifiers, connectives, relative clauses
- CamxesTransformer extracts key structures but doesn't expose all grammar detail
- Empty/whitespace input parses as valid empty text (per camxes grammar)
- First parse is slow (~10s) due to grammar loading; subsequent parses are fast
- For raw camxes output access: `result.raw`

## Testing Notes

- Tests use lojban-common system files, so `sudo apt install lojban-common` is required
- Dictionary tests verify gismu.txt loading (expect ~1450 entries), cmavo lookup, rafsi→source mapping
- Morphology tests check classification confidence thresholds, lujvo decomposition with y-hyphens
- Parser tests (43 tests): basic parsing, gadri/name phrases, pronouns, tenses, quantifiers, connectives, relative clauses, tanru, SE conversion, fragments
- Parser tests take ~2.5 minutes due to grammar loading on first parse

## Future Phases (Roadmap Context)

- Phase 3: Grammar checking, autocorrect using edit distance
- Phase 4: Interactive exercises with Tatoeba corpus
- Phase 5: TTS integration (espeak-ng has `jbo` voice)
- Phase 6: STT via Whisper fine-tuning
- Phase 7: Semantic parsing to FOL (first-order logic) for NLI experiments with yale-nlp/FOLIO dataset

## Important Conventions

- All Lojban text is lowercase internally (split_words() lowercases)
- Word classification uses phonotactic patterns, not dictionary presence
- `parse()` returns ParseResult with .success, .tree (ParseNode), .errors, .raw (camxes output)
- ParseNode has .node_type, .text, .children, .role (for sumti), .word_info (from dictionary)
- DictionaryIndex.lookup_english() uses simple Porter-lite stemming (not full NLP pipeline by default)
- CLI uses Rich library for colored output; _print_tree() handles ParseNode visualization
