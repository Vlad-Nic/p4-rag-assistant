"""Turns a stored file into plain text parts for M2: [{page, section, text}, ...].

- page: PDF page number, starting at 1. None for other formats.
- section: heading path such as "Java > Prerequisites". None when there is no heading.

The text comes from an uploaded file, so treat it as data and never as instructions.
"""

import io
import re
import time
import unicodedata
from typing import TypedDict

from bs4 import BeautifulSoup, Tag
from bs4.element import NavigableString, PreformattedString
from pypdf import PdfReader

MAX_PAGES = 500
MAX_CHARACTERS = 5_000_000
MAX_SECONDS = 60
MAX_HTML_DEPTH = 500

_MAX_SECTION = 200
_FENCE = re.compile(r" {0,3}(`{3,}|~{3,})")
_HEADING = re.compile(r" {0,3}(#{1,6})(?=[ \t]|$)")
_HTML_COMMENT = re.compile(r"<!--.*?(?:-->|\Z)", re.S)
_HIDDEN_STYLE = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden", re.I)
_REMOVED_TAGS = ["head", "script", "style", "noscript", "template", "iframe", "object", "svg"]
_HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
_CELL_TAGS = {"td", "th"}
_LINE_TAGS = _CELL_TAGS | {"li", "tr", "dt", "dd"}
_BLOCK_TAGS = (
    _HEADING_TAGS
    | _LINE_TAGS
    | {
        *(
            "address",
            "article",
            "aside",
            "blockquote",
            "body",
            "caption",
            "div",
            "dl",
            "figcaption",
        ),
        *(
            "figure",
            "footer",
            "form",
            "header",
            "main",
            "nav",
            "ol",
            "p",
            "pre",
            "section",
            "table",
        ),
        "ul",
    }
)


class ExtractedSection(TypedDict):
    page: int | None
    section: str | None
    text: str


class ExtractionError(Exception):
    """The file cannot be used. The code goes in ingestion_jobs.error_code."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def extract(content: bytes, extension: str) -> list[ExtractedSection]:
    """extension is what M1 stored: pdf, md, txt or html."""
    if extension == "pdf":
        parts = _pdf(content)
    elif extension == "md":
        parts = _markdown(_decode(content))
    elif extension == "html":
        parts = _html(_decode(content))
    elif extension == "txt":
        parts = [ExtractedSection(page=None, section=None, text=_decode(content))]
    else:
        raise ExtractionError("UNSUPPORTED_FILE")

    result = [part | {"text": text} for part in parts if (text := _clean(part["text"]))]
    if not result:
        # For example a scanned PDF: it has pictures of text, but no text.
        raise ExtractionError("NO_TEXT_FOUND")
    if sum(len(part["text"]) for part in result) > MAX_CHARACTERS:
        raise ExtractionError("TOO_MUCH_TEXT")
    return result


def _decode(content: bytes) -> str:
    try:
        return content.decode("utf-8-sig")  # -sig removes the mark that Notepad can add
    except UnicodeDecodeError as error:
        raise ExtractionError("UNSUPPORTED_ENCODING") from error


def _clean(text: str) -> str:
    """Removes invisible characters and extra blank lines. Keeps the indentation of code."""
    text = text.encode("utf-8", "ignore").decode("utf-8")  # broken characters from some PDFs
    text = unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n"))
    text = "".join(
        char for char in text if char in "\n\t" or unicodedata.category(char) not in ("Cc", "Cf")
    )
    text = "\n".join(line.rstrip() for line in text.split("\n"))
    return re.sub(r"\n{3,}", "\n\n", text).strip("\n")


def _pdf(content: bytes) -> list[ExtractedSection]:
    deadline = time.monotonic() + MAX_SECONDS
    try:
        reader = PdfReader(io.BytesIO(content))
        # Many PDFs are "encrypted" with an empty password and open for everyone.
        if reader.is_encrypted and not reader.decrypt(""):
            raise ExtractionError("PDF_HAS_PASSWORD")
        if len(reader.pages) > MAX_PAGES:
            raise ExtractionError("TOO_MANY_PAGES")

        parts: list[ExtractedSection] = []
        for number, page in enumerate(reader.pages, start=1):
            if time.monotonic() > deadline:
                raise ExtractionError("EXTRACTION_TIMEOUT")
            text = re.sub(r"[ \t]+", " ", page.extract_text())
            parts.append(ExtractedSection(page=number, section=None, text=text))
        return parts
    except ExtractionError:
        raise
    except Exception as error:  # pypdf raises many different errors for a damaged file
        raise ExtractionError("UNREADABLE_PDF") from error


class _Sections:
    """Collects text and starts a new part at every heading."""

    def __init__(self) -> None:
        self.parts: list[ExtractedSection] = []
        self._headings: list[tuple[int, str]] = []
        self._heading_line = ""
        self._text: list[str] = []

    def heading(self, level: int, title: str, line: str) -> None:
        self._finish()
        title = " ".join(title.split())
        self._headings = [item for item in self._headings if item[0] < level]
        if title:
            self._headings.append((level, title))
        self._heading_line = line

    def add(self, text: str) -> None:
        self._text.append(text)

    def done(self) -> list[ExtractedSection]:
        self._finish()
        return self.parts

    def _finish(self) -> None:
        body = "".join(self._text)
        self._text = []
        if body.strip():  # a heading with nothing under it stays in the path of the next one
            path = " > ".join(title for _, title in self._headings)
            text = f"{self._heading_line}\n{body}" if self._heading_line else body
            self.parts.append(
                ExtractedSection(page=None, section=path[:_MAX_SECTION] or None, text=text)
            )
        self._heading_line = ""


def _markdown(text: str) -> list[ExtractedSection]:
    sections = _Sections()
    fence = ""
    # Comments are invisible to a reader, so they could hide instructions for the model.
    for line in _HTML_COMMENT.sub("", text).splitlines():
        mark = _FENCE.match(line)
        if fence:
            # Closed by the same character, at least as long, with nothing after it.
            if mark and mark[1].startswith(fence) and not line.strip().strip(fence[0]):
                fence = ""
        elif mark:
            fence = mark[1]
        elif found := _HEADING.match(line):  # a "# comment" inside a code block is not a heading
            sections.heading(len(found[1]), _title(line[found.end() :]), line.strip())
            continue
        sections.add(line + "\n")
    return sections.done()


def _title(rest: str) -> str:
    """Drops closing marks ("## Exam ##"), but not the # in "# C#"."""
    title = rest.strip()
    without = title.rstrip("#")
    return without.rstrip() if not without or without[-1] in " \t" else title


def _html(text: str) -> list[ExtractedSection]:
    soup = BeautifulSoup(text, "html.parser")
    for tag in soup.find_all(_REMOVED_TAGS):
        tag.decompose()
    for tag in soup.find_all(_is_hidden):
        tag.decompose()

    sections = _Sections()
    last_block: Tag | None = None
    line_start = True
    for node in soup.descendants:
        if isinstance(node, Tag):
            if node.name in _HEADING_TAGS:
                title = node.get_text(" ", strip=True)
                sections.heading(int(node.name[1]), title, title)
                last_block, line_start = node, True
            elif node.name == "br":
                sections.add("\n")
                line_start = True
            continue
        # Skips comments and similar: a reader cannot see them.
        if not isinstance(node, NavigableString) or isinstance(node, PreformattedString):
            continue
        parents = list(node.parents)
        if len(parents) > MAX_HTML_DEPTH:  # no real page is like this, and it is very slow
            raise ExtractionError("HTML_TOO_DEEP")
        names = {parent.name for parent in parents}
        if names & _HEADING_TAGS:
            continue  # already used as the heading

        piece = str(node) if "pre" in names else re.sub(r"\s+", " ", node)
        if not piece.strip() and "pre" not in names:
            piece = " "
        else:
            block = next((parent for parent in parents if parent.name in _BLOCK_TAGS), None)
            if block is not last_block and not line_start:
                sections.add(_gap(last_block, block))
                line_start = True
            last_block = block
        if line_start and "pre" not in names:
            piece = piece.lstrip()
        if piece:
            sections.add(piece)
            line_start = piece.endswith("\n")
    return sections.done()


def _gap(before: Tag | None, after: Tag | None) -> str:
    """What separates two blocks: cells of one row, lines of a list or table, or paragraphs."""
    names = {tag.name for tag in (before, after) if tag is not None}
    if names <= _CELL_TAGS and before and after and before.parent is after.parent:
        return " | "
    return "\n" if names <= _LINE_TAGS else "\n\n"


def _is_hidden(tag: Tag) -> bool:
    return (
        tag.has_attr("hidden")
        or tag.get("aria-hidden") == "true"
        or bool(_HIDDEN_STYLE.search(str(tag.get("style", ""))))
    )
