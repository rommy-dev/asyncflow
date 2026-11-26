import uuid
from datetime import datetime

from sqlalchemy.orm import Session

from app.models.file import File, FileStatus
from app.models.job import Job, JobStatus
from app.services import job_service


def _create_file(db: Session) -> File:
    file = File(
        filename="a.txt",
        content_type="text/plain",
        storage_path="a.txt",
        user_id=uuid.uuid4(),
    )
    db.add(file)
    db.commit()
    return file


def test_latest_job_is_none_without_job(db_session: Session) -> None:
    assert job_service.get_latest_job_for_file(uuid.uuid4(), db_session) is None


def test_latest_job_is_the_most_recent(db_session: Session) -> None:
    file = _create_file(db_session)
    old = Job(file_id=file.id, created_at=datetime(2026, 1, 1))
    recent = Job(file_id=file.id, created_at=datetime(2026, 2, 1))
    db_session.add_all([recent, old])
    db_session.commit()

    latest = job_service.get_latest_job_for_file(file.id, db_session)

    assert latest is not None
    assert latest.id == recent.id


def test_failed_job_marks_its_file(db_session: Session) -> None:
    file = _create_file(db_session)
    job = Job(file_id=file.id)
    db_session.add(job)
    db_session.commit()

    job_service.apply_job_status(job, JobStatus.FAILED, db_session, error="boom")
    db_session.commit()

    assert job.status == JobStatus.FAILED
    assert file.status == FileStatus.FAILED
    assert file.error_message == "boom"
