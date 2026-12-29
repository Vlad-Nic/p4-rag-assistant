import pytest

from app.repositories.storage import LocalStorage


def test_save_read_delete(tmp_path):
    storage = LocalStorage(tmp_path)
    storage.save("documents/a.txt", b"hi")
    assert storage.read("documents/a.txt") == b"hi"
    storage.delete("documents/a.txt")
    storage.delete("documents/a.txt")  # twice is fine
    assert not (tmp_path / "documents/a.txt").exists()


def test_key_cannot_leave_the_folder(tmp_path):
    with pytest.raises(ValueError):
        LocalStorage(tmp_path / "in").save("../out.txt", b"x")
