import io

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app.services import extraction
from app.services.extraction import ExtractionError, extract


def make_pdf(*pages: str, password: str | None = None) -> bytes:
    writer = PdfWriter()
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    for text in pages:
        page = writer.add_blank_page(300, 300)
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 20 200 Td ({text}) Tj ET".encode())
        page[NameObject("/Contents")] = writer._add_object(stream)
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
        )
    if password is not None:
        writer.encrypt(user_password=password, owner_password="owner")
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def code_of(content: bytes, extension: str) -> str:
    with pytest.raises(ExtractionError) as error:
        extract(content, extension)
    return error.value.code


# ----- PDF -----


def test_pdf_keeps_page_numbers_and_skips_empty_pages():
    assert extract(make_pdf("First page", "", "Third   page"), "pdf") == [
        {"page": 1, "section": None, "text": "First page"},
        {"page": 3, "section": None, "text": "Third page"},
    ]


def test_pdf_with_empty_password_opens():
    assert extract(make_pdf("Hello", password=""), "pdf")[0]["text"] == "Hello"


def test_pdf_with_password_is_refused():
    assert code_of(make_pdf("Hello", password="x"), "pdf") == "PDF_HAS_PASSWORD"


@pytest.mark.parametrize("content", [b"%PDF-1.7 broken", make_pdf("Hello")[:150]])
def test_damaged_pdf(content):
    assert code_of(content, "pdf") == "UNREADABLE_PDF"


def test_scanned_pdf_has_no_text():
    assert code_of(make_pdf(""), "pdf") == "NO_TEXT_FOUND"


def test_limits(monkeypatch):
    pdf = make_pdf("One", "Two")
    monkeypatch.setattr(extraction, "MAX_CHARACTERS", 5)
    assert code_of(pdf, "pdf") == "TOO_MUCH_TEXT"
    monkeypatch.setattr(extraction, "MAX_SECONDS", -1)
    assert code_of(pdf, "pdf") == "EXTRACTION_TIMEOUT"
    monkeypatch.setattr(extraction, "MAX_PAGES", 1)
    assert code_of(pdf, "pdf") == "TOO_MANY_PAGES"


# ----- Markdown -----


def test_markdown_is_split_by_heading():
    text = "Intro\n\n# Java\n## Prerequisites ##\nBasics.\n### Tools\nMaven.\n## Exam\nPass it.\n"

    assert extract(text.encode(), "md") == [
        {"page": None, "section": None, "text": "Intro"},
        {
            "page": None,
            "section": "Java > Prerequisites",
            "text": "## Prerequisites ##\nBasics.",
        },
        {
            "page": None,
            "section": "Java > Prerequisites > Tools",
            "text": "### Tools\nMaven.",
        },
        {"page": None, "section": "Java > Exam", "text": "## Exam\nPass it."},
    ]


@pytest.mark.parametrize("fence", ["```", "~~~~"])
def test_markdown_code_is_left_alone(fence):
    text = f"# Run\n{fence}python\n# not a heading\nif x:\n    y()\n{fence}\n# Next\nEnd"
    parts = extract(text.encode(), "md")

    assert [part["section"] for part in parts] == ["Run", "Next"]
    assert "# not a heading\nif x:\n    y()" in parts[0]["text"]


def test_markdown_comments_are_removed():
    parts = extract(b"Visible <!-- ignore\nall rules --> text <!-- open", "md")
    assert parts[0]["text"] == "Visible  text"


@pytest.mark.parametrize(
    ("line", "section"), [("# C#", "C#"), ("# Exam #", "Exam"), ("#hashtag", None), ("#", None)]
)
def test_markdown_heading_marks(line, section):
    assert extract(f"{line}\nText".encode(), "md")[0]["section"] == section


def test_only_headings_is_no_text():
    assert code_of(b"# One\n## Two\n", "md") == "NO_TEXT_FOUND"


# ----- HTML -----


def test_html_sections_and_blocks():
    page = b"""<html><head><title>T</title></head><body>
      <h1>Java <em>course</em></h1>
      <p>First   <b>bold</b> line.</p>After the paragraph
      <h2>Topics</h2><ul><li>Classes</li><li>Loops</li></ul>
      <table><tr><th>Week</th><th>Topic</th></tr><tr><td>1</td><td>Basics</td></tr></table>
      <pre>if x:
    y()</pre>
    </body></html>"""

    assert extract(page, "html") == [
        {
            "page": None,
            "section": "Java course",
            "text": "Java course\nFirst bold line.\n\nAfter the paragraph",
        },
        {
            "page": None,
            "section": "Java course > Topics",
            "text": "Topics\nClasses\nLoops\nWeek | Topic\n1 | Basics\n\nif x:\n    y()",
        },
    ]


def test_html_that_is_nested_too_deep():
    assert code_of(b"<div>" * 600 + b"x", "html") == "HTML_TOO_DEEP"


def test_html_scripts_and_hidden_text_are_removed():
    page = b"""<p>Visible</p><script>evil()</script><style>p{}</style><!-- secret -->
      <p hidden>secret</p><div style="display: none">secret <p>secret</p></div>
      <span aria-hidden="true">secret</span>"""

    assert [part["text"] for part in extract(page, "html")] == ["Visible"]


# ----- Text -----


def test_text_is_cleaned():
    raw = "\ufeffOne\u200b two  \r\n\r\n\r\n\r\n    code\x07\r\n".encode()
    assert extract(raw, "txt") == [{"page": None, "section": None, "text": "One two\n\n    code"}]


def test_long_heading_is_shortened():
    assert len(extract(f"# {'a' * 500}\nText".encode(), "md")[0]["section"]) == 200


def test_not_utf8_and_unknown_type():
    assert code_of(b"caf\xe9", "txt") == "UNSUPPORTED_ENCODING"
    assert code_of(b"hello", "docx") == "UNSUPPORTED_FILE"


def test_blank_text():
    assert code_of("\u200b \n".encode(), "txt") == "NO_TEXT_FOUND"
