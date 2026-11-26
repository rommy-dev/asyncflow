import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.job import Job
from app.models.user import User
from app.schemas.job import JobResultRead
from app.services import job_service
from app.services.exceptions import FileNotFoundError, JobNotFoundError
from app.services.file_service import get_file_or_404

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("/{job_id}/result", response_model=JobResultRead)
def get_job_result(
    job_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Job:
    try:
        job = job_service.get_job_or_404(job_id, db)
        get_file_or_404(job.file_id, current_user.id, db)  # vérifie le propriétaire
    except (JobNotFoundError, FileNotFoundError) as exc:
        raise HTTPException(status_code=404, detail="Job introuvable") from exc
    return job
