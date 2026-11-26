"""Shared execution logic for every processing task."""

from collections.abc import Callable
from typing import Any

from celery import Task
from celery.utils.log import get_task_logger
from PIL import UnidentifiedImageError

from app.models.job import JobStatus
from app.services.job_service import update_job_status

logger = get_task_logger(__name__)


class JobTask(Task):
    """Base Celery task with automatic retry and job failure handling.

    Only I/O errors are worth retrying: a bad or missing file stays that way.
    """

    autoretry_for = (OSError,)
    dont_autoretry_for = (FileNotFoundError, UnidentifiedImageError)
    max_retries = 3
    retry_backoff = 5
    retry_jitter = True

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        """Mark the job as failed after all retry attempts."""
        job_id = args[0]

        logger.error(
            "event=job_failed job_id=%s error=%s",
            job_id,
            exc,
        )

        update_job_status(
            job_id,
            JobStatus.FAILED,
            error=str(exc),
        )


def run_job(
    job_id: str, process: Callable[[], dict[str, Any]]
) -> dict[str, Any] | None:
    """Run a processing function and keep the job status up to date."""
    logger.info("event=job_started job_id=%s", job_id)
    update_job_status(job_id, JobStatus.PROCESSING)

    result = process()

    update_job_status(job_id, JobStatus.DONE, result=result)
    logger.info("event=job_done job_id=%s", job_id)

    return result
