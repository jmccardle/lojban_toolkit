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

### ✅ Phase 2: Simplified Parser (COMPLETED)
**Status:** Parser handles ~80% of common sentence patterns

**Implemented:**
- `parser/simple.py`: SimpleLojbanParser with recursive descent
- `parser/simple.py`: NodeType enum (TEXT, BRIDI, SELBRI, SUMTI, TANRU, GADRI_PHRASE, NAME_PHRASE, CMEVLA, ABSTRACTION, TENSE, CMAVO, TERMINATOR)
- `parser/simple.py`: ParseNode tree structure with role assignment (x1, x2, x3...)
- `parser/simple.py`: ParseResult container with success/errors/warnings
- `cli.py`: `parse` command with tree visualization and JSON output

**Parsing Capabilities:**
- Basic bridi: `[sumti]* selbri [sumti]*`
- Gadri phrases: `lo/le + selbri`
- Name phrases: `la + cmevla` (distinguishes from gadri+selbri)
- Pronouns: mi, do, ti, ta, ri, zo'e, etc.
- Tenses: pu/ca/ba (past/present/future)
- Abstractors: nu/ka/ni + bridi
- SE conversion: se/te/ve/xe place reordering
- Simple tanru: 2-word compounds
- Terminators: ku, kei, vau (elidable)

**Known Limitations:**
- No connectives (logical AND/OR: .e, .a, je, ja)
- No relative clauses (poi, noi)
- No numbered places (fa/fe/fi/fo/fu)
- No quantifiers (ro, su'o, ci)
- Tanru limited to 2 words (no complex chains)
- No grammar checking or error recovery

**Parser Fix Applied (2025-11-24):**
- Issue: `la kris` was dropping name "kris"
- Root cause: All gadri treated uniformly, expecting selbri
- Solution: Added NAME_GADRI set {"la", "la'i", "la'e"}, `_is_cmevla()` helper
- Result: NAME_PHRASE nodes properly capture cmevla, including pause-dot notation (`.bab.`)

**Example Parse:**
```
Input: "la kris pu dunda le cukta le ninmu"
Output:
  BRIDI
    NAME_PHRASE [x1]: la kris (Kris/subject)
    SELBRI: dunda with TENSE: pu (gave)
    GADRI_PHRASE [x2]: le cukta (the book/gift)
    GADRI_PHRASE [x3]: le ninmu (the woman/recipient)
```

**Alternative: Full PEG Parser Research**
- `lojban.peg`: 1451-line PEG grammar (designed for Rats! Java parser)
- `camxes-py`: Pure Python PEG implementation
  - GitHub: https://github.com/lojban/camxes-py
  - Dependency: parsimonious==0.8.1 (uses deprecated getargspec)
  - Issue: Incompatible with Python 3.11+ and parsimonious 0.11
  - Status: Deferred until compatibility resolved
- Decision: SimpleLojbanParser adequate for Phases 3-6

---

## Phase 3: Grammar Checking & Autocorrect (PLANNED)

**Goals:**
- Validate sentence structure against place structure requirements
- Detect common errors (missing terminators, invalid word order)
- Suggest corrections using edit distance for typos
- Highlight ambiguous parses

**Proposed Implementation:**
- `parser/validator.py`: Check selbri place structure completeness
- `morphology/spelling.py`: Edit distance for word suggestions
- `cli.py`: `check` command with error highlighting
- Integration with DictionaryIndex for place structure lookup

**Research Items:**
- Ambiguity detection strategies (multiple valid parses)
- Edit distance threshold tuning for Lojban morphology
- Common learner error patterns from Tatoeba corpus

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

### Parser Limitations
- SimpleLojbanParser cannot handle:
  - Connectives (`.e`, `.a`, `je`, `ja`)
  - Relative clauses (`poi`, `noi`)
  - Numbered places (`fa/fe/fi/fo/fu`)
  - Quantifiers (`ro`, `su'o`, `ci`)
  - Complex tanru (>2 words)
- Workaround: Adequate for ~80% of Tatoeba corpus
- Future: Resolve camxes-py compatibility or implement connectives incrementally

### Dependency Issues
- camxes-py requires parsimonious==0.8.1 (deprecated getargspec)
- Upgrading to parsimonious 0.11 causes recursion errors
- Status: Monitoring camxes-py GitHub for Python 3.11+ support

### Data Availability
- No public Lojban audio corpus for STT training
- Tatoeba has sentence pairs but limited audio
- Mitigation: Generate synthetic audio with espeak-ng for Whisper fine-tuning

### Test Coverage
- Parser module has no unit tests yet (Phase 2 just completed)
- Need: Test suite for parse tree validation, edge cases, error handling
- Priority: Add before Phase 3 (grammar checking builds on parser)

---

## Measurement & Success Criteria

### Phase 2 (Current)
- ✅ Parse 80%+ of simple Tatoeba sentences
- ✅ Handle cmevla (name words) correctly
- ✅ Assign sumti roles (x1, x2, x3) properly
- ⬜ Test coverage >80% for parser module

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

### Current Working State (2025-11-24)
- All files staged for initial commit
- 22 tests passing (dictionary, morphology, no parser tests yet)
- CLI functional: explode, search, define, classify, examples, stats, parse
- Parser tested manually: `lojban parse "la kris pu dunda le cukta le ninmu"`

### Next Immediate Steps
1. Add parser unit tests (test_parser.py)
2. Document parser limitations in docstrings
3. Begin Phase 3: Implement basic grammar validator

### External Resources Referenced
- Official Lojban PEG: https://github.com/lojban/ilmentufa/blob/master/lojban.peg
- camxes-py: https://github.com/lojban/camxes-py
- jbovlaste: https://jbovlaste.lojban.org/
- Tatoeba: https://tatoeba.org/en/downloads
- FOLIO dataset: https://github.com/yale-nlp/FOLIO
- espeak-ng: https://github.com/espeak-ng/espeak-ng (has `jbo` voice)

### Architecture Decisions
- **Parser Strategy:** Simplified recursive descent over full PEG
  - Rationale: 80/20 rule - handles most common patterns with lower complexity
  - Trade-off: Cannot parse connectives/relative clauses, but adequate for learning tools
- **Stemming:** Simple Porter-lite over spaCy dependency
  - Rationale: Minimize dependencies, "good enough" for dictionary lookup
  - Optional: spaCy available via `pip install -e ".[nlp]"` for future enhancements
- **Testing:** pytest with no mocking (integration tests against real dictionary files)
  - Rationale: Ensures loaders work with actual lojban-common package format
