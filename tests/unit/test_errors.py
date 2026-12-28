import pytest
from fastapi import HTTPException
from pydantic import BaseModel

from app.core.errors import ApiError

P3_FIELDS = {"timestamp", "status", "code", "message", "path", "traceId", "fieldErrors"}


class Body(BaseModel):
    question: str


@pytest.fixture
def error_client(app, client):
    @app.get("/boom")
    def boom():
        raise RuntimeError("secret detail")

    @app.get("/custom")
    def custom():
        raise ApiError(415, "UNSUPPORTED_FILE", "File type not allowed")

    @app.get("/private")
    def private():
        raise HTTPException(401, "Authentication required", {"WWW-Authenticate": "Bearer"})

    @app.post("/body")
    def body(payload: Body):
        return payload

    return client


def test_unknown_path_uses_p3_error_body(client):
    response = client.get("/nope")

    assert response.status_code == 404
    assert response.json().keys() == P3_FIELDS
    assert response.json()["code"] == "NOT_FOUND"
    assert response.json()["path"] == "/nope"
    assert response.json()["traceId"] == response.headers["X-Request-Id"]


def test_validation_error_is_400_with_field(error_client):
    response = error_client.post("/body", json={})

    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_FAILED"
    assert response.json()["fieldErrors"][0]["field"] == "question"


def test_api_error_keeps_status_and_code(error_client):
    response = error_client.get("/custom")

    assert response.status_code == 415
    assert response.json()["code"] == "UNSUPPORTED_FILE"


def test_http_error_keeps_headers(error_client):
    response = error_client.get("/private")

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_unexpected_error_hides_details(error_client):
    response = error_client.get("/boom")

    assert response.status_code == 500
    assert response.json()["code"] == "INTERNAL_ERROR"
    assert "secret detail" not in response.text
    assert response.json()["traceId"] == response.headers["X-Request-Id"]
