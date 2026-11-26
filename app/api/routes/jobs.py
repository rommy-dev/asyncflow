import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.job import Job
from app.schemas.job import JobResultRead
from app.services import job_service
from app.services.exceptions import JobNotFoundError

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("/{job_id}/result", response_model=JobResultRead)
def get_job_result(job_id: uuid.UUID, db: Session = Depends(get_db)) -> Job:
    try:
        return job_service.get_job_or_404(job_id, db)
    except JobNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Job introuvable") from exc
