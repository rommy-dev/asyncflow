"""Create the processing job of an uploaded file and send it to the queue."""

import logging

from sqlalchemy.orm import Session

from app.models.file import File
from app.models.job import Job, JobStatus
from app.services.job_service import apply_job_status, create_steps
from app.tasks.csv_tasks import process_csv
from app.tasks.image_tasks import IMAGE_STEPS, image_pipeline
from app.tasks.text_tasks import process_text

logger = logging.getLogger(__name__)

IMAGE_EXTENSIONS = {"image/jpeg": ".jpg", "image/png": ".png"}


def start_image_pipeline(
    job_id: str, input_key: str, output_key: str, thumbnail_key: str
) -> None:
    image_pipeline(job_id, input_key, output_key, thumbnail_key).delay()


def _enqueue(job: Job, file: File) -> None:
    job_id = str(job.id)
    if file.content_type in IMAGE_EXTENSIONS:
        extension = IMAGE_EXTENSIONS[file.content_type]
        start_image_pipeline(
            job_id,
            file.storage_key,
            f"results/{job_id}{extension}",
            f"results/{job_id}-thumbnail{extension}",
        )
    elif file.content_type == "text/plain":
        process_text.delay(job_id, file.storage_key)
    elif file.content_type == "text/csv":
        process_csv.delay(job_id, file.storage_key)
    else:
        raise ValueError(f"Aucun traitement pour le type {file.content_type}")


def start_processing(file: File, db: Session) -> Job:
    job = Job(file_id=file.id)
    db.add(job)
    if file.content_type in IMAGE_EXTENSIONS:
        db.flush()  # gives the job its id
        create_steps(job.id, IMAGE_STEPS, db)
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
