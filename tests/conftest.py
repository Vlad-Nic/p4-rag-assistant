import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core import security
from app.core.config import Settings
from app.main import create_app
from app.repositories import models  # noqa: F401  (registers the tables)
from app.repositories.database import Base, get_engine

ADMIN_ID = "00000000-0000-4000-8000-000000000001"


@pytest.fixture
def settings(tmp_path) -> Settings:
    # _env_file=None: tests must not depend on your own .env.
    return Settings(
        _env_file=None,
        app_env="local",
        database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
        storage_dir=tmp_path / "storage",
        max_upload_mb=1,
    )


@pytest.fixture
def app(settings) -> FastAPI:
    engine = get_engine(settings.database_url.get_secret_value())
    Base.metadata.create_all(engine)
    yield create_app(settings)
    engine.dispose()


@pytest.fixture
def client(app: FastAPI) -> TestClient:
    # False: get the 500 response like a real caller would, not the Python exception.
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture(scope="session")
def private_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def make_token(private_key, monkeypatch):
    """Makes tokens like identity-service does. No running P3 needed."""
    fake_jwks = SimpleNamespace(
        get_signing_key_from_jwt=lambda _: SimpleNamespace(key=private_key.public_key())
    )
    monkeypatch.setattr(security, "get_jwks_client", lambda _: fake_jwks)

    def make(role="ADMIN", key=None, algorithm="RS256", **changes):
        now = int(time.time())
        claims = {
            "iss": "lms-identity-service",
            "aud": "lms-api",
            "sub": ADMIN_ID,
            "roles": [role],
            "status": "ACTIVE",
            "iat": now,
            "exp": now + 900,
        } | changes
        claims = {name: value for name, value in claims.items() if value is not None}
        return jwt.encode(claims, key or private_key, algorithm=algorithm, headers={"kid": "k1"})

    return make


@pytest.fixture
def admin(make_token):
    return {"Authorization": f"Bearer {make_token('ADMIN')}"}
