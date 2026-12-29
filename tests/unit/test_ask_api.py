from uuid import UUID

import pytest

from app.schemas.ask import Source
from app.services.ask_service import AskResult, get_ask_service

URL = "/api/v1/ask"
QUESTION = {"question": "What is Java?"}
LEARNER_ID = "00000000-0000-4000-8000-000000000004"
COURSE = "10000000-0000-4000-8000-000000000001"
SESSION = "20000000-0000-4000-8000-000000000001"


class FakeAskService:
    def __init__(self):
        self.calls = []

    async def answer(self, question, principal, course_id=None, session_id=None):
        self.calls.append((question, principal, course_id, session_id))
        return AskResult(
            answer="A programming language.",
            sources=[Source(document="java.pdf", chunk_id="java-v1-p004-c02", page=4)],
            grounded=True,
            session_id=session_id,
        )


@pytest.fixture
def service(app):
    fake = FakeAskService()
    app.dependency_overrides[get_ask_service] = lambda: fake
    return fake


@pytest.fixture
def learner(make_token):
    return {"Authorization": f"Bearer {make_token('LEARNER', sub=LEARNER_ID)}"}


def test_learner_gets_an_answer_with_sources(client, service, learner):
    response = client.post(URL, headers=learner, json=QUESTION | {"session_id": SESSION})

    assert response.status_code == 200
    assert response.json() == {
        "answer": "A programming language.",
        "sources": [
            {
                "document": "java.pdf",
                "chunk_id": "java-v1-p004-c02",
                "page": 4,
                "section": None,
            }
        ],
        "grounded": True,
        "request_id": response.headers["X-Request-Id"],
        "session_id": SESSION,
    }


def test_service_gets_the_user_from_the_token(client, service, learner):
    client.post(URL, headers=learner, json=QUESTION | {"course_id": COURSE, "session_id": SESSION})

    question, principal, course_id, session_id = service.calls[0]
    assert question == "What is Java?"
    assert principal.user_id == LEARNER_ID
    assert principal.roles == {"LEARNER"}
    assert course_id == UUID(COURSE)
    assert session_id == UUID(SESSION)


def test_no_token_is_401(client, service):
    assert client.post(URL, json=QUESTION).status_code == 401
    assert service.calls == []


@pytest.mark.parametrize(
    "body", [{}, {"question": "  "}, QUESTION | {"role": "ADMIN"}, QUESTION | {"course_id": "java"}]
)
def test_bad_request_is_400(client, service, learner, body):
    response = client.post(URL, headers=learner, json=body)

    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_FAILED"
    assert service.calls == []


def test_no_ask_service_yet_is_503(client, learner):
    response = client.post(URL, headers=learner, json=QUESTION)

    assert response.status_code == 503
    assert response.json()["code"] == "ASSISTANT_UNAVAILABLE"
