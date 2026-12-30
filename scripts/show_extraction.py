"""Shows what M2 receives for a file: python -m scripts.show_extraction guide.pdf"""

import sys
from pathlib import Path

from app.core.errors import ApiError
from app.services.extraction import ExtractionError, extract
from app.services.file_validation import check_file


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python -m scripts.show_extraction <file>")
    sys.stdout.reconfigure(encoding="utf-8")
    path = Path(sys.argv[1])
    content = path.read_bytes()
    try:
        parts = extract(content, check_file(path.name, content))
    except (ApiError, ExtractionError) as error:
        raise SystemExit(f"Refused: {error.code}") from None
    for part in parts:
        print(f"--- page={part['page']} section={part['section']} length={len(part['text'])}")
        print(part["text"], "\n")
    print(f"{len(parts)} parts")


if __name__ == "__main__":
    main()
