"""Decides if an uploaded file is allowed. Looks at the content, not the browser's file type."""

import re

from app.core.errors import ApiError

# Extension -> the extension we store.
_ALLOWED = {
    "pdf": "pdf",
    "md": "md",
    "markdown": "md",
    "txt": "txt",
    "html": "html",
    "htm": "html",
}
_HTML_TAG = re.compile(r"<(!doctype html|html|head|body|h[1-6]|p|div|article|section)\b", re.I)


def clean_file_name(raw: str | None) -> str:
    """Only the name, without folders or control characters. It is shown, never used as a path."""
    name = re.split(r"[/\\]", raw or "")[-1]
    name = "".join(char for char in name if char.isprintable()).strip()
    if not name or name.startswith("."):
        raise ApiError(400, "INVALID_FILE_NAME", "The file needs a name")
    if len(name) > 255:
        raise ApiError(400, "INVALID_FILE_NAME", "The file name is too long")
    return name


def check_file(name: str, content: bytes) -> str:
    """Returns the extension to store, or raises ApiError."""
    extension = _ALLOWED.get(name.rpartition(".")[2].lower()) if "." in name else None
    if extension is None:
        raise ApiError(415, "UNSUPPORTED_FILE", "Use a PDF, Markdown, TXT or HTML file")
    if not content.strip():
        raise ApiError(400, "EMPTY_FILE", "The file is empty")

    mismatch = ApiError(415, "FILE_CONTENT_MISMATCH", f"This is not a real .{extension} file")
    if extension == "pdf":
        if not content.startswith(b"%PDF-"):
            raise mismatch
        return extension

    if content.startswith(b"%PDF-") or b"\x00" in content:
        raise mismatch
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ApiError(415, "UNSUPPORTED_ENCODING", "Save the file as UTF-8") from error
    if extension == "html" and not _HTML_TAG.search(text):
        raise mismatch
    return extension
