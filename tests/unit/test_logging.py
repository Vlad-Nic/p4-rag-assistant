import json
import logging

from app.core.logging import JsonFormatter


def test_log_line_is_json():
    record = logging.LogRecord("app.x", logging.INFO, "f.py", 1, "hello %s", ("team",), None)
    entry = json.loads(JsonFormatter().format(record))

    assert entry["message"] == "hello team"
    assert entry["level"] == "INFO"
