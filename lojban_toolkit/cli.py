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


if __name__ == "__main__":
    main()
