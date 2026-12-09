"""
User manual loading, parsing, and search for the in-app help window.

The manual is the Markdown in ``docs/`` (``USER_GUIDE.md`` and
``BATCH_CSV.md``), so the repository documentation and the in-app help are
always the same text. Translations live in ``docs/<language>/`` with the same
file names; their headings carry the English anchors as ``<a id="..."></a>``
lines, so links and F1 topics work in every language. This module has no Tkinter code: it splits each file
into topics (one per ``##`` heading) and parses the small Markdown subset the
manual uses into blocks that the help window renders.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

# (file name, title shown in the help contents)
MANUALS: list[tuple[str, str]] = [
    ("USER_GUIDE.md", "User Guide"),
    ("BATCH_CSV.md", "Batch CSV Reference"),
]
DEFAULT_MANUAL = MANUALS[0][0]
DEFAULT_LANGUAGE = "en"

# Texts of the help window and manual titles per language (English is the fallback).
TEXTS: dict[str, dict[str, str]] = {
    "en": {
        "USER_GUIDE.md": "User Guide",
        "BATCH_CSV.md": "Batch CSV Reference",
        "introduction": "Introduction",
        "window_title": "OPC UA Certificate Manager - User Manual",
        "back": "< Back",
        "forward": "Forward >",
        "search": "Search:",
        "clear": "Clear",
        "results": "{count} topic(s)",
        "no_results": "No topics found",
        "missing": "The user manual was not found.",
    },
    "es": {
        "USER_GUIDE.md": "Guía de usuario",
        "BATCH_CSV.md": "Referencia del CSV por lotes",
        "introduction": "Introducción",
        "window_title": "OPC UA Certificate Manager - Manual de usuario",
        "back": "< Atrás",
        "forward": "Adelante >",
        "search": "Buscar:",
        "clear": "Limpiar",
        "results": "{count} tema(s)",
        "no_results": "No se encontraron temas",
        "missing": "No se encontró el manual de usuario.",
    },
}


def text(key: str, language: str = DEFAULT_LANGUAGE) -> str:
    """Return a help-window text in ``language``, falling back to English."""
    return TEXTS.get(language, {}).get(key) or TEXTS[DEFAULT_LANGUAGE][key]

# Help topic opened with F1 for each main-window tab, in tab order.
TAB_TOPICS: list[tuple[str, str]] = [
    ("USER_GUIDE.md", "ca-certificate-tab"),
    ("USER_GUIDE.md", "issuing-a-server-or-client-certificate"),
    ("USER_GUIDE.md", "issuing-a-server-or-client-certificate"),
    ("USER_GUIDE.md", "issuing-certificates-in-batch"),
    ("USER_GUIDE.md", "certificate-log-and-revocation"),
]


def docs_dir() -> Path:
    """Return the folder holding the manual (also inside a frozen executable)."""
    bundle = getattr(sys, "_MEIPASS", None)
    if bundle:
        return Path(bundle) / "docs"
    return Path(__file__).resolve().parents[2] / "docs"


def manual_folder(language: str = DEFAULT_LANGUAGE) -> Path:
    """Return the folder of the manual in ``language`` (English if not translated)."""
    folder = docs_dir() / language
    if language != DEFAULT_LANGUAGE and (folder / DEFAULT_MANUAL).exists():
        return folder
    return docs_dir()


_HTML_ANCHOR = re.compile(r'^<a id="([^"]+)"></a>$')


def slugify(heading: str) -> str:
    """Return the anchor GitHub generates for a heading."""
    text = re.sub(r"[`*_]", "", heading.strip().lower())
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


@dataclass
class Block:
    """One rendered element of a topic."""

    kind: str  # heading, paragraph, list, code, table, image, rule
    text: str = ""
    anchor: str = ""
    level: int = 0
    items: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)
    ordered: bool = False


@dataclass
class Topic:
    """A ``##`` section of a manual, with its ``###`` subsections."""

    manual: str
    title: str
    anchor: str
    markdown: str
    subsections: list[tuple[str, str]] = field(default_factory=list)  # (title, anchor)
    folder: Path = field(default_factory=lambda: docs_dir())

    @property
    def key(self) -> tuple[str, str]:
        return (self.manual, self.anchor)


def split_topics(manual: str, text: str, folder: Path | None = None, intro_title: str = "Introduction") -> list[Topic]:
    """Split a Markdown file into topics, one per level-2 heading.

    The text before the first ``##`` heading becomes an introduction topic. A
    ``## Contents`` section is dropped because the help window has its own
    contents tree. A ``<a id="..."></a>`` line just before a heading sets that
    heading's anchor (used by translations to keep the English anchors).
    """
    folder = folder or docs_dir()
    topics: list[Topic] = []
    title = intro_title
    anchor = "overview"
    lines: list[str] = []
    in_code = False
    pending_anchor = ""

    def flush() -> None:
        body = "\n".join(lines).strip()
        if body and anchor != "contents":
            subsections: list[tuple[str, str]] = []
            previous = ""
            for line in body.splitlines():
                match = re.match(r"^### (.+)$", line)
                if match:
                    html = _HTML_ANCHOR.match(previous.strip())
                    subsections.append((match.group(1).strip(), html.group(1) if html else slugify(match.group(1))))
                previous = line
            topics.append(Topic(manual, title, anchor, body, subsections, folder))

    for line in text.splitlines():
        if line.startswith("```"):
            in_code = not in_code
        html = None if in_code else _HTML_ANCHOR.match(line.strip())
        if html:
            pending_anchor = html.group(1)
            lines.append(line)
            continue
        if not in_code and line.startswith("# ") and not topics and not lines:
            pending_anchor = ""
            continue  # The manual's own title is shown in the contents tree.
        if not in_code and line.startswith("## "):
            if lines and _HTML_ANCHOR.match(lines[-1].strip()):
                lines.pop()
            flush()
            title = line[3:].strip()
            anchor = pending_anchor or slugify(title)
            lines = []
        else:
            lines.append(line)
        pending_anchor = ""
    flush()
    return topics


def load_manuals(folder: Path | None = None, language: str = DEFAULT_LANGUAGE) -> list[Topic]:
    """Load every manual in :data:`MANUALS`, in ``language`` when translated.

    A manual missing from the translation folder is loaded in English.
    """
    folder = folder or manual_folder(language)
    topics: list[Topic] = []
    for name, _title in MANUALS:
        path = folder / name
        if not path.exists():
            path = docs_dir() / name
        if path.exists():
            topics.extend(
                split_topics(name, path.read_text(encoding="utf-8"), path.parent, text("introduction", language))
            )
    return topics


def find_topic(topics: list[Topic], manual: str, anchor: str = "") -> Topic | None:
    """Return the topic that holds ``anchor`` (a section or subsection) in ``manual``."""
    in_manual = [topic for topic in topics if topic.manual == manual]
    if not anchor:
        return in_manual[0] if in_manual else None
    for topic in in_manual:
        if topic.anchor == anchor or any(sub == anchor for _title, sub in topic.subsections):
            return topic
    return None


def resolve_link(target: str, current_manual: str) -> tuple[str, str, str] | None:
    """Classify a link.

    Returns ``("external", url, "")`` for web links, ``("topic", manual,
    anchor)`` for links to a manual, ``("file", path, "")`` for other files
    relative to ``docs/``, or None for an empty target.
    """
    target = target.strip()
    if not target:
        return None
    if re.match(r"^[a-z]+://", target) or target.startswith("mailto:"):
        return ("external", target, "")
    path, _, anchor = target.partition("#")
    if not path:
        return ("topic", current_manual, anchor)
    name = Path(path).name
    if name in {manual for manual, _title in MANUALS}:
        return ("topic", name, anchor)
    return ("file", path, "")


def search(topics: list[Topic], query: str) -> list[Topic]:
    """Return topics that contain every word of ``query``, best matches first.

    A word in the topic title counts more than a word in its text.
    """
    words = [word for word in query.lower().split() if word]
    if not words:
        return []
    scored: list[tuple[int, int, Topic]] = []
    for index, topic in enumerate(topics):
        title = topic.title.lower() + " " + " ".join(sub for sub, _ in topic.subsections).lower()
        body = topic.markdown.lower()
        if all(word in title or word in body for word in words):
            score = sum(10 * title.count(word) + body.count(word) for word in words)
            scored.append((-score, index, topic))
    return [topic for _score, _index, topic in sorted(scored, key=lambda item: item[:2])]


def snippet(topic: Topic, query: str, width: int = 90) -> str:
    """Return a short plain-text excerpt around the first match of ``query``."""
    plain = re.sub(r"<[^>]+>", "", topic.markdown)
    plain = re.sub(r"[`*|#>]", "", plain)
    plain = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", plain)
    plain = re.sub(r"\s+", " ", plain).strip()
    words = query.lower().split()
    position = min((plain.lower().find(word) for word in words if word in plain.lower()), default=0)
    start = max(0, position - width // 3)
    excerpt = plain[start : start + width]
    return ("..." if start else "") + excerpt + ("..." if start + width < len(plain) else "")


_TABLE_SEPARATOR = re.compile(r"^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?$")
_LIST_ITEM = re.compile(r"^(\s*)([-*]|\d+\.)\s+(.*)$")
_IMAGE = re.compile(r"^!\[([^\]]*)\]\(([^)]+)\)$")


def _table_cells(line: str) -> list[str]:
    line = line.strip().strip("|")
    return [cell.strip() for cell in re.split(r"(?<!\\)\|", line)]


def parse_blocks(markdown: str) -> list[Block]:
    """Parse the Markdown subset used by the manual into blocks."""
    blocks: list[Block] = []
    lines = markdown.splitlines()
    index = 0
    paragraph: list[str] = []
    pending_anchor = ""

    def end_paragraph() -> None:
        if paragraph:
            blocks.append(Block("paragraph", " ".join(part.strip() for part in paragraph)))
            paragraph.clear()

    while index < len(lines):
        line = lines[index]
        stripped = line.strip()

        if stripped.startswith("```"):
            end_paragraph()
            code: list[str] = []
            index += 1
            while index < len(lines) and not lines[index].strip().startswith("```"):
                code.append(lines[index])
                index += 1
            blocks.append(Block("code", "\n".join(code)))
            index += 1
            continue

        html = _HTML_ANCHOR.match(stripped)
        if html:
            end_paragraph()
            pending_anchor = html.group(1)
            index += 1
            continue

        heading = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if heading:
            end_paragraph()
            title = heading.group(2).strip()
            blocks.append(Block("heading", title, anchor=pending_anchor or slugify(title), level=len(heading.group(1))))
            pending_anchor = ""
            index += 1
            continue

        if stripped.startswith("|") and index + 1 < len(lines) and _TABLE_SEPARATOR.match(lines[index + 1].strip()):
            end_paragraph()
            rows = [_table_cells(stripped)]
            index += 2
            while index < len(lines) and lines[index].strip().startswith("|"):
                rows.append(_table_cells(lines[index]))
                index += 1
            blocks.append(Block("table", rows=rows))
            continue

        image = _IMAGE.match(stripped)
        if image:
            end_paragraph()
            blocks.append(Block("image", image.group(2), items=[image.group(1)]))
            index += 1
            continue

        item = _LIST_ITEM.match(line)
        if item and not item.group(1):
            end_paragraph()
            ordered = item.group(2)[0].isdigit()
            items: list[str] = []
            while index < len(lines):
                match = _LIST_ITEM.match(lines[index])
                if match and not match.group(1):
                    items.append(match.group(3).strip())
                elif lines[index].startswith((" ", "\t")) and lines[index].strip() and items:
                    sub = _LIST_ITEM.match(lines[index])
                    # Nested items are shown indented under their parent.
                    items[-1] += "\n" + ("• " + sub.group(3).strip() if sub else lines[index].strip())
                else:
                    break
                index += 1
            blocks.append(Block("list", items=items, ordered=ordered))
            continue

        if stripped in {"---", "***"}:
            end_paragraph()
            blocks.append(Block("rule"))
            index += 1
            continue

        if not stripped:
            end_paragraph()
        else:
            paragraph.append(stripped)
        index += 1

    end_paragraph()
    return blocks


_INLINE = re.compile(r"(`[^`]+`)|(\*\*[^*]+\*\*)|(\[[^\]]+\]\([^)]+\))")


def parse_inline(text: str) -> list[tuple[str, str, str]]:
    """Split text into ``(style, text, link)`` runs.

    ``style`` is ``plain``, ``code``, ``bold``, or ``link`` (with the target in
    ``link``).
    """
    runs: list[tuple[str, str, str]] = []
    position = 0
    for match in _INLINE.finditer(text):
        if match.start() > position:
            runs.append(("plain", text[position : match.start()], ""))
        token = match.group(0)
        if match.group(1):
            runs.append(("code", token[1:-1], ""))
        elif match.group(2):
            runs.append(("bold", token[2:-2], ""))
        else:
            label, target = re.match(r"\[([^\]]+)\]\(([^)]+)\)", token).groups()  # type: ignore[union-attr]
            runs.append(("link", label.replace("`", ""), target))
        position = match.end()
    if position < len(text):
        runs.append(("plain", text[position:], ""))
    return [(style, value.replace("\\|", "|"), link) for style, value, link in runs]
