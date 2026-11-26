"""Create the processing job of an uploaded file and send it to the queue."""

import logging
from pathlib import Path

from sqlalchemy.orm import Session

from app.models.file import File
from app.models.job import Job, JobStatus
from app.services.job_service import apply_job_status
from app.tasks.csv_tasks import process_csv
from app.tasks.image_tasks import process_image
from app.tasks.text_tasks import process_text

logger = logging.getLogger(__name__)

RESULTS_DIR = Path("results")
IMAGE_EXTENSIONS = {"image/jpeg": ".jpg", "image/png": ".png"}


def _enqueue(job: Job, file: File) -> None:
    job_id = str(job.id)
    if file.content_type in IMAGE_EXTENSIONS:
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        output_path = RESULTS_DIR / f"{job_id}{IMAGE_EXTENSIONS[file.content_type]}"
        process_image.delay(job_id, file.storage_path, str(output_path))
    elif file.content_type == "text/plain":
        process_text.delay(job_id, file.storage_path)
    elif file.content_type == "text/csv":
        process_csv.delay(job_id, file.storage_path)
    else:
        raise ValueError(f"Aucun traitement pour le type {file.content_type}")


def start_processing(file: File, db: Session) -> Job:
    job = Job(file_id=file.id)
    db.add(job)
    # Commit before enqueuing so that the worker can always find the job.
    db.commit()
    try:
        _enqueue(job, file)
    except Exception:
        # The file is saved: report the failure on the job, not on the upload.
        logger.exception("Could not enqueue job %s", job.id)
        apply_job_status(
            job, JobStatus.FAILED, db, error="Mise en file d'attente impossible"
        )
        db.commit()
    return job
