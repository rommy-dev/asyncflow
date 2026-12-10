"""File storage, independent of the backend."""

import shutil
from abc import ABC, abstractmethod
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path
from typing import BinaryIO
import tempfile
from functools import lru_cache

import boto3
from boto3.exceptions import Boto3Error
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import settings


class Storage(ABC):
    @abstractmethod
    def save(self, key: str, source: BinaryIO) -> None: ...

    @abstractmethod
    def local_path(self, key: str) -> AbstractContextManager[Path]: ...

    @abstractmethod
    def delete(self, key: str) -> None: ...


@contextmanager
def _translate_errors(key: str) -> Iterator[None]:
    try:
        yield
    except ClientError as exc:
        if exc.response["Error"]["Code"] in ("404", "NoSuchKey"):
            raise FileNotFoundError(f"File not found: {key}") from exc
        raise OSError(f"Storage error: {key}") from exc
    except (BotoCoreError, Boto3Error) as exc:
        raise OSError(f"Storage unreachable: {key}") from exc


class LocalStorage(Storage):
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def _path(self, key: str) -> Path:
        path = (self.root / key).resolve()
        # Refuse a key such as "../secret" that escapes the root folder.
        if not path.is_relative_to(self.root):
            raise ValueError(f"Invalid storage key: {key}")
        return path

    def save(self, key: str, source: BinaryIO) -> None:
        destination = self._path(key)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("wb") as buffer:
            shutil.copyfileobj(source, buffer)

    @contextmanager
    def local_path(self, key: str) -> Iterator[Path]:
        path = self._path(key)
        if not path.is_file():
            raise FileNotFoundError(f"File not found: {key}")
        yield path

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)


class S3Storage(Storage):
    def __init__(self, client, bucket: str) -> None:
        self.client = client
        self.bucket = bucket

    def save(self, key: str, source: BinaryIO) -> None:
        with _translate_errors(key):
            self.client.upload_fileobj(source, self.bucket, key)

    @contextmanager
    def local_path(self, key: str) -> Iterator[Path]:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / Path(key).name
            with _translate_errors(key):
                self.client.download_file(self.bucket, key, str(path))
            yield path

    def delete(self, key: str) -> None:
        with _translate_errors(key):
            self.client.delete_object(Bucket=self.bucket, Key=key)


@lru_cache
def get_storage() -> Storage:
    """Build the storage backend chosen in the settings."""
    if settings.storage_backend == "s3":
        client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url,
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key,
            region_name="us-east-1",
            config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
        )
        return S3Storage(client, settings.s3_bucket)
    return LocalStorage(Path(settings.local_storage_path))
