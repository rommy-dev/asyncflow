"""Copy the files of the local storage to S3. Safe to run twice, deletes nothing."""

from pathlib import Path

from app.core.config import settings
from app.services.storage import Storage, get_storage


def copy_files(root: Path, storage: Storage) -> int:
    """Save every local upload and result under the same key."""
    count = 0
    for folder in ("uploads", "results"):
        for path in sorted((root / folder).glob("*")):
            if path.is_file():
                with path.open("rb") as source:
                    storage.save(f"{folder}/{path.name}", source)
                count += 1
    return count


if __name__ == "__main__":
    if settings.storage_backend != "s3":
        raise SystemExit("Lancez ce script avec STORAGE_BACKEND=s3")
    copied = copy_files(Path(settings.local_storage_path), get_storage())
    print(f"{copied} fichier(s) copié(s)")
