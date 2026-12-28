import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def app() -> FastAPI:
    # _env_file=None: tests must not depend on your own .env.
    return create_app(Settings(_env_file=None, app_env="local"))


@pytest.fixture
def client(app: FastAPI) -> TestClient:
    # False: get the 500 response like a real caller would, not the Python exception.
    return TestClient(app, raise_server_exceptions=False)
