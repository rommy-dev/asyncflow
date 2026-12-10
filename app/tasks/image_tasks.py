from app.core.celery_app import celery_app
from app.services.file_processing_service import resize_stored_image
from app.services.storage import get_storage
from app.tasks.base import JobTask, run_job


@celery_app.task(base=JobTask)
def process_image(job_id: str, input_key: str, output_key: str):
    return run_job(
        job_id, lambda: resize_stored_image(get_storage(), input_key, output_key)
    )
