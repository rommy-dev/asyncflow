import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models.file import File, FileStatus
from app.models.job import Job, JobStatus
from app.services import notification_service
from app.services.exceptions import JobNotFoundError


def get_job_or_404(job_id: uuid.UUID, db: Session) -> Job:
    job = db.get(Job, job_id)
    if job is None:
        raise JobNotFoundError
    return job


def get_latest_job_for_file(file_id: uuid.UUID, db: Session) -> Job | None:
    query = select(Job).where(Job.file_id == file_id).order_by(Job.created_at.desc())
    return db.scalars(query.limit(1)).first()


def apply_job_status(
    job: Job,
    status: JobStatus,
    db: Session,
    result: dict[str, Any] | None = None,
    error: str | None = None,
) -> None:
    """Set the job outcome and mirror it on its file. The caller commits."""
    job.status = status
    job.result = result
    job.error = error
    file = db.get(File, job.file_id)
    if file is not None:
        file.status = FileStatus(status.value)
        file.error_message = error


def update_job_status(
    job_id: str,
    status: JobStatus,
    result: dict[str, Any] | None = None,
    error: str | None = None,
) -> None:
    """Same as apply_job_status, for the worker, which has no request session."""
    with SessionLocal() as db:
        job = db.get(Job, uuid.UUID(job_id))
        if job is None:
            return
        apply_job_status(job, status, db, result=result, error=error)
        file_id = job.file_id
        db.commit()
    # After the commit: whoever is notified must find the same state in database.
    notification_service.publish_job_event(
        file_id, {"status": status.value, "result": result, "error": error}
    )
