"""Runs only when TEST_DATABASE_URL points to an empty MySQL. CI always runs it."""

import os
from concurrent.futures import ThreadPoolExecutor

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy.orm import Session

from app.repositories.database import Base, get_engine
from app.repositories.models import Visibility
from app.repositories.storage import LocalStorage
from app.services.ingestion import IngestionService

URL = os.getenv("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL is not set")


@pytest.fixture
def engine():
    config = Config("alembic.ini")
    config.attributes["url"] = URL
    command.upgrade(config, "head")
    yield get_engine(URL)
    command.downgrade(config, "base")


def test_migration_matches_the_models(engine):
    with engine.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        assert compare_metadata(context, Base.metadata) == []


def test_same_file_uploaded_eight_times_at_once(engine, tmp_path):
    def upload(_):
        with Session(engine) as session:
            result = IngestionService(session, LocalStorage(tmp_path)).upload(
                file_name="guide.txt",
                content=b"hello",
                source_type="course_material",
                course_id=None,
                visibility=Visibility.COURSE,
                uploaded_by="00000000-0000-4000-8000-000000000001",
            )
            return result.document.id, result.duplicate

    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(upload, range(8)))

    assert len({document_id for document_id, _ in results}) == 1
    assert [duplicate for _, duplicate in results].count(False) == 1
    assert len([p for p in tmp_path.rglob("*") if p.is_file()]) == 1
