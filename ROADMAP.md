# Lojban Toolkit Development Roadmap

## Project Vision

Build a comprehensive offline Python toolkit for Lojban language processing to:
1. Learn Lojban through the toolkit development process
2. Consolidate scattered Lojban software into locally-executable Python
3. Test hypothesis: Lojban text (logically unambiguous) could improve NLI model performance similar to explicit first-order logic training

## Phase Status

### ✅ Phase 0: Dictionary Foundation (COMPLETED)
**Status:** 17,018 words indexed, 8 tests passing

**Implemented:**
- `dictionary/models.py`: Valsi, Gismu, Cmavo, Rafsi data classes with WordType enum
- `dictionary/loaders.py`: Fixed-width parsers for gismu.txt, cmavo.txt, rafsi.txt
- `dictionary/loaders.py`: jbovlaste XML parser with glosswords/keywords extraction
- `dictionary/index.py`: DictionaryIndex with bidirectional lookup

**Data Sources:**
- `/usr/share/lojban/` system files (lojban-common package)
- jbovlaste XML export (checked paths: `/home/john/Development/lojban_tech/jbovlaste-en.xml`, `./jbovlaste-en.xml`, `../jbovlaste-en.xml`)

### ✅ Phase 1: English Stemming & Reverse Lookup (COMPLETED)
**Status:** 14 tests passing

**Implemented:**
- `dictionary/index.py`: Simple Porter-lite stemming for English→Lojban lookup
- `dictionary/index.py`: `lookup_english()` method with match scoring
- `cli.py`: `explode` command with auto-language detection
- `cli.py`: `search` command with match type display

**CLI Commands:**
```bash
lojban explode "mi klama lo zarci"           # Lojban → English breakdown
lojban explode -l en "I go to the store"     # English → Lojban lookup
lojban search "want"                         # Auto-detect search
lojban define klama                          # Full definition
lojban stats                                 # Dictionary statistics
```

### ✅ Phase 1.5: Morphology & Corpus (COMPLETED)
**Status:** All 22 tests passing

**Implemented:**
- `morphology/classifier.py`: Pattern-based word classification (GISMU/CMAVO/LUJVO/FUHIVLA/CMEVLA)
- `morphology/decompose.py`: Lujvo decomposition into rafsi chains
- `morphology/decompose.py`: Lojban text tokenization with `split_words()`
- `corpus/tatoeba.py`: Parallel corpus loader for English↔Lojban sentence pairs
- `cli.py`: `classify` command for morphological analysis
- `cli.py`: `examples` command for corpus search

**Key Algorithms:**
- Valid consonant pairs: 88 legal initial/medial pairs for morphology checking
- CVCCV/CCVCV patterns for gismu detection
- Confidence scoring based on pattern matching

**Data Source:**
- Tatoeba TSV: `/home/john/Development/lojban_tech/Sentence pairs in English-Lojban - 2025-11-24.tsv`

### ✅ Phase 2: Full PEG Parser with ParseNode Output (COMPLETED)
**Status:** Full Lojban grammar support via camxes-py, 43 parser tests passing

**Implemented:**
- `parser/parse_tree.py`: Data structures (ParseNode, ParseResult, NodeType enum)
- `parser/transform.py`: CamxesTransformer converts camxes-py output to ParseNode trees
- Uses forked camxes-py v0.10.1 with Python 3.11+ / parsimonious 0.11 compatibility
- `cli.py`: `parse` command with tree visualization and JSON output

**Architecture:**
```
camxes_py.parse(text)          # Full PEG grammar (community standard)
       ↓
CamxesTransformer.transform()  # Extract structure from nested lists
       ↓
ParseNode tree                 # Clean output with roles, dictionary info
```

**Parsing Capabilities (Full Grammar):**
- Basic bridi: `[sumti]* selbri [sumti]*` with proper role assignment (x1, x2, x3...)
- Gadri phrases: `lo/le + selbri` → GADRI_PHRASE
- Name phrases: `la + cmevla` → NAME_PHRASE
- Pronouns: mi, do, ti, ta, ri, zo'e, ko, ma, da, etc.
- Tenses: pu/ca/ba (past/present/future) → TENSE
- Abstractors: nu/ka/ni/du'u + bridi → ABSTRACTION
- SE conversion: se/te/ve/xe place reordering
- **Quantifiers:** ro (all), su'o (some), numbers → QUANTIFIER
- **Connectives:** .e, .a, je, ja (logical AND/OR) → CONNECTIVE
- **Relative clauses:** poi, noi → RELATIVE_CLAUSE
- Complex tanru: unlimited chains
- Terminators: ku, kei, vau (elidable)
- Sentence fragments: parsed as BRIDI with sumti only

**camxes-py Compatibility Fix (2025-11-25):**
- Issue: camxes-py required parsimonious==0.8.1 (uses deprecated `getargspec`)
- Root causes identified:
  1. `LazyReference` missing `_eq_check_cycles()` method (parsimonious 0.10+)
  2. `Quantifier` base class missing `NODE_TYPE` attribute (parsimonious 0.10+)
  3. `six.text_type` usage in grammar.py
- Solution: Forked camxes-py with 3 minimal patches (+25/-3 lines)
- Fork: `git@github.com:jmccardle/camxes-py.git` branch `fix/parsimonious-0.11-python3.11-compat`
- Result: Full PEG grammar working with Python 3.11+ and parsimonious 0.11

**Example Parse:**
```python
from lojban_toolkit.parser import parse, NodeType

result = parse("ro prenu cu morta")  # "All people are mortal"
# result.tree:
#   TEXT
#     BRIDI: "ro prenu cu morta"
#       x1: SUMTI "ro prenu" [QUANTIFIER "ro", SELBRI "prenu"]
#       SELBRI: "morta"
```

**Test Coverage:**
- 43 parser tests covering: basic parsing, gadri/name phrases, pronouns, tenses, quantifiers, connectives, relative clauses, tanru, SE conversion, fragments, API helpers
- 65 total tests passing (22 dictionary/morphology + 43 parser)

---

## Phase 3: Grammar Checking & Autocorrect (IN PROGRESS)

**Goals:**
- Validate sentence structure against place structure requirements
- Detect common errors (missing terminators, invalid word order)
- Suggest corrections using edit distance for typos
- Provide helpful feedback for learners

**Concrete Tasks:**

### Task 3.1: Place Structure Validation
- Extract place structure (x1, x2, x3...) from dictionary definitions
- Parse definitions to identify sumti slots ("x1 is a person", "x2 is destination")
- Warn when selbri used with too few/many arguments
- Files: `parser/validator.py`, extend `dictionary/models.py`

### Task 3.2: Spelling Suggestions
- Implement Levenshtein edit distance for Lojban morphology
- Handle apostrophe variations (e.g., `lo'e` vs `loe`)
- Suggest corrections for unknown words within edit distance 2
- Files: `morphology/spelling.py`

### Task 3.3: Parse Error Detection
- Detect incomplete structures (missing kei after nu, etc.)
- Identify invalid word sequences using camxes ParseError
- Map parser errors to user-friendly messages
- Files: `parser/validator.py`

### Task 3.4: CLI Integration
- `lojban check "sentence"`: Validate and show issues
- Color-coded output: errors (red), warnings (yellow), suggestions (blue)
- JSON output mode for tooling integration
- Files: `cli.py`

**Research Items:**
- Common learner error patterns from Tatoeba corpus analysis
- Place structure extraction regex patterns for dictionary definitions

---

## Phase 4: Interactive Exercises (PLANNED)

**Goals:**
- Translation drills (English ↔ Lojban)
- Fill-in-the-blank exercises for sumti/selbri
- Sentence building practice with instant feedback
- Progress tracking and spaced repetition

**Proposed Implementation:**
- `exercises/generator.py`: Create exercises from Tatoeba corpus
- `exercises/checker.py`: Validate user answers against parse trees
- `cli.py`: Interactive mode with Rich prompts
- Difficulty levels based on sentence complexity

**Data Preparation:**
- Categorize Tatoeba sentences by difficulty (word count, grammar features)
- Extract common word pairs for vocabulary drills
- Build test sets for selbri place structure practice

---

## Phase 5: Text-to-Speech (PLANNED)

**Goals:**
- Pronounce Lojban text correctly
- Support for emphasis and prosody markers
- Adjustable speech rate for learning

**Proposed Implementation:**
- Option A: espeak-ng integration (has built-in `jbo` voice)
  ```bash
  espeak-ng -v jbo "mi klama lo zarci"
  ```
- Option B: Piper TTS (train custom Lojban model if needed)
- `tts/engine.py`: Unified interface for TTS backends
- `cli.py`: `speak` command with audio playback

**Research Items:**
- espeak-ng `jbo` voice quality assessment
- Piper training requirements (corpus size, compute)
- Prosody marker support (.i, .a'o, .u'i)

---

## Phase 6: Speech-to-Text (PLANNED)

**Goals:**
- Transcribe spoken Lojban to text
- Handle low-resource language challenges
- Real-time pronunciation feedback

**Proposed Implementation:**
- Whisper fine-tuning on Lojban corpus
  - Base model: whisper-small or whisper-medium
  - Training data: Tatoeba audio (if available) + synthetic TTS
- `stt/transcriber.py`: Wrapper for fine-tuned Whisper model
- `cli.py`: `listen` command with microphone input

**Research Items:**
- Existing Lojban audio datasets
- Synthetic data quality from espeak-ng/Piper
- Fine-tuning compute requirements (GPU hours)
- Evaluation metrics for low-resource STT

---

## Phase 7: Semantic Parsing & NLI Experiments (PLANNED)

**Goals:**
- Convert Lojban sentences to First-Order Logic (FOL)
- Test hypothesis: Lojban text improves NLI model performance
- Explore Lojban as interlingua for machine translation

**Proposed Implementation:**
- `semantic/fol.py`: Parse tree → FOL converter
- `semantic/prolog.py`: FOL → Prolog for logical inference
- Experiment: Fine-tune encoder-only transformer (RoBERTa/DeBERTa) on:
  1. English NLI baseline (SNLI/MultiNLI)
  2. English + FOL annotations (yale-nlp/FOLIO dataset)
  3. English + Lojban translations
- Measure: NLI accuracy improvement from Lojban exposure

**Research Context:**
- yale-nlp/FOLIO dataset: 1,400+ FOL premises/conclusions for NLI
- Hypothesis: Lojban's unambiguous structure approximates FOL benefits
- Potential: Lojban as pivot language for low-resource MT

**FOL Mapping Examples:**
```
Lojban: "ro prenu cu morta"
FOL: ∀x (prenu(x) → morta(x))
English: "All persons are mortal"

Lojban: "su'o gerku cu blabi"
FOL: ∃x (gerku(x) ∧ blabi(x))
English: "Some dogs are white"
```

---

## Technical Debt & Known Issues

### ✅ RESOLVED: Parser Limitations
- **Previous:** SimpleLojbanParser limited to ~80% of grammar
- **Current:** Full PEG grammar via camxes-py fork
- All grammar features now supported: quantifiers, connectives, relative clauses, complex tanru

### ✅ RESOLVED: camxes-py Compatibility
- **Previous:** camxes-py incompatible with Python 3.11+ / parsimonious 0.11
- **Current:** Fixed via forked camxes-py v0.10.1
- PR-ready branch: `fix/parsimonious-0.11-python3.11-compat`

### CamxesTransformer Coverage
- Extracts key structures (BRIDI, SUMTI, SELBRI, etc.) but not all grammar detail
- Some advanced features (numbered places fa/fe/fi, complex attitudinals) present in raw output but not yet transformed to ParseNode
- Enhancement: Expand transformer as Phase 3+ needs arise

### Data Availability
- No public Lojban audio corpus for STT training
- Tatoeba has sentence pairs but limited audio
- Mitigation: Generate synthetic audio with espeak-ng for Whisper fine-tuning

### Performance
- First parse is slow (~10s) due to PEG grammar loading
- Subsequent parses are fast (grammar cached)
- Acceptable for CLI/interactive use; may need optimization for batch processing

---

## Measurement & Success Criteria

### Phase 2 (COMPLETED)
- ✅ Parse 100% of valid Lojban via full PEG grammar
- ✅ Handle cmevla (name words) correctly
- ✅ Assign sumti roles (x1, x2, x3) properly
- ✅ Support quantifiers, connectives, relative clauses
- ✅ Test coverage: 43 parser tests passing

### Phase 3 Target
- Detect 95%+ of missing terminators
- Suggest correct selbri for 70%+ of typos within edit distance 2
- Validate place structure against dictionary definitions

### Phase 4 Target
- Generate 1,000+ exercises from Tatoeba corpus
- Support 5+ exercise types (translation, fill-blank, sentence building)
- Track user progress with spaced repetition algorithm

### Phase 7 Target (Hypothesis Testing)
- Fine-tune NLI model on SNLI + Lojban translations
- Measure: ≥2% accuracy improvement over English-only baseline
- Compare: Lojban vs. FOL annotations (from FOLIO dataset)
- Publish: Findings on Lojban as training signal for NLI

---

## Development Notes

### Current Working State (2025-11-25)
- 3 commits on master branch
- 65 tests passing (22 dictionary/morphology + 43 parser)
- CLI functional: explode, search, define, classify, examples, stats, parse
- Full PEG parser working via forked camxes-py

### Next Immediate Steps (Phase 3)
1. Implement place structure validation using dictionary data
2. Add edit distance spelling suggestions for unknown words
3. Create `lojban check` CLI command with error highlighting

### External Resources Referenced
- Official Lojban PEG: https://github.com/lojban/ilmentufa/blob/master/lojban.peg
- camxes-py: https://github.com/lojban/camxes-py
- jbovlaste: https://jbovlaste.lojban.org/
- Tatoeba: https://tatoeba.org/en/downloads
- FOLIO dataset: https://github.com/yale-nlp/FOLIO
- espeak-ng: https://github.com/espeak-ng/espeak-ng (has `jbo` voice)

### Architecture Decisions
- **Parser Strategy:** Full PEG via camxes-py with ParseNode transformer
  - Rationale: Community-standard grammar, 100% coverage, clean output API
  - Trade-off: First parse slow (~10s), but cached thereafter
  - Decision: Worth it for full grammar support over simplified parser
- **Stemming:** Simple Porter-lite over spaCy dependency
  - Rationale: Minimize dependencies, "good enough" for dictionary lookup
  - Optional: spaCy available via `pip install -e ".[nlp]"` for future enhancements
- **Testing:** pytest with no mocking (integration tests against real dictionary files)
  - Rationale: Ensures loaders work with actual lojban-common package format
