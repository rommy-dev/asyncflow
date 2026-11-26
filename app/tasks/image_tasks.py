from app.core.celery_app import celery_app
from app.services.file_processing_service import resize_image
from app.tasks.base import JobTask, run_job


@celery_app.task(base=JobTask)
def process_image(job_id: str, input_path: str, output_path: str):
    return run_job(job_id, lambda: resize_image(input_path, output_path))
