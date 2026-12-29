import pytest

from app.core.errors import ApiError
from app.services.file_validation import check_file, clean_file_name


@pytest.mark.parametrize(
    ("name", "content", "extension"),
    [
        ("a.PDF", b"%PDF-1.7 ...", "pdf"),
        ("a.markdown", b"# Title", "md"),
        ("a.txt", "caf\u00e9".encode(), "txt"),
        ("a.htm", b"<!DOCTYPE html><p>Hi</p>", "html"),
    ],
)
def test_allowed_files(name, content, extension):
    assert check_file(name, content) == extension


@pytest.mark.parametrize(
    ("name", "content", "code"),
    [
        ("a.exe", b"MZ", "UNSUPPORTED_FILE"),
        ("a.pdf.exe", b"%PDF-1.7", "UNSUPPORTED_FILE"),
        ("pdf", b"%PDF-1.7", "UNSUPPORTED_FILE"),
        ("a.txt", b"  \n", "EMPTY_FILE"),
        ("a.pdf", b"MZ not a pdf", "FILE_CONTENT_MISMATCH"),
        ("a.txt", b"%PDF-1.7", "FILE_CONTENT_MISMATCH"),
        ("a.md", b"abc\x00def", "FILE_CONTENT_MISMATCH"),
        ("a.html", b"just words", "FILE_CONTENT_MISMATCH"),
        ("a.txt", b"caf\xe9", "UNSUPPORTED_ENCODING"),
    ],
)
def test_refused_files(name, content, code):
    with pytest.raises(ApiError) as error:
        check_file(name, content)
    assert error.value.code == code


@pytest.mark.parametrize(
    ("raw", "clean"),
    [
        ("../../etc/guide.txt", "guide.txt"),
        ("C:\\Users\\me\\guide.txt", "guide.txt"),
        ("gui\nde.txt", "guide.txt"),
    ],
)
def test_file_name_is_cleaned(raw, clean):
    assert clean_file_name(raw) == clean


@pytest.mark.parametrize("raw", [None, "", "folder/", "..", "a" * 252 + ".txt"])
def test_bad_file_names(raw):
    with pytest.raises(ApiError):
        clean_file_name(raw)
