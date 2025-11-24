# Lojban Toolkit

Offline Python toolkit for Lojban language processing: dictionary lookup, morphology analysis, parallel corpus searching, and learning tools.

## Installation

```bash
# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install in development mode
pip install -e .

# For NLP features (English stemming via spaCy)
pip install -e ".[nlp]"
```

## Requirements

- Python 3.10+
- `lojban-common` package for dictionary data:
  ```bash
  sudo apt install lojban-common
  ```
- jbovlaste XML export (optional, for richer definitions):
  Download from https://jbovlaste.lojban.org/

## Usage

### CLI Commands

```bash
# Show word-by-word breakdown of a Lojban sentence
lojban explode "mi klama lo zarci"

# Show Lojban translations for English words
lojban explode -l en "I want to go to the store"

# Search dictionary (auto-detects language)
lojban search "want"
lojban search "klama"

# Full definition of a word
lojban define klama

# Classify word morphology
lojban classify brivla

# Find example sentences
lojban examples klama -n 5

# Show dictionary statistics
lojban stats
```

### Python API

```python
from lojban_toolkit.dictionary import DictionaryIndex
from lojban_toolkit.morphology import classify_word, split_words
from lojban_toolkit.corpus import load_tatoeba

# Load dictionary
index = DictionaryIndex().load_all()

# Look up Lojban word
valsi = index.lookup_lojban("klama")
print(valsi.definition)
print(valsi.glosswords)

# Search English → Lojban
results = index.lookup_english("go")
for r in results:
    print(f"{r.valsi.word}: {r.match_type}")

# Classify word type
result = classify_word("brivla")
print(result.word_class)  # LUJVO

# Tokenize Lojban text
words = split_words("mi klama lo zarci")

# Load parallel corpus
from pathlib import Path
pairs = load_tatoeba(Path("path/to/tatoeba.tsv"))
```

## Project Structure

```
lojban_toolkit/
├── lojban_toolkit/
│   ├── dictionary/      # Loaders, models, bidirectional index
│   ├── morphology/      # Word classification, lujvo decomposition
│   ├── corpus/          # Tatoeba parallel corpus
│   ├── parser/          # (Phase 2) PEG grammar parser
│   └── cli.py           # Command-line interface
├── tests/
└── data/                # Symlinks to dictionary files
```

## Roadmap

- [x] Phase 0: Dictionary loading and indexing
- [x] Phase 1: English stemming and reverse lookup
- [ ] Phase 2: PEG parser (parsimonious)
- [ ] Phase 3: Grammar checking and autocorrect
- [ ] Phase 4: Interactive exercises
- [ ] Phase 5: TTS (espeak-ng/Piper)
- [ ] Phase 6: STT (Whisper fine-tuning)
- [ ] Phase 7: Semantic parsing (FOL output)

## Data Sources

- `/usr/share/lojban/` - gismu.txt, cmavo.txt, rafsi.txt (from lojban-common)
- jbovlaste XML - https://jbovlaste.lojban.org/
- Tatoeba - https://tatoeba.org/en/downloads

## License

MIT
