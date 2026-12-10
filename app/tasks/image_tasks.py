"""Image pipeline: inspect, then resize and thumbnail in parallel, then finalize."""

from collections.abc import Callable
from typing import Any

from celery import chain, group

from app.core.celery_app import celery_app
from app.models.job import JobStatus
from app.services.file_processing_service import (
    inspect_image,
    process_stored_file,
    resize_stored_image,
)
from app.services.job_service import (
    get_step_results,
    update_job_status,
    update_step,
)
from app.services.storage import get_storage
from app.tasks.base import JobTask

IMAGE_STEPS = ("inspect", "resize", "thumbnail", "finalize")
THUMBNAIL_SIZE = (200, 200)


class StepTask(JobTask):
    """A pipeline step: after the retries, mark both the step and the job failed."""

    step: str

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        update_step(args[0], self.step, JobStatus.FAILED, error=str(exc))
        super().on_failure(exc, task_id, args, kwargs, einfo)


def _run_step(
    job_id: str, name: str, process: Callable[[], dict[str, Any]]
) -> dict[str, Any]:
    update_step(job_id, name, JobStatus.PROCESSING)
    result = process()
    update_step(job_id, name, JobStatus.DONE, result=result)
    return result


@celery_app.task(base=StepTask, step="inspect")
def inspect_step(job_id: str, input_key: str):
    update_job_status(job_id, JobStatus.PROCESSING)
    _run_step(
        job_id,
        "inspect",
        lambda: process_stored_file(get_storage(), input_key, inspect_image),
    )


@celery_app.task(base=StepTask, step="resize")
def resize_step(job_id: str, input_key: str, output_key: str):
    _run_step(
        job_id,
        "resize",
        lambda: resize_stored_image(get_storage(), input_key, output_key),
    )


@celery_app.task(base=StepTask, step="thumbnail")
def thumbnail_step(job_id: str, input_key: str, thumbnail_key: str):
    def _thumbnail() -> dict[str, Any]:
        resize_stored_image(get_storage(), input_key, thumbnail_key, THUMBNAIL_SIZE)
        return {"thumbnail_key": thumbnail_key}

    _run_step(job_id, "thumbnail", _thumbnail)


@celery_app.task(base=StepTask, step="finalize")
def finalize_step(job_id: str):
    """Gather what the previous steps found into the job result."""
    update_step(job_id, "finalize", JobStatus.PROCESSING)
    result = get_step_results(job_id)
    update_step(job_id, "finalize", JobStatus.DONE)
    update_job_status(job_id, JobStatus.DONE, result=result)


def image_pipeline(job_id: str, input_key: str, output_key: str, thumbnail_key: str):
    # .si(): each step gets its own arguments, not the previous step's result.
    return chain(
        inspect_step.si(job_id, input_key),
        group(
            resize_step.si(job_id, input_key, output_key),
            thumbnail_step.si(job_id, input_key, thumbnail_key),
        ),
        finalize_step.si(job_id),
    )
