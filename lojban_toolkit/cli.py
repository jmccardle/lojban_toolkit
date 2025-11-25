"""Command-line interface for Lojban Toolkit."""

import sys
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text

from .dictionary import DictionaryIndex
from .morphology import classify_word, split_words, WordClass, find_similar_words
from .corpus import load_tatoeba, search_pairs

console = Console()

# Default corpus path
DEFAULT_CORPUS_PATH = Path("/home/john/Development/lojban_tech/Sentence pairs in English-Lojban - 2025-11-24.tsv")

# Global state for loaded resources
_index: Optional[DictionaryIndex] = None
_tatoeba_pairs: Optional[list] = None


def get_index() -> DictionaryIndex:
    """Get or create the dictionary index."""
    global _index
    if _index is None:
        _index = DictionaryIndex()

        # Try to find jbovlaste XML in common locations
        jbovlaste_paths = [
            Path("/home/john/Development/lojban_tech/jbovlaste-en.xml"),
            Path("./jbovlaste-en.xml"),
            Path("../jbovlaste-en.xml"),
        ]

        jbovlaste = None
        for p in jbovlaste_paths:
            if p.exists():
                jbovlaste = p
                break

        _index.load_all(jbovlaste_path=jbovlaste)

    return _index


@click.group()
@click.version_option(version="0.1.0")
def main():
    """Lojban Toolkit - Dictionary, parser, and learning tools."""
    pass


@main.command()
@click.argument("text")
@click.option("--lang", "-l", type=click.Choice(["auto", "en", "jbo"]), default="auto",
              help="Input language (auto-detect by default)")
def explode(text: str, lang: str):
    """Show detailed breakdown of a sentence or phrase.

    For English: shows Lojban translations for each word.
    For Lojban: shows English definitions for each word.
    """
    index = get_index()

    # Auto-detect language
    if lang == "auto":
        # Simple heuristic: if any word is in our Lojban index, treat as Lojban
        words = text.split()
        lojban_matches = sum(1 for w in words if w.lower() in index)
        lang = "jbo" if lojban_matches > len(words) / 2 else "en"

    if lang == "jbo":
        _explode_lojban(text, index)
    else:
        _explode_english(text, index)


def _explode_lojban(text: str, index: DictionaryIndex):
    """Explode a Lojban sentence into its components."""
    words = split_words(text)

    table = Table(title=f"Lojban Analysis: {text}", show_header=True)
    table.add_column("Word", style="cyan bold")
    table.add_column("Type", style="green")
    table.add_column("Definition", style="white", max_width=60)
    table.add_column("Gloss", style="yellow")

    unknown_words = []  # Track words we couldn't find (ambiguous suggestions)
    auto_corrections = []  # Track auto-corrected words

    for word in words:
        classification = classify_word(word)
        valsi = index.lookup_lojban(word)
        display_word = word

        word_type = classification.word_class.name.lower()

        if valsi:
            definition = valsi.definition[:80] + "..." if len(valsi.definition) > 80 else valsi.definition
            gloss = ", ".join(valsi.glosswords[:3]) if valsi.glosswords else "-"
        else:
            # Try rafsi lookup
            source = index.lookup_rafsi(word)
            if source:
                valsi = index.lookup_lojban(source)
                if valsi:
                    definition = f"[rafsi of {source}] {valsi.definition[:60]}..."
                    gloss = ", ".join(valsi.glosswords[:3]) if valsi.glosswords else "-"
                else:
                    definition = f"[rafsi of {source}]"
                    gloss = "-"
            else:
                # Try spelling suggestions
                suggestions = find_similar_words(word, index, max_distance=2, limit=3)
                distance_1_suggestions = [s for s in suggestions if s.distance == 1]

                if len(distance_1_suggestions) == 1:
                    # Auto-correct: exactly one suggestion with distance 1
                    corrected = distance_1_suggestions[0].word
                    auto_corrections.append((word, corrected))
                    valsi = index.lookup_lojban(corrected)
                    display_word = f"{word}→{corrected}"
                    if valsi:
                        definition = valsi.definition[:70] + "..." if len(valsi.definition) > 70 else valsi.definition
                        gloss = ", ".join(valsi.glosswords[:3]) if valsi.glosswords else "-"
                    else:
                        definition = f"[corrected to {corrected}]"
                        gloss = "-"
                elif suggestions:
                    # Ambiguous: track for "Did you mean" message
                    unknown_words.append((word, suggestions))
                    definition = "[red](not found)[/red]"
                    gloss = "-"
                else:
                    # No suggestions at all
                    unknown_words.append((word, []))
                    definition = "[red](not found)[/red]"
                    gloss = "-"

        table.add_row(display_word, word_type, definition, gloss)

    console.print(table)

    # Show auto-correction summary
    if auto_corrections:
        console.print()
        for orig, corrected in auto_corrections:
            console.print(f"[magenta]Auto-corrected '[yellow]{orig}[/yellow]' → '[green]{corrected}[/green]'[/magenta]")

    # Show spelling suggestions for ambiguous unknown words
    if unknown_words:
        console.print()
        for word, suggestions in unknown_words:
            if suggestions:
                suggestion_strs = [f"[green]{s.word}[/green]" for s in suggestions]
                console.print(f"[yellow]'{word}'[/yellow] not found. Did you mean: {', '.join(suggestion_strs)}?")


def _explode_english(text: str, index: DictionaryIndex):
    """Explode an English sentence, showing Lojban equivalents."""
    # Simple word tokenization (would use spaCy for better results)
    words = text.lower().split()

    # Remove punctuation for lookup
    import re
    clean_words = [re.sub(r'[^\w\'-]', '', w) for w in words]

    table = Table(title=f"English → Lojban: {text}", show_header=True)
    table.add_column("English", style="cyan bold")
    table.add_column("Lojban", style="green")
    table.add_column("Type", style="yellow")
    table.add_column("Definition", style="white", max_width=50)

    for orig_word, word in zip(words, clean_words):
        if not word:
            continue

        results = index.lookup_english(word, limit=3)

        if results:
            best = results[0]
            lojban = best.valsi.word
            word_type = best.valsi.word_type.name.lower()
            definition = best.valsi.definition[:50] + "..." if len(best.valsi.definition) > 50 else best.valsi.definition

            # Show alternatives if available
            if len(results) > 1:
                alts = ", ".join(r.valsi.word for r in results[1:3])
                lojban = f"{lojban} (also: {alts})"
        else:
            lojban = "(no match)"
            word_type = "-"
            definition = "-"

        table.add_row(orig_word, lojban, word_type, definition)

    console.print(table)


@main.command()
@click.argument("query")
@click.option("--limit", "-n", default=10, help="Maximum results")
def search(query: str, limit: int):
    """Search the dictionary for a word or phrase."""
    index = get_index()
    results = index.search(query, limit=limit)

    if not results:
        console.print(f"[yellow]No results for '{query}'[/yellow]")
        return

    table = Table(title=f"Search: {query}", show_header=True)
    table.add_column("Word", style="cyan bold")
    table.add_column("Type", style="green")
    table.add_column("Match", style="yellow")
    table.add_column("Definition", max_width=60)

    for result in results:
        table.add_row(
            result.valsi.word,
            result.valsi.word_type.name.lower(),
            result.match_type,
            result.valsi.definition[:60] + "..." if len(result.valsi.definition) > 60 else result.valsi.definition,
        )

    console.print(table)


@main.command()
@click.argument("word")
def define(word: str):
    """Show full definition of a Lojban word."""
    index = get_index()
    valsi = index.lookup_lojban(word.lower())
    corrected_from = None

    if not valsi:
        # Try to find similar words
        suggestions = find_similar_words(word.lower(), index, max_distance=2, limit=5)

        # Auto-correct if exactly one suggestion with edit distance 1
        distance_1_suggestions = [s for s in suggestions if s.distance == 1]
        if len(distance_1_suggestions) == 1:
            corrected_from = word
            word = distance_1_suggestions[0].word
            valsi = index.lookup_lojban(word)
        elif suggestions:
            console.print(f"[yellow]Word '{word}' not found[/yellow]")
            console.print("\n[cyan]Did you mean:[/cyan]")
            for s in suggestions:
                suggested_valsi = index.lookup_lojban(s.word)
                if suggested_valsi:
                    gloss = ", ".join(suggested_valsi.glosswords[:3]) if suggested_valsi.glosswords else suggested_valsi.definition[:40]
                    console.print(f"  [green]{s.word}[/green] ({s.distance} edit{'s' if s.distance > 1 else ''}) - {gloss}")
                else:
                    console.print(f"  [green]{s.word}[/green] ({s.distance} edit{'s' if s.distance > 1 else ''})")
            return
        else:
            console.print(f"[yellow]Word '{word}' not found[/yellow]")
            return

    # Show auto-correction notice if applicable
    if corrected_from:
        console.print(f"[magenta]Auto-corrected '[yellow]{corrected_from}[/yellow]' → '[green]{word}[/green]'[/magenta]\n")

    # Build rich display
    text = Text()
    text.append(f"{valsi.word}", style="bold cyan")
    text.append(f"  ({valsi.word_type.name.lower()})", style="green")

    if valsi.selmaho:
        text.append(f"  [{valsi.selmaho}]", style="yellow")

    console.print(Panel(text, title="Word"))

    # Definition
    console.print(Panel(valsi.definition, title="Definition"))

    # Glosswords
    if valsi.glosswords:
        console.print(f"[bold]Glosswords:[/bold] {', '.join(valsi.glosswords)}")

    # Notes/cross-references
    if valsi.notes:
        console.print(f"[bold]Notes:[/bold] {valsi.notes}")

    # For gismu, show rafsi
    if hasattr(valsi, "rafsi_forms") and valsi.rafsi_forms:
        console.print(f"[bold]Rafsi:[/bold] {', '.join(valsi.rafsi_forms)}")


@main.command()
@click.argument("word")
def classify(word: str):
    """Classify a Lojban word by its morphological type."""
    result = classify_word(word)

    console.print(f"[cyan]{word}[/cyan]")
    console.print(f"  Type: [green]{result.word_class.name}[/green]")
    console.print(f"  Confidence: {result.confidence:.0%}")
    if result.details:
        console.print(f"  Details: {result.details}")


@main.command()
@click.argument("query")
@click.option("--tatoeba", "-t", type=click.Path(exists=True),
              default="/home/john/Development/lojban_tech/Sentence pairs in English-Lojban - 2025-11-24.tsv",
              help="Path to Tatoeba TSV file")
@click.option("--limit", "-n", default=5, help="Maximum results")
def examples(query: str, tatoeba: str, limit: int):
    """Find example sentences containing a word."""
    pairs = load_tatoeba(Path(tatoeba))
    results = search_pairs(pairs, query, limit=limit)

    if not results:
        console.print(f"[yellow]No examples found for '{query}'[/yellow]")
        return

    for i, pair in enumerate(results, 1):
        console.print(f"\n[bold cyan]{i}.[/bold cyan]")
        console.print(f"  [green]jbo:[/green] {pair.lojban}")
        console.print(f"  [blue]eng:[/blue] {pair.english}")


@main.command()
def stats():
    """Show dictionary statistics."""
    index = get_index()
    s = index.stats

    table = Table(title="Dictionary Statistics")
    table.add_column("Metric", style="cyan")
    table.add_column("Count", style="green", justify="right")

    for key, value in s.items():
        table.add_row(key.replace("_", " ").title(), str(value))

    console.print(table)


@main.command()
@click.argument("text")
@click.option("--json", "-j", "as_json", is_flag=True, help="Output as JSON")
def parse(text: str, as_json: bool):
    """Parse a Lojban sentence and show its structure."""
    from .parser import parse as do_parse
    import json

    index = get_index()
    result = do_parse(text, index)

    if as_json:
        if result.tree:
            console.print(json.dumps(result.tree.to_dict(), indent=2))
        else:
            console.print(json.dumps({"error": result.errors}, indent=2))
        return

    if not result.success:
        console.print(f"[red]Parse failed:[/red] {', '.join(result.errors)}")
        return

    if result.warnings:
        for w in result.warnings:
            console.print(f"[yellow]Warning:[/yellow] {w}")

    # Pretty print the parse tree
    _print_tree(result.tree, 0)


def _print_tree(node, depth: int):
    """Recursively print parse tree."""
    from .parser import NodeType

    indent = "  " * depth
    type_colors = {
        NodeType.TEXT: "white",
        NodeType.BRIDI: "cyan bold",
        NodeType.SELBRI: "green bold",
        NodeType.SUMTI: "yellow",
        NodeType.TANRU: "green",
        NodeType.GADRI_PHRASE: "yellow",
        NodeType.NAME_PHRASE: "yellow bold",
        NodeType.CMEVLA: "magenta bold",
        NodeType.ABSTRACTION: "magenta",
        NodeType.TENSE: "blue",
        NodeType.CMAVO: "white dim",
        NodeType.TERMINATOR: "white dim",
    }

    color = type_colors.get(node.node_type, "white")
    role_str = f" [{node.role}]" if node.role else ""

    console.print(f"{indent}[{color}]{node.node_type.name}[/{color}]{role_str}: {node.text}")

    if node.word_info:
        if "definition" in node.word_info:
            defn = node.word_info["definition"][:60]
            console.print(f"{indent}  [dim]→ {defn}...[/dim]")
        if "gloss" in node.word_info and node.word_info["gloss"]:
            console.print(f"{indent}  [dim]({', '.join(node.word_info['gloss'])})[/dim]")

    for child in node.children:
        _print_tree(child, depth + 1)


@main.command()
@click.argument("text")
@click.option("--json", "-j", "as_json", is_flag=True, help="Output as JSON")
@click.option("--warn-missing", "-w", is_flag=True,
              help="Warn about unfilled place structure slots")
def check(text: str, as_json: bool, warn_missing: bool):
    """Check Lojban text for grammar issues.

    Validates:
    - Parse errors (invalid grammar)
    - Unknown words with spelling suggestions
    - Place structure usage (excess arguments)

    Examples:
        lojban check "mi klama lo zarci"
        lojban check "mi xlama" --json
    """
    from .parser import parse as do_parse, validate_all, IssueSeverity
    import json

    index = get_index()
    result = do_parse(text, index)

    issues = validate_all(text, result, index, warn_missing_places=warn_missing)

    if as_json:
        output = {
            "text": text,
            "valid": result.success and not any(i.severity == IssueSeverity.ERROR for i in issues),
            "parse_success": result.success,
            "issues": [
                {
                    "severity": i.severity.name.lower(),
                    "message": i.message,
                    "word": i.word,
                    "suggestion": i.suggestion,
                }
                for i in issues
            ]
        }
        console.print(json.dumps(output, indent=2))
        return

    # Count issues by severity
    errors = [i for i in issues if i.severity == IssueSeverity.ERROR]
    warnings = [i for i in issues if i.severity == IssueSeverity.WARNING]
    infos = [i for i in issues if i.severity == IssueSeverity.INFO]

    # Summary line
    if not issues:
        console.print(f"[green]✓[/green] No issues found in: [cyan]{text}[/cyan]")
        return

    # Show summary
    parts = []
    if errors:
        parts.append(f"[red]{len(errors)} error{'s' if len(errors) > 1 else ''}[/red]")
    if warnings:
        parts.append(f"[yellow]{len(warnings)} warning{'s' if len(warnings) > 1 else ''}[/yellow]")
    if infos:
        parts.append(f"[blue]{len(infos)} info[/blue]")

    console.print(f"Found {', '.join(parts)} in: [cyan]{text}[/cyan]")
    console.print()

    # Show issues grouped by severity
    if errors:
        for issue in errors:
            console.print(f"[red]✗ ERROR:[/red] {issue.message}")
            if issue.suggestion:
                console.print(f"  [dim]→ {issue.suggestion}[/dim]")

    if warnings:
        for issue in warnings:
            console.print(f"[yellow]⚠ WARNING:[/yellow] {issue.message}")
            if issue.suggestion:
                console.print(f"  [dim]→ {issue.suggestion}[/dim]")

    if infos:
        for issue in infos:
            console.print(f"[blue]ℹ INFO:[/blue] {issue.message}")
            if issue.suggestion:
                console.print(f"  [dim]→ {issue.suggestion}[/dim]")


@main.group()
def practice():
    """Interactive Lojban exercises with progress tracking."""
    pass


@practice.command("start")
@click.option("--type", "-t", "exercise_type",
              type=click.Choice(["translation", "fill-blank", "multiple-choice", "word-order", "mixed"]),
              default="mixed", help="Exercise type")
@click.option("--difficulty", "-d", type=click.IntRange(1, 5), default=None,
              help="Difficulty level (1-5)")
@click.option("--count", "-n", type=int, default=10,
              help="Number of exercises per session")
@click.option("--review", "-r", is_flag=True,
              help="Focus on words due for review (spaced repetition)")
@click.option("--speak", "-s", is_flag=True,
              help="Read Lojban text aloud using TTS")
def practice_start(exercise_type: str, difficulty: Optional[int], count: int, review: bool, speak: bool):
    """Start an interactive practice session.

    Features:
    - Timed responses (tracks how long each answer takes)
    - Press 'p' during input to pause and see word definitions
    - Progress tracked in ~/.lojban_toolkit/progress.json
    - Spaced repetition for optimal learning
    - TTS support with --speak flag

    Examples:
        lojban practice start
        lojban practice start --type fill-blank --difficulty 2
        lojban practice start --review  # Focus on due words
        lojban practice start --speak   # Read Lojban aloud
    """
    from datetime import datetime
    import time

    from .exercises import (
        ExerciseGenerator,
        ExerciseType as ET,
        Difficulty,
        AnswerChecker,
        ProgressTracker,
        ExerciseAttempt,
        create_default_tranches,
    )

    # Map CLI type to ExerciseType
    type_map = {
        "translation": [ET.TRANSLATION_TO_LOJBAN, ET.TRANSLATION_TO_ENGLISH],
        "fill-blank": [ET.FILL_BLANK_SUMTI, ET.FILL_BLANK_SELBRI],
        "multiple-choice": [ET.MULTIPLE_CHOICE],
        "word-order": [ET.WORD_ORDER],
        "mixed": list(ET),
    }
    allowed_types = type_map.get(exercise_type, list(ET))

    # Map difficulty
    diff_map = {
        1: Difficulty.BEGINNER,
        2: Difficulty.ELEMENTARY,
        3: Difficulty.INTERMEDIATE,
        4: Difficulty.ADVANCED,
        5: Difficulty.EXPERT,
    }
    target_difficulty = diff_map.get(difficulty) if difficulty else None

    index = get_index()

    # Load corpus and create generator
    corpus_path = DEFAULT_CORPUS_PATH
    if not corpus_path.exists():
        console.print(f"[red]Corpus not found: {corpus_path}[/red]")
        return

    console.print("[dim]Loading exercises...[/dim]")
    generator = ExerciseGenerator.from_paths(corpus_path, index)
    checker = AnswerChecker(index)

    # Initialize TTS if requested
    tts_engine = None
    if speak:
        try:
            from .tts import get_engine
            tts_engine = get_engine()
            console.print(f"[dim]TTS enabled ({tts_engine.backend.name.lower()})[/dim]")
        except Exception as e:
            console.print(f"[yellow]TTS unavailable: {e}[/yellow]")
            speak = False

    # Initialize progress tracker
    tracker = ProgressTracker()
    data = tracker.load()

    # Initialize tranches if needed
    if not data.tranches:
        console.print("[dim]Initializing vocabulary tranches...[/dim]")
        tranches = create_default_tranches(corpus_path, index)
        tracker.initialize_tranches(tranches)
        data = tracker.load()

    # Get target words based on mode
    target_words = None
    if review:
        due_words = data.get_words_due_for_review()
        if due_words:
            target_words = due_words[:50]  # Limit for efficiency
            console.print(f"[cyan]Review mode:[/cyan] {len(due_words)} words due for review")
        else:
            console.print("[yellow]No words due for review. Using active vocabulary.[/yellow]")
            target_words = tracker.get_active_words()
    else:
        target_words = tracker.get_active_words()

    # Start session
    session = tracker.start_session()
    console.print()
    console.print(Panel(
        f"[bold cyan]Practice Session[/bold cyan]\n"
        f"Type: {exercise_type} | Difficulty: {difficulty or 'auto'} | Exercises: {count}\n"
        f"[dim]Press Ctrl+C to pause or quit[/dim]",
        title="Starting",
    ))
    console.print()

    import random

    exercises_done = 0
    try:
        while exercises_done < count:
            # Generate exercise
            selected_type = random.choice(allowed_types)
            exercise = generator.generate_exercise(
                exercise_type=selected_type,
                target_words=target_words[:20] if target_words else None,
                difficulty=target_difficulty,
            )

            if not exercise:
                # Try without target words
                exercise = generator.generate_exercise(
                    exercise_type=selected_type,
                    difficulty=target_difficulty,
                )

            if not exercise:
                continue  # Skip if still can't generate

            # Display exercise
            console.print(f"[bold]Exercise {exercises_done + 1}/{count}[/bold] [{exercise.exercise_type.name}]")
            console.print()

            # Show glossary for unfamiliar words (not in unlocked tranches)
            unlocked_words = set(tracker.get_active_words())
            unfamiliar = [w for w in exercise.target_words if w not in unlocked_words]
            if unfamiliar:
                glossary_lines = []
                for word in unfamiliar[:5]:  # Limit to 5
                    valsi = index.lookup_lojban(word)
                    if valsi:
                        gloss = ", ".join(valsi.glosswords[:2]) if valsi.glosswords else valsi.definition[:30]
                        glossary_lines.append(f"  [cyan]{word}[/cyan] = {gloss}")
                if glossary_lines:
                    console.print("[dim]New words:[/dim]")
                    for line in glossary_lines:
                        console.print(line)
                    console.print()

            console.print(Panel(exercise.prompt, title="Question"))

            # Speak Lojban text if TTS enabled
            if tts_engine and exercise.lojban_text:
                tts_engine.speak(exercise.lojban_text, rate=0.9)

            # Get answer with timing
            session.start_exercise()
            start_time = time.time()

            try:
                user_answer = console.input("[cyan]Your answer:[/cyan] ")
            except KeyboardInterrupt:
                # Handle pause
                console.print("\n")
                _handle_pause(session, exercise, index)
                # Re-prompt
                try:
                    user_answer = console.input("[cyan]Your answer:[/cyan] ")
                except KeyboardInterrupt:
                    console.print("\n[yellow]Session ended by user.[/yellow]")
                    break

            response_time_ms = int((time.time() - start_time) * 1000)

            # Check answer
            result = checker.check(exercise, user_answer)

            # Update session
            session.complete_exercise(result.is_correct)

            # Display result
            if result.is_correct:
                console.print(f"[green]✓ {result.feedback}[/green]")
            else:
                console.print(f"[red]✗ {result.feedback}[/red]")
                if result.suggestion:
                    console.print(f"  [dim]{result.suggestion}[/dim]")

            # Show timing
            time_str = f"{response_time_ms / 1000:.1f}s"
            if response_time_ms > 10000:
                console.print(f"  [yellow]Time: {time_str} (struggling?)[/yellow]")
            else:
                console.print(f"  [dim]Time: {time_str}[/dim]")

            # Record attempt
            attempt = ExerciseAttempt(
                exercise_id=exercise.id,
                timestamp=datetime.now(),
                user_answer=user_answer,
                is_correct=result.is_correct,
                response_time_ms=response_time_ms,
                words_tested=exercise.target_words,
            )
            tracker.record_attempt(attempt)

            exercises_done += 1
            console.print()

    except KeyboardInterrupt:
        console.print("\n[yellow]Session interrupted.[/yellow]")

    # End session and show summary
    summary = tracker.end_session()
    if summary:
        _show_session_summary(summary, data)


def _handle_pause(session, exercise, index):
    """Handle pause during practice."""
    from .parser import parse as do_parse

    session.pause()
    console.print(Panel(
        "[bold]PAUSED[/bold]\n\n"
        "Options:\n"
        "  [cyan]d[/cyan] - Show definitions for words in this exercise\n"
        "  [cyan]h[/cyan] - Show hint\n"
        "  [cyan]s[/cyan] - Skip this exercise\n"
        "  [cyan]q[/cyan] - Quit session\n"
        "  [cyan]Enter[/cyan] - Resume",
        title="Pause Menu",
    ))

    while True:
        choice = console.input("[dim]Choice:[/dim] ").strip().lower()

        if choice == "" or choice == "r":
            session.resume()
            console.print("[dim]Resumed[/dim]\n")
            break
        elif choice == "d":
            # Show definitions for target words
            for word in exercise.target_words[:5]:
                valsi = index.lookup_lojban(word)
                if valsi:
                    gloss = ", ".join(valsi.glosswords[:3]) if valsi.glosswords else ""
                    console.print(f"  [cyan]{word}[/cyan]: {gloss} - {valsi.definition[:60]}...")
            console.print()
        elif choice == "h":
            if exercise.hint:
                console.print(f"  [yellow]Hint:[/yellow] {exercise.hint}")
            else:
                console.print("  [dim]No hint available[/dim]")
            console.print()
        elif choice == "s":
            session.resume()
            raise KeyboardInterrupt("skip")  # Will be caught and re-raised
        elif choice == "q":
            session.resume()
            raise KeyboardInterrupt("quit")


def _show_session_summary(summary: dict, data):
    """Show session summary with stats."""
    console.print()
    console.print(Panel(
        f"[bold]Session Complete[/bold]\n\n"
        f"Exercises: {summary['exercises_completed']}\n"
        f"Correct: {summary['correct_count']} ({summary['accuracy']:.0%})\n"
        f"Avg time: {summary['avg_response_time_ms'] / 1000:.1f}s\n"
        f"Total time: {summary['total_time_ms'] / 60000:.1f} min",
        title="Session Summary",
    ))

    # Show struggling words
    struggling = data.get_struggling_words(min_attempts=2)
    if struggling:
        console.print("\n[yellow]Words to review:[/yellow]")
        for stats in struggling[:5]:
            console.print(f"  [cyan]{stats.word}[/cyan]: {stats.accuracy:.0%} accuracy, {stats.avg_response_time_ms / 1000:.1f}s avg")

    # Suggest new tranche
    suggested = data.suggest_new_tranche()
    if suggested:
        console.print(f"\n[green]Ready for new vocabulary![/green] Run: lojban practice unlock {suggested}")


@practice.command("stats")
def practice_stats():
    """View your learning progress and statistics."""
    from .exercises import ProgressTracker

    tracker = ProgressTracker()
    stats = tracker.get_stats_summary()
    data = tracker.load()

    if stats["total_exercises"] == 0:
        console.print("[yellow]No practice data yet. Start with: lojban practice start[/yellow]")
        return

    # Overall stats
    console.print(Panel(
        f"[bold]Overall Progress[/bold]\n\n"
        f"Total exercises: {stats['total_exercises']}\n"
        f"Accuracy: {stats['overall_accuracy']:.0%}\n"
        f"Time spent: {stats['total_time_minutes']:.0f} minutes\n"
        f"Sessions: {stats['session_count']}\n"
        f"First session: {stats['first_session'][:10] if stats['first_session'] else 'N/A'}\n"
        f"Last session: {stats['last_session'][:10] if stats['last_session'] else 'N/A'}",
        title="Statistics",
    ))

    # Vocabulary progress
    console.print(Panel(
        f"[bold]Vocabulary[/bold]\n\n"
        f"Tranches unlocked: {stats['tranches_unlocked']}/{stats['tranches_total']}\n"
        f"Words learned (≥80%): {stats['words_learned']}\n"
        f"Words struggling: {stats['words_struggling']}\n"
        f"Due for review: {stats['words_due_review']}",
        title="Vocabulary Progress",
    ))

    # Struggling words
    struggling = data.get_struggling_words()
    if struggling:
        console.print("\n[yellow bold]Words to focus on:[/yellow bold]")
        table = Table(show_header=True)
        table.add_column("Word", style="cyan")
        table.add_column("Accuracy", justify="right")
        table.add_column("Avg Time", justify="right")
        table.add_column("Times Seen", justify="right")

        for stats in struggling[:10]:
            table.add_row(
                stats.word,
                f"{stats.accuracy:.0%}",
                f"{stats.avg_response_time_ms / 1000:.1f}s",
                str(stats.times_seen),
            )
        console.print(table)


@practice.command("unlock")
@click.argument("tranche_id", type=int)
def practice_unlock(tranche_id: int):
    """Unlock a new vocabulary tranche."""
    from .exercises import ProgressTracker

    tracker = ProgressTracker()
    data = tracker.load()

    # Find the tranche
    target = None
    for t in data.tranches:
        if t.tranche_id == tranche_id:
            target = t
            break

    if not target:
        console.print(f"[red]Tranche {tranche_id} not found.[/red]")
        return

    if target.unlocked:
        console.print(f"[yellow]Tranche {tranche_id} is already unlocked.[/yellow]")
        return

    # Check prerequisite (previous tranche should be mastered)
    if tranche_id > 1:
        prev = None
        for t in data.tranches:
            if t.tranche_id == tranche_id - 1:
                prev = t
                break

        if prev and not prev.is_mastered(data.word_stats):
            mastery = prev.mastery_level(data.word_stats)
            console.print(f"[yellow]Previous tranche not yet mastered ({mastery:.0%}).[/yellow]")
            console.print("Continue practicing to unlock this tranche automatically.")
            return

    # Unlock
    tracker.unlock_tranche(tranche_id)
    console.print(f"[green]✓ Unlocked Tranche {tranche_id}: {target.description}[/green]")
    console.print(f"\nNew words: {', '.join(target.words[:10])}...")


@practice.command("tranches")
def practice_tranches():
    """View vocabulary tranches and progress."""
    from .exercises import ProgressTracker

    tracker = ProgressTracker()
    data = tracker.load()

    if not data.tranches:
        console.print("[yellow]No tranches initialized. Run: lojban practice start[/yellow]")
        return

    table = Table(title="Vocabulary Tranches", show_header=True)
    table.add_column("#", style="cyan", justify="right")
    table.add_column("Status", justify="center")
    table.add_column("Description")
    table.add_column("Words", justify="right")
    table.add_column("Mastery", justify="right")

    for t in data.tranches[:20]:  # Show first 20
        if t.unlocked:
            status = "[green]✓[/green]"
            mastery = t.mastery_level(data.word_stats)
            mastery_str = f"{mastery:.0%}"
            if t.is_mastered(data.word_stats):
                mastery_str = f"[green]{mastery_str}[/green]"
        else:
            status = "[dim]🔒[/dim]"
            mastery_str = "-"

        table.add_row(
            str(t.tranche_id),
            status,
            t.description,
            str(len(t.words)),
            mastery_str,
        )

    console.print(table)

    if len(data.tranches) > 20:
        console.print(f"[dim]... and {len(data.tranches) - 20} more tranches[/dim]")

    console.print("\n[dim]View tranche details: lojban practice tranche <id>[/dim]")


@practice.command("tranche")
@click.argument("tranche_id", type=int)
def practice_tranche_detail(tranche_id: int):
    """View detailed vocabulary for a specific tranche.

    Shows all words in the tranche with their part of speech, gloss,
    and your learning stats for each word.

    Examples:
        lojban practice tranche 1
        lojban practice tranche 5
    """
    from .exercises import ProgressTracker

    tracker = ProgressTracker()
    data = tracker.load()

    if not data.tranches:
        console.print("[yellow]No tranches initialized. Run: lojban practice start[/yellow]")
        return

    # Find the tranche
    target = None
    for t in data.tranches:
        if t.tranche_id == tranche_id:
            target = t
            break

    if not target:
        console.print(f"[red]Tranche {tranche_id} not found.[/red]")
        console.print(f"[dim]Available tranches: 1-{len(data.tranches)}[/dim]")
        return

    index = get_index()

    # Header
    status = "[green]✓ Unlocked[/green]" if target.unlocked else "[dim]🔒 Locked[/dim]"
    mastery = target.mastery_level(data.word_stats)

    console.print(Panel(
        f"[bold]Tranche {tranche_id}[/bold]: {target.description}\n"
        f"Status: {status}\n"
        f"Words: {len(target.words)} | Mastery: {mastery:.0%}",
        title="Vocabulary Tranche",
    ))

    # Word table
    table = Table(show_header=True)
    table.add_column("Word", style="cyan bold")
    table.add_column("Type", style="green")
    table.add_column("Gloss", style="yellow")
    table.add_column("Definition", max_width=40)
    table.add_column("Seen", justify="right")
    table.add_column("Acc", justify="right")

    for word in target.words:
        valsi = index.lookup_lojban(word)

        if valsi:
            word_type = valsi.word_type.name.lower()
            gloss = ", ".join(valsi.glosswords[:3]) if valsi.glosswords else "-"
            definition = valsi.definition[:40] + "..." if len(valsi.definition) > 40 else valsi.definition
        else:
            word_type = "-"
            gloss = "-"
            definition = "[dim](not in dictionary)[/dim]"

        # Get learning stats
        stats = data.word_stats.get(word)
        if stats and stats.times_seen > 0:
            seen_str = str(stats.times_seen)
            acc_str = f"{stats.accuracy:.0%}"
            if stats.is_struggling:
                acc_str = f"[red]{acc_str}[/red]"
            elif stats.accuracy >= 0.8:
                acc_str = f"[green]{acc_str}[/green]"
        else:
            seen_str = "-"
            acc_str = "-"

        table.add_row(word, word_type, gloss, definition, seen_str, acc_str)

    console.print(table)

    # Navigation hint
    console.print()
    if tranche_id > 1:
        console.print(f"[dim]← Previous: lojban practice tranche {tranche_id - 1}[/dim]")
    if tranche_id < len(data.tranches):
        console.print(f"[dim]→ Next: lojban practice tranche {tranche_id + 1}[/dim]")


@main.command()
@click.argument("text")
@click.option("--output", "-o", type=click.Path(), default=None,
              help="Save to WAV file instead of playing")
@click.option("--rate", "-r", type=float, default=1.0,
              help="Speech rate (0.5 = half speed, 2.0 = double)")
@click.option("--backend", "-b", type=click.Choice(["auto", "espeak", "piper"]),
              default="auto", help="TTS backend to use")
def say(text: str, output: Optional[str], rate: float, backend: str):
    """Speak Lojban text aloud or save to a WAV file.

    Uses espeak-ng with the Lojban (jbo) voice by default.
    Piper backend provides higher quality if installed.

    Examples:
        lojban say "mi klama lo zarci"
        lojban say "coi" -o hello.wav
        lojban say "xu do djica" --rate 0.8
        lojban say "mi prami do" --backend piper
    """
    from .tts import get_engine, TTSBackend, TTSUnavailableError

    # Map backend string to enum
    backend_map = {
        "auto": None,
        "espeak": TTSBackend.ESPEAK,
        "piper": TTSBackend.PIPER,
    }
    backend_enum = backend_map.get(backend)

    try:
        engine = get_engine(backend_enum)
    except TTSUnavailableError as e:
        console.print(f"[red]TTS unavailable:[/red] {e}")
        sys.exit(1)

    if output:
        # Save to file
        output_path = Path(output)
        console.print(f"[dim]Saving to {output_path}...[/dim]")
        result = engine.save(text, output_path, rate)

        if result.success:
            console.print(f"[green]✓[/green] Saved: {result.audio_file}")
        else:
            console.print(f"[red]✗ Error:[/red] {result.error}")
            sys.exit(1)
    else:
        # Speak to audio output
        console.print(f"[dim]Speaking ({engine.backend.name.lower()})...[/dim]")
        result = engine.speak(text, rate)

        if result.success:
            console.print(f"[green]✓[/green] Done")
        else:
            console.print(f"[red]✗ Error:[/red] {result.error}")
            sys.exit(1)


if __name__ == "__main__":
    main()
