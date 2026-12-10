import io

import pytest

from app.services.storage import LocalStorage, S3Storage
from pathlib import Path

from botocore.exceptions import ClientError, EndpointConnectionError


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


class FakeS3Client:
    def __init__(self):
        self.objects = {}

    def upload_fileobj(self, source, bucket, key):
        self.objects[key] = source.read()

    def download_file(self, bucket, key, filename):
        if key not in self.objects:
            raise ClientError({"Error": {"Code": "404"}}, "HeadObject")
        Path(filename).write_bytes(self.objects[key])

    def delete_object(self, Bucket, Key):
        self.objects.pop(Key, None)


def test_s3_content_can_be_read_back_then_temp_file_is_removed():
    storage = S3Storage(FakeS3Client(), "bucket")
    storage.save("uploads/hello.txt", io.BytesIO(b"bonjour"))

    with storage.local_path("uploads/hello.txt") as path:
        assert path.read_bytes() == b"bonjour"

    assert not path.exists()  # le fichier temporaire n'existe plus


def test_s3_missing_key_raises():
    storage = S3Storage(FakeS3Client(), "bucket")

    with pytest.raises(FileNotFoundError):
        with storage.local_path("absent.txt"):
            pass


def test_s3_network_error_can_be_retried():
    client = FakeS3Client()

    def fail(*args):
        raise EndpointConnectionError(endpoint_url="http://down")

    client.download_file = fail

    with pytest.raises(OSError):
        with S3Storage(client, "bucket").local_path("a.txt"):
            pass
