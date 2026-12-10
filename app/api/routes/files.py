import builtins
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import FileResponse, RedirectResponse, Response
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.file import File, FileStatus
from app.models.user import User
from app.schemas.file import FileRead
from app.schemas.job import JobResultRead, JobStepRead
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


def _get_processed_file(file_id: uuid.UUID, user_id: uuid.UUID, db: Session) -> File:
    """Return the user's file, once its processing is over."""
    try:
        db_file = file_service.get_file_or_404(file_id, user_id, db)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Fichier introuvable") from exc
    if db_file.status in (FileStatus.PENDING, FileStatus.PROCESSING):
        raise HTTPException(
            status_code=409,
            detail="Le traitement du fichier n'est pas terminé",
        )
    return db_file


@router.get("/{file_id}/result", response_model=JobResultRead)
def get_file_result(
    file_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    db_file = _get_processed_file(file_id, current_user.id, db)
    job = job_service.get_latest_job_for_file(db_file.id, db)
    if job is None:
        # Files uploaded before processing existed have no job.
        return {"status": db_file.status.value, "result": None, "error": None}
    return job


@router.get("/{file_id}/steps", response_model=list[JobStepRead])
def get_file_steps(
    file_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """State of each pipeline step. Empty for a file processed in one step."""
    try:
        db_file = file_service.get_file_or_404(file_id, current_user.id, db)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Fichier introuvable") from exc
    job = job_service.get_latest_job_for_file(db_file.id, db)
    return job_service.get_steps(job.id, db) if job else []


@router.get("/{file_id}/result/download", response_class=Response)
def download_file_result(
    file_id: uuid.UUID,
    variant: Literal["resized", "thumbnail"] = "resized",
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    storage: Storage = Depends(get_storage),
) -> Response:
    """Download the file produced by the processing (images only)."""
    db_file = _get_processed_file(file_id, current_user.id, db)
    job = job_service.get_latest_job_for_file(db_file.id, db)
    field = "output_key" if variant == "resized" else "thumbnail_key"
    key = ((job and job.result) or {}).get(field)
    missing = HTTPException(status_code=404, detail="Aucun fichier de résultat")
    if key is None:
        raise missing

    url = storage.download_url(key)
    if url is not None:
        return RedirectResponse(url)
    try:
        with storage.local_path(key) as path:
            # Without a link the file is on this disk and outlives the block.
            return FileResponse(path, filename=path.name)
    except builtins.FileNotFoundError as exc:
        raise missing from exc
