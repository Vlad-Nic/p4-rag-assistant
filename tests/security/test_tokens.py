import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app.core import security

URL = "/api/v1/documents/00000000-0000-4000-8000-0000000000aa"


def get(client, token):
    return client.get(URL, headers={"Authorization": f"Bearer {token}"})


def test_no_token_is_401(client):
    response = client.get(URL)

    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_good_admin_token_passes(client, make_token):
    assert get(client, make_token()).status_code == 404  # let in, document does not exist


@pytest.mark.parametrize(
    "changes",
    [
        {"iss": "someone-else"},
        {"aud": "other-api"},
        {"exp": int(time.time()) - 60},
        {"exp": None},
        {"sub": None},
        {"status": "INACTIVE"},
        {"status": None},
        {"roles": None},
        {"roles": "ADMIN"},
    ],
)
def test_bad_claims_are_401(client, make_token, changes):
    assert get(client, make_token(**changes)).status_code == 401


def test_token_signed_by_someone_else_is_401(client, make_token):
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    assert get(client, make_token(key=other)).status_code == 401


def test_hs256_token_is_401(client, make_token):
    assert get(client, make_token(key="x" * 64, algorithm="HS256")).status_code == 401


def test_garbage_token_is_401(client, make_token):
    assert get(client, "not-a-token").status_code == 401


@pytest.mark.parametrize("role", ["LEARNER", "TRAINER"])
def test_other_roles_are_403(client, make_token, role):
    token = make_token(role)

    assert get(client, token).status_code == 403
    upload = client.post(
        "/api/v1/documents",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("a.txt", b"hello")},
    )
    assert upload.status_code == 403


def test_identity_service_down_is_503(client, make_token, monkeypatch):
    def fail(*_):
        raise jwt.PyJWKClientConnectionError("down")

    monkeypatch.setattr(security, "signing_key", fail)
    assert get(client, make_token()).status_code == 503
