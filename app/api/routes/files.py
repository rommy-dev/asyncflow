import uuid

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.file import FileRead
from app.services import file_service
from app.services.exceptions import (
    FileNotFoundError,
    UnsupportedFileTypeError,
)

router = APIRouter(prefix="/files", tags=["files"])


@router.post("/upload", response_model=FileRead, status_code=201)
def upload_file(file: UploadFile, db: Session = Depends(get_db)) -> FileRead:
    try:
        db_file = file_service.save_upload_file(file, db)
    except UnsupportedFileTypeError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    return db_file


@router.get("/", response_model=list[FileRead])
def list_files(db: Session = Depends(get_db)) -> list[FileRead]:
    return file_service.list_files(db)


@router.get("/{file_id}", response_model=FileRead)
def get_file(file_id: uuid.UUID, db: Session = Depends(get_db)) -> FileRead:
    try:
        return file_service.get_file_or_404(file_id, db)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Fichier introuvable") from exc


@router.get("/{file_id}/result")
def get_file_result(file_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    try:
        db_file = file_service.get_file_or_404(file_id, db)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Fichier introuvable") from exc
    return {
        "status": db_file.status,
        "result": None,  # branché au Sprint 3 avec Celery
    }
