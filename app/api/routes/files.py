import uuid

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.file import FileStatus
from app.models.user import User
from app.schemas.file import FileRead
from app.schemas.job import JobResultRead
from app.services import dispatch_service, file_service, job_service
from app.services.exceptions import (
    FileNotFoundError,
    UnsupportedFileTypeError,
)
from app.services.storage import Storage, get_storage

router = APIRouter(prefix="/files", tags=["files"])


@router.post("/upload", response_model=FileRead, status_code=201)
def upload_file(
    file: UploadFile,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    storage: Storage = Depends(get_storage),
) -> FileRead:
    """Upload a file and start processing it."""
    try:
        db_file = file_service.save_upload_file(file, current_user.id, db, storage)
    except UnsupportedFileTypeError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    dispatch_service.start_processing(db_file, db)
    return db_file


@router.get("/", response_model=list[FileRead])
def list_files(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[FileRead]:
    return file_service.list_files(current_user.id, db)


@router.get("/{file_id}", response_model=FileRead)
def get_file(
    file_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FileRead:
    try:
        return file_service.get_file_or_404(file_id, current_user.id, db)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Fichier introuvable") from exc


@router.get("/{file_id}/result", response_model=JobResultRead)
def get_file_result(
    file_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        db_file = file_service.get_file_or_404(file_id, current_user.id, db)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Fichier introuvable") from exc
    if db_file.status in (FileStatus.PENDING, FileStatus.PROCESSING):
        raise HTTPException(
            status_code=409,
            detail="Le traitement du fichier n'est pas terminé",
        )
    job = job_service.get_latest_job_for_file(db_file.id, db)
    if job is None:
        # Files uploaded before processing existed have no job.
        return {"status": db_file.status.value, "result": None, "error": None}
    return job
