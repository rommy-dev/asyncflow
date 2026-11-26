import shutil
import uuid
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.models.file import File
from app.services.exceptions import FileNotFoundError, UnsupportedFileTypeError

UPLOAD_DIR = Path("uploads")
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "text/plain", "text/csv"}


def _sanitize_filename(filename: str | None) -> str:
    """Extract a safe basename from the uploaded filename."""
    if not filename:
        return "unnamed"
    return Path(filename).name


def validate_content_type(content_type: str | None) -> None:
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise UnsupportedFileTypeError(content_type or "unknown")


def save_upload_file(upload_file: UploadFile, user_id: uuid.UUID, db: Session) -> File:
    """Save an uploaded file to disk and create a database record."""
    validate_content_type(upload_file.content_type)

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    safe_name = _sanitize_filename(upload_file.filename)
    extension = Path(safe_name).suffix
    unique_name = f"{uuid.uuid4()}{extension}"
    destination = UPLOAD_DIR / unique_name

    with destination.open("wb") as buffer:
        shutil.copyfileobj(upload_file.file, buffer)

    db_file = File(
        filename=safe_name,
        content_type=upload_file.content_type,
        storage_path=str(destination),
        user_id=user_id,
    )
    try:
        db.add(db_file)
        db.commit()
        db.refresh(db_file)
    except Exception:
        destination.unlink(missing_ok=True)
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
