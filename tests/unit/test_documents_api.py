import pytest
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.repositories.database import get_engine
from app.repositories.documents import DocumentRepository
from app.repositories.models import Document, IngestionJob
from tests.conftest import ADMIN_ID

URL = "/api/v1/documents"
COURSE = "10000000-0000-4000-8000-000000000001"


@pytest.fixture
def upload(client, admin):
    def send(content=b"hello", name="guide.txt", **form):
        return client.post(URL, headers=admin, files={"file": (name, content)}, data=form)

    return send


@pytest.fixture
def db(app, settings):
    with Session(get_engine(settings.database_url.get_secret_value())) as session:
        yield session


def stored_files(settings):
    return [path for path in settings.storage_dir.rglob("*") if path.is_file()]


def test_upload_is_stored_and_queued(upload, client, admin, db, settings):
    response = upload(course_id=COURSE, visibility="trainer")

    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "QUEUED"
    assert body["version"] == 1
    assert body["duplicate"] is False

    document = db.get(Document, body["document_id"])
    assert document.uploaded_by == ADMIN_ID
    assert (settings.storage_dir / document.object_key).read_bytes() == b"hello"
    assert db.scalars(select(IngestionJob)).one().document_id == document.id

    status = client.get(body["status_url"], headers=admin).json()
    assert status["source_name"] == "guide.txt"
    assert status["course_id"] == COURSE
    assert status["visibility"] == "trainer"
    assert "object_key" not in status


def test_same_file_again_is_a_duplicate(upload, settings):
    first = upload().json()
    second = upload()

    assert second.status_code == 200
    assert second.json()["duplicate"] is True
    assert second.json()["document_id"] == first["document_id"]
    assert len(stored_files(settings)) == 1


def test_renamed_copy_is_a_duplicate(upload):
    upload()
    assert upload(name="copy.txt").json()["duplicate"] is True


def test_changed_file_is_a_new_version(upload):
    upload(b"one")
    assert upload(b"two").json()["version"] == 2
    # Going back to the old text is a change too.
    assert upload(b"one").json()["version"] == 3


def test_other_course_or_visibility_is_a_separate_document(upload):
    upload()
    for form in ({"course_id": COURSE}, {"visibility": "trainer"}):
        body = upload(**form).json()
        assert body["duplicate"] is False
        assert body["version"] == 1


def test_failed_file_can_be_uploaded_again(upload, db):
    document = db.get(Document, upload().json()["document_id"])
    document.status = "FAILED"
    db.commit()

    body = upload().json()
    assert body["duplicate"] is False
    assert body["version"] == 2


def test_two_uploads_at_the_same_moment(upload, monkeypatch, settings):
    upload(b"one")
    real = DocumentRepository.next_version
    answers = iter([1])  # first try: a version number that is already taken
    monkeypatch.setattr(
        DocumentRepository, "next_version", lambda self, key: next(answers, None) or real(self, key)
    )

    assert upload(b"two").json()["version"] == 2
    assert len(stored_files(settings)) == 2  # nothing left over from the first try


def test_conflict_that_never_ends_is_409(upload, monkeypatch, settings):
    upload(b"one")
    monkeypatch.setattr(DocumentRepository, "next_version", lambda *_: 1)

    assert upload(b"two").status_code == 409
    assert len(stored_files(settings)) == 1


def test_database_down_is_503_and_leaves_no_file(upload, monkeypatch, settings):
    def fail(self):
        raise OperationalError("INSERT", {}, Exception("down"))

    monkeypatch.setattr(Session, "commit", fail)
    response = upload()

    assert response.status_code == 503
    assert response.json()["code"] == "DATABASE_UNAVAILABLE"
    assert stored_files(settings) == []


def test_bad_file_leaves_nothing_behind(upload, db, settings):
    assert upload(b"MZ", name="virus.exe").status_code == 415
    assert db.scalars(select(Document)).all() == []
    assert stored_files(settings) == []


@pytest.mark.parametrize("extra", [1, 200_000])  # caught by the route, caught by the header
def test_too_large_is_413(upload, extra):
    response = upload(b"a" * (1024 * 1024 + extra))

    assert response.status_code == 413
    assert response.json()["code"] == "FILE_TOO_LARGE"
    assert response.json()["traceId"] == response.headers["X-Request-Id"]


@pytest.mark.parametrize(
    "form", [{"visibility": "public"}, {"course_id": "java"}, {"source_type": "x"}]
)
def test_bad_form_values_are_400(upload, form):
    assert upload(**form).status_code == 400


def test_missing_file_is_400(client, admin):
    assert client.post(URL, headers=admin).status_code == 400


def test_unknown_or_deleted_document_is_404(upload, client, admin, db):
    unknown = client.get(f"{URL}/{COURSE}", headers=admin)
    assert unknown.json()["code"] == "DOCUMENT_NOT_FOUND"

    body = upload().json()
    db.get(Document, body["document_id"]).status = "DELETED"
    db.commit()
    assert client.get(body["status_url"], headers=admin).status_code == 404


def test_no_database_setting_is_503(settings, admin):
    from fastapi.testclient import TestClient

    from app.main import create_app

    app = create_app(settings.model_copy(update={"database_url": None}))
    response = TestClient(app).get(f"{URL}/{COURSE}", headers=admin)
    assert response.json()["code"] == "DATABASE_NOT_CONFIGURED"
