import io
from pathlib import Path

from fastapi.testclient import TestClient


# ── Upload ────────────────────────────────────────────────────────────────────


def test_upload_valid_text_file(client: TestClient) -> None:
    response = client.post(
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


def test_upload_valid_csv_file(client: TestClient) -> None:
    response = client.post(
        "/files/upload",
        files={"file": ("data.csv", io.BytesIO(b"a,b\n1,2"), "text/csv")},
    )
    assert response.status_code == 201
    assert response.json()["filename"] == "data.csv"


def test_upload_unsupported_content_type(client: TestClient) -> None:
    response = client.post(
        "/files/upload",
        files={
            "file": ("malware.exe", io.BytesIO(b"data"), "application/octet-stream")
        },
    )
    assert response.status_code == 415


def test_upload_saves_file_to_disk(client: TestClient) -> None:
    content = b"disk persistence check"
    client.post(
        "/files/upload",
        files={"file": ("check.txt", io.BytesIO(content), "text/plain")},
    )
    written_files = list(Path("test_uploads").iterdir())
    assert len(written_files) >= 1
    assert written_files[0].read_bytes() == content


# ── Consultation ──────────────────────────────────────────────────────────────


def test_get_file_by_id(client: TestClient) -> None:
    upload = client.post(
        "/files/upload",
        files={"file": ("get_me.txt", io.BytesIO(b"data"), "text/plain")},
    )
    file_id = upload.json()["id"]
    response = client.get(f"/files/{file_id}")
    assert response.status_code == 200
    assert response.json()["filename"] == "get_me.txt"


def test_get_unknown_file_returns_404(client: TestClient) -> None:
    response = client.get("/files/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404


def test_list_files_empty(client: TestClient) -> None:
    response = client.get("/files/")
    assert response.status_code == 200
    assert response.json() == []


def test_list_files_returns_uploaded(client: TestClient) -> None:
    client.post(
        "/files/upload",
        files={"file": ("a.txt", io.BytesIO(b"aaa"), "text/plain")},
    )
    client.post(
        "/files/upload",
        files={"file": ("b.csv", io.BytesIO(b"b,b"), "text/csv")},
    )
    response = client.get("/files/")
    assert response.status_code == 200
    assert len(response.json()) == 2


# ── Roundtrip ─────────────────────────────────────────────────────────────────


def test_upload_then_get_roundtrip(client: TestClient) -> None:
    upload_resp = client.post(
        "/files/upload",
        files={"file": ("round.txt", io.BytesIO(b"trip"), "text/plain")},
    )
    file_id = upload_resp.json()["id"]
    get_resp = client.get(f"/files/{file_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == file_id
    assert get_resp.json()["filename"] == "round.txt"
