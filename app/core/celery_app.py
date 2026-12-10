from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "asyncflow",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.tasks.image_tasks", "app.tasks.text_tasks", "app.tasks.csv_tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    worker_send_task_events=True,  # lets Flower follow the tasks
    task_send_sent_event=True,
    task_track_started=True,  # important pour le suivi de statut, cf étape 5
    # Une tâche non terminée est remise en file, y compris si son processus est tué.
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    # Si Redis est indisponible, abandonner vite au lieu de bloquer l'upload.
    task_publish_retry_policy={"max_retries": 1},
)
