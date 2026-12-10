import uuid
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.models.file import File
from app.services.exceptions import FileNotFoundError, UnsupportedFileTypeError
from app.services.storage import Storage

ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "text/plain", "text/csv"}


def _sanitize_filename(filename: str | None) -> str:
    """Extract a safe basename from the uploaded filename."""
    if not filename:
        return "unnamed"
    return Path(filename).name


def validate_content_type(content_type: str | None) -> None:
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise UnsupportedFileTypeError(content_type or "unknown")


def save_upload_file(
    upload_file: UploadFile, user_id: uuid.UUID, db: Session, storage: Storage
) -> File:
    """Store an uploaded file and create a database record."""
    validate_content_type(upload_file.content_type)

    safe_name = _sanitize_filename(upload_file.filename)
    extension = Path(safe_name).suffix
    key = f"uploads/{uuid.uuid4()}{extension}"
    storage.save(key, upload_file.file)

    db_file = File(
        filename=safe_name,
        content_type=upload_file.content_type,
        storage_path=key,
        user_id=user_id,
    )
    try:
        db.add(db_file)
        db.commit()
        db.refresh(db_file)
    except Exception:
        storage.delete(key)
        db.rollback()
        raise

    return db_file


def get_file_or_404(file_id: uuid.UUID, user_id: uuid.UUID, db: Session) -> File:
    db_file = db.get(File, file_id)
    if db_file is None or db_file.user_id != user_id:
        raise FileNotFoundError
    return db_file


def list_files(user_id: uuid.UUID, db: Session) -> list[File]:
    return list(
        db.query(File)
        .filter(File.user_id == user_id)
        .order_by(File.created_at.desc())
        .all()
    )
