from uuid import UUID

import pytest
from pydantic import ValidationError

from app.schemas.ask import AskRequest

COURSE = "10000000-0000-4000-8000-000000000001"


def test_valid_question_is_trimmed():
    request = AskRequest(question="  What is Java?  ", course_id=COURSE)

    assert request.question == "What is Java?"
    assert request.course_id == UUID(COURSE)
    assert request.session_id is None


def test_longest_question_is_accepted():
    assert len(AskRequest(question="a" * 4000).question) == 4000


@pytest.mark.parametrize(
    ("body", "field", "error"),
    [
        ({}, "question", "missing"),
        ({"question": "hi"}, "question", "string_too_short"),
        ({"question": "     "}, "question", "string_too_short"),
        ({"question": "a" * 4001}, "question", "string_too_long"),
        ({"question": "What is Java?", "role": "ADMIN"}, "role", "extra_forbidden"),
        ({"question": "What is Java?", "course_id": "java"}, "course_id", "uuid_parsing"),
    ],
)
def test_invalid_request_is_rejected(body, field, error):
    with pytest.raises(ValidationError) as caught:
        AskRequest(**body)

    details = caught.value.errors()
    assert [(item["loc"], item["type"]) for item in details] == [((field,), error)]
