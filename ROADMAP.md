# Lojban Toolkit Development Roadmap

## Project Vision

Build a comprehensive offline Python toolkit for Lojban language processing to:
1. Learn Lojban through the toolkit development process
2. Consolidate scattered Lojban software into locally-executable Python
3. Test hypothesis: Lojban text (logically unambiguous) could improve NLI model performance similar to explicit first-order logic training

## Phase Status

### ✅ Phase 0: Dictionary Foundation (COMPLETED)
**Status:** 7,500+ words indexed (with NORALUJV lujvo), 8 tests passing

**Implemented:**
- `dictionary/models.py`: Valsi, Gismu, Cmavo, Lujvo, Rafsi data classes with WordType enum
- `dictionary/loaders.py`: Fixed-width parsers for gismu.txt, cmavo.txt, rafsi.txt
- `dictionary/loaders.py`: jbovlaste XML parser with glosswords/keywords extraction
- `dictionary/loaders.py`: NORALUJV.txt lujvo loader (5,129 compound words)
- `dictionary/loaders.py`: ENGDICT.GIS English keyword enhancement
- `dictionary/index.py`: DictionaryIndex with bidirectional lookup

**Data Sources:**
- `/usr/share/lojban/` system files (lojban-common package)
- jbovlaste XML export (checked paths: `./jbovlaste-en.xml`, `../jbovlaste-en.xml`)
- NORALUJV.txt: Lujvo definitions with rafsi components
- ENGDICT.GIS: Additional English→Lojban keyword mappings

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
- **Attitudinal indicators:** UI/CAI (.ui, e'a, pei, cai) → INDICATOR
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
- 43 parser tests covering: basic parsing, gadri/name phrases, pronouns, tenses, quantifiers, connectives, relative clauses, tanru, SE conversion, fragments, indicators, API helpers

---

### ✅ Phase 3: Grammar Checking & Autocorrect (COMPLETED)
**Status:** All features implemented and tested

**Implemented:**
- `parser/validator.py`: Grammar validation with issue detection
- `morphology/spelling.py`: Levenshtein edit distance for typo detection
- Auto-correction for unambiguous single-edit typos
- `cli.py`: `check` command with color-coded output

**Features:**
- **Spelling suggestions**: Unknown words matched against dictionary within edit distance 2
- **Auto-correction**: Unambiguous single-edit typos corrected automatically
- **Place structure validation**: Warns about excess arguments for known selbri
- **Parse error detection**: Maps camxes errors to user-friendly messages
- **JSON output**: `--json` flag for tooling integration

**CLI Usage:**
```bash
lojban check "mi klama lo zarci"        # Validate sentence
lojban check "mi xlama" --json          # JSON output with suggestions
lojban check "mi klama lo zarci lo zdani lo nenri" -w  # Warn about unfilled places
```

---

### ✅ Phase 4: Interactive Exercises (COMPLETED)
**Status:** Full exercise system with spaced repetition

**Implemented:**
- `exercises/generator.py`: Exercise generation from Tatoeba corpus
- `exercises/checker.py`: Answer validation with fuzzy matching
- `exercises/progress.py`: Spaced repetition with vocabulary tranches
- `cli.py`: `practice` command group with interactive sessions

**Exercise Types:**
- Translation (Lojban→English, English→Lojban)
- Fill-in-the-blank (sumti, selbri)
- Multiple choice
- Word order reconstruction

**Features:**
- Timed responses with performance tracking
- Vocabulary tranches (progressive unlocking)
- Spaced repetition algorithm (SM-2 inspired)
- Progress persistence (~/.lojban_toolkit/progress.json)
- Pause menu with hints and definitions
- Struggling word identification

**CLI Usage:**
```bash
lojban practice start                    # Mixed exercises
lojban practice start -t translation -d 2  # Type and difficulty
lojban practice start --review           # Focus on due words
lojban practice stats                    # View progress
lojban practice tranches                 # View vocabulary levels
lojban practice unlock 3                 # Unlock new tranche
lojban practice tranche 1                # View tranche details
```

---

## Phase 5: Text-to-Speech (IN PROGRESS)

**Status:** Proof-of-concept complete (`demo_tts.py`), needs productionization

**Goals:**
- Pronounce Lojban text correctly via CLI
- Support multiple TTS backends with graceful fallback
- Enable audio output to speakers or WAV files
- Integrate with practice module for audio exercises

**Current State (POC):**
- `demo_tts.py`: Working demo using espeak-ng phonemization + Piper synthesis
- Lojban phonemes correctly generated via `piper_phonemize.phonemize_espeak(text, 'jbo')`
- Audio playback and WAV saving functional
- **Issue:** Hard-coded paths to external venv/models, not redistributable

**Required Implementation:**

### Task 5.1: TTS Module Architecture
```
lojban_toolkit/
  tts/
    __init__.py      # get_engine() factory
    engine.py        # TTSEngine base class
    espeak.py        # EspeakEngine (fallback)
    piper.py         # PiperEngine (optional, higher quality)
```

### Task 5.2: espeak-ng Backend (Required)
- Direct `espeak-ng -v jbo` output (no Piper dependency)
- Output to speakers: `espeak-ng -v jbo "mi klama"`
- Output to WAV: `espeak-ng -v jbo -w output.wav "mi klama"`
- Dependency: `apt install espeak-ng espeak-ng-data-jbo`
- Detect availability at runtime, raise helpful error if missing

### Task 5.3: Piper Backend (Optional)
- Use piper-tts + piper-phonemize packages
- Lojban phonemes via espeak-ng, synthesis via Piper voice model
- Configurable voice model path (no hardcoded paths)
- Auto-detect if piper packages installed
- Graceful fallback to espeak if Piper unavailable

### Task 5.4: CLI Integration
```bash
lojban say "mi klama lo zarci"           # Speak to default audio
lojban say "coi" -o hello.wav            # Save to WAV file
lojban say "mi prami do" --backend piper # Force Piper backend
lojban say "xu do djica" --rate 0.8      # Slower for learning
```

### Task 5.5: Practice Module Integration
```bash
lojban practice start --speak            # Read Lojban aloud
lojban practice start -s -t translation  # Audio for translation exercises
```
- Read Lojban text in exercises aloud
- Optional: Read correct answers after response

**Dependencies:**
- **Required:** espeak-ng with jbo data (`apt install espeak-ng espeak-ng-data-jbo`)
- **Optional:** piper-tts, piper-phonemize, ONNX voice model

**Success Criteria:**
- `lojban say` works on fresh install with only espeak-ng
- Piper backend auto-detected when available
- No hard-coded system paths
- `--speak` flag works in practice sessions

---

## Phase 6: Cleanup, Packaging & v1.0 Distribution (PLANNED)

**Goals:**
- Remove external file dependencies for core functionality
- Single redistributable dictionary resource
- pip/wheel distribution format
- Comprehensive documentation

**Tasks:**

### Task 6.1: Dictionary Resource Bundling
- Bundle dictionary data into package (gismu, cmavo, rafsi, lujvo)
- Use `importlib.resources` for package data access
- Optional: Compressed SQLite or pickle for faster loading
- Fallback to system lojban-common if bundled data missing

### Task 6.2: Corpus Handling
- Tatoeba corpus optional (not bundled due to size)
- Clear error messages when corpus not found
- Document how to download and configure corpus path
- Environment variable or config file for corpus location

### Task 6.3: Packaging
- `pyproject.toml` with proper metadata
- Entry points for `lojban` CLI command
- Optional dependencies: `[nlp]`, `[tts]`, `[dev]`
- Build wheel: `python -m build`
- Test installation: `pip install dist/*.whl`

### Task 6.4: Documentation
- README with quickstart
- CLI command reference
- API documentation for library usage
- Example scripts
- Contributing guide

### Task 6.5: Release Checklist
- Version bump to 1.0.0
- Changelog
- GitHub release with wheel artifact
- PyPI upload (optional)

**Success Criteria:**
- `pip install lojban-toolkit` works on clean system
- Core commands work without external file dependencies
- Clear documentation for optional features

---

## Phase 7: Speech-to-Text (PLANNED)

**Goals:**
- Transcribe spoken Lojban to text
- Handle low-resource language challenges
- Real-time pronunciation feedback

**Proposed Implementation:**
- Whisper fine-tuning on Lojban corpus
  - Base model: whisper-small or whisper-medium
  - Training data: Synthetic TTS audio (from Phase 5) + any available Lojban recordings
- `stt/transcriber.py`: Wrapper for fine-tuned Whisper model
- `cli.py`: `listen` command with microphone input

**Research Items:**
- Existing Lojban audio datasets (likely minimal)
- Synthetic data quality from espeak-ng for training
- Fine-tuning compute requirements (GPU hours)
- Evaluation metrics for low-resource STT
- Phoneme-level vs word-level recognition

**Dependencies:**
- whisper (OpenAI) or faster-whisper
- PyAudio or sounddevice for microphone input
- GPU recommended for training, CPU inference possible

---

## Phase 8: Semantic Parsing & NLI Experiments (PLANNED)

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

**Target Metrics:**
- Fine-tune NLI model on SNLI + Lojban translations
- Measure: ≥2% accuracy improvement over English-only baseline
- Compare: Lojban vs. FOL annotations (from FOLIO dataset)

---

## Technical Debt & Known Issues

### ✅ RESOLVED: Parser Limitations
- **Previous:** SimpleLojbanParser limited to ~80% of grammar
- **Current:** Full PEG grammar via camxes-py fork
- All grammar features now supported: quantifiers, connectives, relative clauses, complex tanru, attitudinals

### ✅ RESOLVED: camxes-py Compatibility
- **Previous:** camxes-py incompatible with Python 3.11+ / parsimonious 0.11
- **Current:** Fixed via forked camxes-py v0.10.1
- PR-ready branch: `fix/parsimonious-0.11-python3.11-compat`

### CamxesTransformer Coverage
- Extracts key structures (BRIDI, SUMTI, SELBRI, INDICATOR, etc.) but not all grammar detail
- Some advanced features (numbered places fa/fe/fi) present in raw output but not yet transformed to ParseNode
- Enhancement: Expand transformer as needs arise

### External File Dependencies
- Dictionary loading requires either bundled data or lojban-common package
- Tatoeba corpus required for exercise generation
- TTS requires espeak-ng with jbo data
- **Mitigation:** Phase 6 will bundle core dictionary data

### Performance
- First parse is slow (~10s) due to PEG grammar loading
- Subsequent parses are fast (grammar cached)
- Acceptable for CLI/interactive use; may need optimization for batch processing

---

## Measurement & Success Criteria

### ✅ Phase 2 (COMPLETED)
- ✅ Parse 100% of valid Lojban via full PEG grammar
- ✅ Handle cmevla (name words) correctly
- ✅ Assign sumti roles (x1, x2, x3) properly
- ✅ Support quantifiers, connectives, relative clauses
- ✅ Extract attitudinal indicators (UI/CAI)
- ✅ Test coverage: 43 parser tests passing

### ✅ Phase 3 (COMPLETED)
- ✅ Suggest correct selbri for typos within edit distance 2
- ✅ Auto-correct unambiguous single-edit typos
- ✅ Validate place structure against dictionary definitions
- ✅ CLI `check` command with JSON output

### ✅ Phase 4 (COMPLETED)
- ✅ Generate exercises from Tatoeba corpus
- ✅ Support 5+ exercise types (translation, fill-blank, multiple-choice, word-order, mixed)
- ✅ Track user progress with spaced repetition algorithm
- ✅ Vocabulary tranches with progressive unlocking

### Phase 5 Target
- `lojban say` command with espeak-ng backend
- Optional Piper backend for higher quality
- Output to speakers or WAV file
- `--speak` flag in practice sessions

### Phase 6 Target
- pip-installable wheel with bundled dictionary
- Works on fresh system without external files
- Documentation complete

---

## Development Notes

### Current Working State (2025-11-25)
- 10 commits on master branch
- 65+ tests passing (dictionary/morphology + parser)
- CLI functional: explode, search, define, classify, examples, stats, parse, check, practice
- Full PEG parser working via forked camxes-py
- Interactive exercise system with spaced repetition
- Grammar validation with auto-correction

### Recent Commits
```
a4499d1 Add loaders for NORALUJV.txt and ENGDICT.GIS dictionary resources
f0397fa Add Lojban TTS proof-of-concept demo
20e691c Add interactive exercise system with spaced repetition (Phase 4)
5977295 Add attitudinal indicator (UI/CAI) extraction to parser
c399453 Add grammar validation and CLI check command (Phase 3)
75a8435 Add auto-correction for unambiguous single-edit typos
e335d42 Add spelling suggestions with edit distance (Phase 3.2)
```

### Next Immediate Steps (Phase 5)
1. Create `tts/` module with engine abstraction
2. Implement espeak-ng backend
3. Add `lojban say` CLI command
4. Optional: Piper backend integration
5. Add `--speak` flag to practice commands

### External Resources Referenced
- Official Lojban PEG: https://github.com/lojban/ilmentufa/blob/master/lojban.peg
- camxes-py: https://github.com/lojban/camxes-py
- jbovlaste: https://jbovlaste.lojban.org/
- Tatoeba: https://tatoeba.org/en/downloads
- FOLIO dataset: https://github.com/yale-nlp/FOLIO
- espeak-ng: https://github.com/espeak-ng/espeak-ng (has `jbo` voice)
- Piper TTS: https://github.com/rhasspy/piper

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
- **TTS Strategy:** espeak-ng as required backend, Piper as optional upgrade
  - Rationale: espeak-ng available on all Linux systems, Piper requires additional setup
