import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_returns_503_when_database_is_down(
    client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _unavailable(*args: object, **kwargs: object) -> None:
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    monkeypatch.setattr(db_session, "execute", _unavailable)

    assert client.get("/health").status_code == 503


def test_result_of_unknown_file_returns_404(auth_client: TestClient) -> None:
    response = auth_client.get(f"/files/{uuid.uuid4()}/result")

    assert response.status_code == 404
    assert response.json() == {"detail": "Fichier introuvable"}
