from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_defaults_match_p3_token_contract():
    settings = Settings(_env_file=None)

    assert settings.jwt_issuer == "lms-identity-service"
    assert settings.jwt_audience == "lms-api"


def test_printing_settings_hides_database_password():
    settings = Settings(_env_file=None, database_url="mysql+pymysql://u:hidden@localhost/db")
    assert "hidden" not in repr(settings)


def test_swagger_open_locally_and_closed_in_production():
    local = TestClient(create_app(Settings(_env_file=None, app_env="local")))
    production = TestClient(create_app(Settings(_env_file=None, app_env="production")))

    assert local.get("/docs").status_code == 200
    assert production.get("/docs").status_code == 404
    assert production.get("/openapi.json").status_code == 404
