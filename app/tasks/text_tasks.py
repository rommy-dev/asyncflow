from app.core.celery_app import celery_app
from app.services.file_processing_service import analyze_text, process_stored_file
from app.services.storage import get_storage
from app.tasks.base import JobTask, run_job


@celery_app.task(base=JobTask)
def process_text(job_id: str, input_key: str):
    return run_job(
        job_id, lambda: process_stored_file(get_storage(), input_key, analyze_text)
    )
