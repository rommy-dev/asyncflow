from app.core.celery_app import celery_app
from app.services.file_processing_service import analyze_csv
from app.tasks.base import JobTask, run_job


@celery_app.task(base=JobTask)
def process_csv(job_id: str, input_path: str):
    return run_job(job_id, lambda: analyze_csv(input_path))
