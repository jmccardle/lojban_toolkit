"""Loaders for various Lojban dictionary formats."""

import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Iterator

from .models import Gismu, Cmavo, Valsi, Rafsi, Lujvo, WordType, PlaceStructure


# Default paths for lojban-common package
DEFAULT_GISMU_PATH = Path("/usr/share/lojban/gismu.txt")
DEFAULT_CMAVO_PATH = Path("/usr/share/lojban/cmavo.txt")
DEFAULT_RAFSI_PATH = Path("/usr/share/lojban/rafsi.txt")
DEFAULT_LUJVO_PATH = Path("/usr/share/lojban/lujvo.txt")


def load_gismu(path: Path = DEFAULT_GISMU_PATH) -> list[Gismu]:
    """Load gismu from the lojban-common gismu.txt file.

    Format (fixed-width columns):
    Col 1-5:   gismu word
    Col 7-20:  rafsi forms (space-separated)
    Col 21-41: keyword/gloss
    Col 42-62: etymology hint
    Col 63+:   definition with place structure
    """
    gismu_list = []

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            # Skip header line and empty lines
            if not line.strip() or line.startswith("0") or "gismu list" in line.lower():
                continue

            # Ensure line is long enough
            if len(line) < 63:
                continue

            # Extract fields by position
            word = line[0:6].strip()

            # Skip if not a valid 5-letter gismu
            if len(word) != 5:
                continue

            rafsi_str = line[6:20].strip()
            keyword = line[20:41].strip()
            etymology = line[41:62].strip()
            definition = line[62:].strip()

            # Parse rafsi forms (space-separated, some have apostrophes)
            rafsi_forms = [r for r in rafsi_str.split() if r]

            # Extract glosswords from keyword field
            glosswords = [kw.strip() for kw in keyword.split(",") if kw.strip()]

            # Parse place structure from definition
            place_structure = _parse_place_structure(definition)

            # Extract cross-references from definition
            notes = None
            if "(cf." in definition:
                cf_match = re.search(r"\(cf\.[^)]+\)", definition)
                if cf_match:
                    notes = cf_match.group(0)

            gismu = Gismu(
                word=word,
                word_type=WordType.GISMU,
                definition=definition,
                glosswords=glosswords,
                keywords=glosswords.copy(),  # Keywords same as glosswords initially
                rafsi_forms=rafsi_forms,
                place_structure=place_structure,
                etymology=etymology if etymology else None,
                notes=notes,
            )
            gismu_list.append(gismu)

    return gismu_list


def load_cmavo(path: Path = DEFAULT_CMAVO_PATH) -> list[Cmavo]:
    """Load cmavo from the lojban-common cmavo.txt file.

    Format (tab/space separated):
    Col 1:     cmavo word (may start with .)
    Col 2:     selmaho (grammar class)
    Col 3:     keyword/gloss
    Col 4+:    definition
    """
    cmavo_list = []

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            # Skip header and empty lines
            if not line.strip() or "cmavo list" in line.lower():
                continue

            # Split on multiple spaces or tabs
            parts = re.split(r'\s{2,}|\t', line.strip())
            if len(parts) < 3:
                continue

            word = parts[0].strip()
            selmaho = parts[1].strip() if len(parts) > 1 else None
            keyword = parts[2].strip() if len(parts) > 2 else ""
            definition = parts[3].strip() if len(parts) > 3 else keyword

            # Skip numbered entries and header rows
            if word.isdigit() or not word:
                continue

            # Extract cross-references
            notes = None
            if "(cf." in definition:
                cf_match = re.search(r"\(cf\.[^)]+\)", definition)
                if cf_match:
                    notes = cf_match.group(0)

            cmavo = Cmavo(
                word=word,
                word_type=WordType.CMAVO,
                definition=definition,
                glosswords=[keyword] if keyword else [],
                keywords=[keyword] if keyword else [],
                selmaho=selmaho,
                notes=notes,
            )
            cmavo_list.append(cmavo)

    return cmavo_list


def load_rafsi(path: Path = DEFAULT_RAFSI_PATH) -> dict[str, Rafsi]:
    """Load rafsi mappings from rafsi.txt.

    Format: rafsi  source_gismu  keyword
    """
    rafsi_map = {}

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue

            parts = line.split()
            if len(parts) >= 2:
                rafsi_form = parts[0]
                source = parts[1]
                rafsi_map[rafsi_form] = Rafsi(rafsi=rafsi_form, source=source)

    return rafsi_map


def load_jbovlaste(path: Path) -> Iterator[Valsi]:
    """Load vocabulary from jbovlaste XML export.

    Yields Valsi objects with rich metadata including glosswords and keywords.
    """
    tree = ET.parse(path)
    root = tree.getroot()

    for direction in root.findall("direction"):
        for valsi_elem in direction.findall("valsi"):
            word = valsi_elem.get("word", "")
            word_type_str = valsi_elem.get("type", "")

            # Map word type
            word_type = _map_word_type(word_type_str)

            # Extract definition
            def_elem = valsi_elem.find("definition")
            definition = def_elem.text.strip() if def_elem is not None and def_elem.text else ""

            # Extract selmaho
            selmaho_elem = valsi_elem.find("selmaho")
            selmaho = selmaho_elem.text.strip() if selmaho_elem is not None and selmaho_elem.text else None

            # Extract notes
            notes_elem = valsi_elem.find("notes")
            notes = notes_elem.text.strip() if notes_elem is not None and notes_elem.text else None

            # Extract glosswords
            glosswords = []
            for gw in valsi_elem.findall("glossword"):
                word_attr = gw.get("word", "")
                if word_attr:
                    glosswords.append(word_attr)

            # Extract keywords
            keywords = []
            for kw in valsi_elem.findall("keyword"):
                word_attr = kw.get("word", "")
                if word_attr:
                    keywords.append(word_attr)

            # Combine glosswords and keywords for searching
            all_keywords = list(set(glosswords + keywords))

            valsi = Valsi(
                word=word,
                word_type=word_type,
                definition=definition,
                glosswords=glosswords,
                keywords=all_keywords,
                notes=notes,
                selmaho=selmaho,
            )
            yield valsi


def _parse_place_structure(definition: str) -> dict[int, str]:
    """Extract place structure from a definition string.

    Matches patterns like:
    - 'x1 is a dog of breed x2'
    - '$x_1$ does something to $x_2$'
    """
    places = {}

    # Pattern for x1, x2, etc. (handles both plain and LaTeX-style)
    pattern = r'(?:\$)?x[_]?(\d)(?:\$)?\s+(?:is\s+|are\s+)?([^x\$\[]+?)(?=(?:\s*[\[\(]|\s*\$?x[_]?\d|\s*;|\s*$))'

    for match in re.finditer(pattern, definition, re.IGNORECASE):
        place_num = int(match.group(1))
        place_desc = match.group(2).strip().rstrip(',;.')
        if place_desc:
            places[place_num] = place_desc

    return places


def _map_word_type(type_str: str) -> WordType:
    """Map jbovlaste word type string to WordType enum."""
    type_map = {
        "gismu": WordType.GISMU,
        "cmavo": WordType.CMAVO,
        "cmavo-compound": WordType.CMAVO,
        "lujvo": WordType.LUJVO,
        "fu'ivla": WordType.FUHIVLA,
        "experimental gismu": WordType.GISMU,
        "experimental cmavo": WordType.CMAVO,
        "cmene": WordType.CMEVLA,
    }
    return type_map.get(type_str.lower(), WordType.UNKNOWN)


def load_noralujv(path: Path) -> list[Lujvo]:
    """Load lujvo definitions from NORALUJV.txt.

    Format (HTML-wrapped, one entry per line):
    lujvo_word                     rafsi1+rafsi2:  gloss:   place_structure

    Example:
    ba'urnoi   bacru+notci:  spoken message:   x1 = notci1 (message) = bacru2...

    Args:
        path: Path to NORALUJV.txt file

    Returns:
        List of Lujvo objects with definitions and component rafsi
    """
    lujvo_list = []

    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            # Skip HTML tags and empty lines
            line = line.strip()
            if not line or line.startswith("<") or line.startswith("</"):
                continue

            # Parse the line: word   rafsi+rafsi:  gloss:   places
            # Word is at the start, followed by spaces
            match = re.match(
                r"^([a-z']+)\s+([a-z+]+):\s*(.+?):\s*(.*)$",
                line,
                re.IGNORECASE
            )

            if not match:
                continue

            word = match.group(1).strip()
            rafsi_str = match.group(2).strip()
            gloss = match.group(3).strip()
            places_str = match.group(4).strip()

            # Parse rafsi components (separated by +)
            components = [r.strip() for r in rafsi_str.split("+") if r.strip()]

            # Extract glosswords from the gloss (may have semicolons for alternatives)
            glosswords = [g.strip() for g in re.split(r'[;,]', gloss) if g.strip()]
            # Filter out long explanatory phrases
            glosswords = [g for g in glosswords if len(g.split()) <= 4]

            # Build definition from gloss and place structure
            definition = f"{gloss}"
            if places_str:
                definition = f"{gloss}. {places_str}"

            # Create Lujvo object
            lujvo = Lujvo(
                word=word,
                word_type=WordType.LUJVO,
                definition=definition,
                glosswords=glosswords[:5],  # Limit to 5 glosswords
                keywords=glosswords[:5],
                components=components,
                tanru=rafsi_str,  # Store the rafsi chain as tanru
            )
            lujvo_list.append(lujvo)

    return lujvo_list


def load_engdict(path: Path) -> Iterator[tuple[str, list[str]]]:
    """Load English→Lojban keyword mappings from ENGDICT.GIS.

    Yields tuples of (lojban_word, [english_keywords])

    This is used to enhance existing dictionary entries with additional
    English keywords for reverse lookup.

    Format:
    * lines: *english, definition /:/ notes /=/ gismu (rafsi)
    & lines: &english,   place_info   of gismu
    """
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue

            # Parse * lines (gismu list derived)
            if line.startswith("*"):
                # Format: *english, definition /:/ /=/ gismu (rafsi)
                # Extract the Lojban word from after /=/
                match = re.search(r'/=/\s*(\w+)', line)
                if match:
                    lojban_word = match.group(1)
                    # Extract English keyword (between * and first comma or /:/)
                    eng_match = re.match(r'\*([^,/:]+)', line)
                    if eng_match:
                        english = eng_match.group(1).strip()
                        yield (lojban_word, [english])

            # Parse & lines (place keywords)
            elif line.startswith("&"):
                # Format: &english,   place_info   of gismu
                match = re.search(r'of\s+(\w+)\s*$', line)
                if match:
                    lojban_word = match.group(1)
                    # Extract English keyword
                    eng_match = re.match(r'&([^,]+)', line)
                    if eng_match:
                        english = eng_match.group(1).strip()
                        # Skip very long phrases
                        if len(english.split()) <= 4:
                            yield (lojban_word, [english])
