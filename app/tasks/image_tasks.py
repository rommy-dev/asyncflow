from celery import Task

from app.core.celery_app import celery_app
from app.services.file_processing_service import resize_image
from app.tasks.base import run_job


@celery_app.task(bind=True, max_retries=3)
def process_image(self: Task, job_id: str, input_path: str, output_path: str):
    return run_job(self, job_id, lambda: resize_image(input_path, output_path))
