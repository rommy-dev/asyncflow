"""Shared execution logic for every processing task."""

from collections.abc import Callable
from typing import Any

from celery import Task
from celery.utils.log import get_task_logger
from PIL import UnidentifiedImageError

from app.models.job import JobStatus
from app.services.job_service import update_job_status

logger = get_task_logger(__name__)

RETRY_DELAY_SECONDS = 5


def _is_transient(exc: Exception) -> bool:
    """Only I/O errors are worth retrying: a bad or missing file stays that way."""
    return isinstance(exc, OSError) and not isinstance(
        exc, (FileNotFoundError, UnidentifiedImageError)
    )


def run_job(
    task: Task, job_id: str, process: Callable[[], dict[str, Any]]
) -> dict[str, Any] | None:
    """Run a processing function and keep the job status up to date."""
    logger.info("Job %s started", job_id)
    update_job_status(job_id, JobStatus.PROCESSING)
    try:
        result = process()
    except Exception as exc:
        if _is_transient(exc) and task.request.retries < task.max_retries:
            logger.warning("Job %s will be retried: %s", job_id, exc)
            raise task.retry(exc=exc, countdown=RETRY_DELAY_SECONDS)
        logger.exception("Job %s failed", job_id)
        update_job_status(job_id, JobStatus.FAILED, error=str(exc))
        return None
    update_job_status(job_id, JobStatus.DONE, result=result)
    logger.info("Job %s done", job_id)
    return result
