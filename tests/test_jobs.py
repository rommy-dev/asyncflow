import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.file import File
from app.models.job import Job


def test_get_job_result(client: TestClient, db_session: Session) -> None:
    file = File(filename="a.txt", content_type="text/plain", storage_path="a.txt")
    db_session.add(file)
    db_session.flush()
    job = Job(file_id=file.id)
    db_session.add(job)
    db_session.commit()

    response = client.get(f"/jobs/{job.id}/result")

    assert response.status_code == 200
    assert response.json() == {"status": "pending", "result": None, "error": None}


def test_get_unknown_job_returns_404(client: TestClient) -> None:
    assert client.get(f"/jobs/{uuid.uuid4()}/result").status_code == 404


def test_get_job_with_invalid_id_returns_422(client: TestClient) -> None:
    assert client.get("/jobs/abc/result").status_code == 422
