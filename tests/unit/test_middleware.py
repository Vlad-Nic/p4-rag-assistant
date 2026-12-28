import uuid

import pytest


def test_new_request_id_when_none_sent(client):
    uuid.UUID(client.get("/health").headers["X-Request-Id"])


def test_safe_request_id_is_kept(client):
    response = client.get("/health", headers={"X-Request-Id": "abc-123"})
    assert response.headers["X-Request-Id"] == "abc-123"


@pytest.mark.parametrize("bad", ["has space", "a" * 65, "<script>"])
def test_unsafe_request_id_is_replaced(client, bad):
    response = client.get("/health", headers={"X-Request-Id": bad})
    uuid.UUID(response.headers["X-Request-Id"])
