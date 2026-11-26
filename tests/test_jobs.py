import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.file import File
from app.models.job import Job
from tests.conftest import login_headers


def _create_job(auth_client: TestClient, db: Session) -> Job:
    """Create a pending job on a file owned by the logged-in user."""
    user_id = uuid.UUID(auth_client.get("/auth/me").json()["id"])
    file = File(
        filename="a.txt",
        content_type="text/plain",
        storage_path="a.txt",
        user_id=user_id,
    )
    db.add(file)
    db.flush()
    job = Job(file_id=file.id)
    db.add(job)
    db.commit()
    return job


def test_get_job_result(auth_client: TestClient, db_session: Session) -> None:
    job = _create_job(auth_client, db_session)

    response = auth_client.get(f"/jobs/{job.id}/result")

    assert response.status_code == 200
    assert response.json() == {"status": "pending", "result": None, "error": None}


def test_user_cannot_read_another_users_job(
    auth_client: TestClient, db_session: Session
) -> None:
    job = _create_job(auth_client, db_session)
    bob = login_headers(auth_client, "bob@example.com")

    response = auth_client.get(f"/jobs/{job.id}/result", headers=bob)

    assert response.status_code == 404
    assert response.json() == {"detail": "Job introuvable"}


def test_get_unknown_job_returns_404(auth_client: TestClient) -> None:
    assert auth_client.get(f"/jobs/{uuid.uuid4()}/result").status_code == 404


def test_get_job_with_invalid_id_returns_422(auth_client: TestClient) -> None:
    assert auth_client.get("/jobs/abc/result").status_code == 422
