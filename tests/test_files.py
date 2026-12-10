import io
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.conftest import login_headers


# ── Upload ────────────────────────────────────────────────────────────────────


def test_upload_valid_text_file(auth_client: TestClient) -> None:
    response = auth_client.post(
        "/files/upload",
        files={"file": ("notes.txt", io.BytesIO(b"hello world"), "text/plain")},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["filename"] == "notes.txt"
    assert data["content_type"] == "text/plain"
    assert data["status"] == "pending"
    assert data["id"]
    assert data["created_at"]


def test_upload_valid_csv_file(auth_client: TestClient) -> None:
    response = auth_client.post(
        "/files/upload",
        files={"file": ("data.csv", io.BytesIO(b"a,b\n1,2"), "text/csv")},
    )
    assert response.status_code == 201
    assert response.json()["filename"] == "data.csv"


def test_upload_unsupported_content_type(auth_client: TestClient) -> None:
    response = auth_client.post(
        "/files/upload",
        files={
            "file": ("malware.exe", io.BytesIO(b"data"), "application/octet-stream")
        },
    )
    assert response.status_code == 415


def test_upload_saves_file_to_storage(auth_client: TestClient, tmp_path: Path) -> None:
    content = b"disk persistence check"
    auth_client.post(
        "/files/upload",
        files={"file": ("check.txt", io.BytesIO(content), "text/plain")},
    )
    written_files = list((tmp_path / "storage" / "uploads").iterdir())
    assert len(written_files) == 1
    assert written_files[0].read_bytes() == content


# ── Consultation ──────────────────────────────────────────────────────────────


def test_get_file_by_id(auth_client: TestClient) -> None:
    upload = auth_client.post(
        "/files/upload",
        files={"file": ("get_me.txt", io.BytesIO(b"data"), "text/plain")},
    )
    file_id = upload.json()["id"]
    response = auth_client.get(f"/files/{file_id}")
    assert response.status_code == 200
    assert response.json()["filename"] == "get_me.txt"


def test_get_unknown_file_returns_404(auth_client: TestClient) -> None:
    response = auth_client.get("/files/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404


def test_list_files_empty(auth_client: TestClient) -> None:
    response = auth_client.get("/files/")
    assert response.status_code == 200
    assert response.json() == []


def test_list_files_returns_uploaded(auth_client: TestClient) -> None:
    auth_client.post(
        "/files/upload",
        files={"file": ("a.txt", io.BytesIO(b"aaa"), "text/plain")},
    )
    auth_client.post(
        "/files/upload",
        files={"file": ("b.csv", io.BytesIO(b"b,b"), "text/csv")},
    )
    response = auth_client.get("/files/")
    assert response.status_code == 200
    assert len(response.json()) == 2


# ── Roundtrip ─────────────────────────────────────────────────────────────────


def test_upload_then_get_roundtrip(auth_client: TestClient) -> None:
    upload_resp = auth_client.post(
        "/files/upload",
        files={"file": ("round.txt", io.BytesIO(b"trip"), "text/plain")},
    )
    file_id = upload_resp.json()["id"]
    get_resp = auth_client.get(f"/files/{file_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == file_id
    assert get_resp.json()["filename"] == "round.txt"


def test_user_cannot_read_another_users_file(auth_client: TestClient) -> None:
    file_id = auth_client.post(
        "/files/upload",
        files={"file": ("secret.txt", io.BytesIO(b"top secret"), "text/plain")},
    ).json()["id"]
    bob = login_headers(auth_client, "bob@example.com")

    assert auth_client.get(f"/files/{file_id}", headers=bob).status_code == 404
    result = auth_client.get(f"/files/{file_id}/result", headers=bob)
    assert result.status_code == 404
    assert auth_client.get("/files/", headers=bob).json() == []


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/files/upload"),
        ("GET", "/files/"),
        ("GET", f"/files/{uuid.uuid4()}"),
        ("GET", f"/files/{uuid.uuid4()}/result"),
        ("GET", f"/jobs/{uuid.uuid4()}/result"),
    ],
)
def test_routes_require_a_token(client: TestClient, method: str, path: str) -> None:
    assert client.request(method, path).status_code == 401
