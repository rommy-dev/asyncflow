import io

import pytest

from app.services.storage import LocalStorage


def test_saved_content_can_be_read_back(tmp_path):
    storage = LocalStorage(tmp_path)

    storage.save("uploads/hello.txt", io.BytesIO(b"bonjour"))

    with storage.local_path("uploads/hello.txt") as path:
        assert path.read_bytes() == b"bonjour"


def test_missing_key_raises(tmp_path):
    storage = LocalStorage(tmp_path)

    with pytest.raises(FileNotFoundError):
        with storage.local_path("absent.txt"):
            pass


def test_delete_twice_is_harmless(tmp_path):
    storage = LocalStorage(tmp_path)
    storage.save("a.txt", io.BytesIO(b"x"))

    storage.delete("a.txt")
    storage.delete("a.txt")

    assert not (tmp_path / "a.txt").exists()


def test_key_cannot_escape_the_root(tmp_path):
    storage = LocalStorage(tmp_path)

    with pytest.raises(ValueError):
        storage.save("../outside.txt", io.BytesIO(b"x"))
