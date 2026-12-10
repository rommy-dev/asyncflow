import contextlib
import io
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient
from PIL import Image, UnidentifiedImageError
from sqlalchemy.orm import Session, sessionmaker

from app.main import app
from app.services.storage import Storage, get_storage
from app.tasks.csv_tasks import process_csv
from app.tasks.image_tasks import image_pipeline
from app.tasks.text_tasks import process_text
from tests.conftest import login_headers

TASKS = {
    "process_text": process_text,
    "process_csv": process_csv,
}


@pytest.fixture(autouse=True)
def _worker_session(monkeypatch: pytest.MonkeyPatch, db_session: Session) -> None:
    """Make the worker use the same in-memory database as the API."""
    monkeypatch.setattr(
        "app.services.job_service.SessionLocal",
        sessionmaker(bind=db_session.get_bind()),
    )


def _upload(client: TestClient, name: str, content: bytes, content_type: str) -> str:
    files = {"file": (name, io.BytesIO(content), content_type)}
    response = client.post("/files/upload", files=files)
    assert response.status_code == 201
    return response.json()["id"]


def _run_queued(queued_tasks: list[tuple], db_session: Session) -> None:
    [(name, *args)] = queued_tasks
    if name == "image_pipeline":
        # A real worker records the failure and stops; run inline, it also raises.
        with contextlib.suppress(UnidentifiedImageError):
            image_pipeline(*args).apply()
    else:
        TASKS[name].apply(args=args)
    db_session.expire_all()


def _png() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (1600, 800)).save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.mark.parametrize(
    ("name", "content", "content_type", "expected"),
    [
        ("a.txt", b"un deux trois", "text/plain", {"word_count": 3, "char_count": 13}),
        ("a.csv", b"a,b\n1,2", "text/csv", {"row_count": 1, "columns": ["a", "b"]}),
    ],
)
def test_upload_is_processed(
    auth_client: TestClient,
    db_session: Session,
    queued_tasks: list[tuple],
    name: str,
    content: bytes,
    content_type: str,
    expected: dict,
) -> None:
    file_id = _upload(auth_client, name, content, content_type)
    _run_queued(queued_tasks, db_session)

    response = auth_client.get(f"/files/{file_id}/result")

    assert response.json() == {"status": "done", "result": expected, "error": None}
    assert auth_client.get(f"/files/{file_id}").json()["status"] == "done"


def test_image_is_resized(
    auth_client: TestClient,
    db_session: Session,
    queued_tasks: list[tuple],
    storage: Storage,
) -> None:
    file_id = _upload(auth_client, "no_extension", _png(), "image/png")
    _run_queued(queued_tasks, db_session)

    body = auth_client.get(f"/files/{file_id}/result").json()

    assert body["status"] == "done", body  # shows the job error if it failed
    assert body["result"]["final_size"] == [800, 400]
    with storage.local_path(body["result"]["output_key"]) as path:
        with Image.open(path) as image:
            assert image.size == (800, 400)

    download = auth_client.get(f"/files/{file_id}/result/download")
    assert download.status_code == 200
    assert Image.open(io.BytesIO(download.content)).size == (800, 400)

    class LinkingStorage:
        def download_url(self, key: str) -> str:
            return f"http://s3.test/{key}"

    app.dependency_overrides[get_storage] = LinkingStorage
    redirect = auth_client.get(
        f"/files/{file_id}/result/download", follow_redirects=False
    )
    assert redirect.status_code == 307
    assert redirect.headers["location"].startswith("http://s3.test/results/")


def test_download_is_refused_without_a_result_file(
    auth_client: TestClient, db_session: Session, queued_tasks: list[tuple]
) -> None:
    file_id = _upload(auth_client, "a.txt", b"x", "text/plain")
    url = f"/files/{file_id}/result/download"
    assert auth_client.get(url).status_code == 409

    _run_queued(queued_tasks, db_session)
    assert auth_client.get(url).status_code == 404

    bob = login_headers(auth_client, "bob@example.com")
    assert auth_client.get(url, headers=bob).status_code == 404


def test_invalid_image_fails(
    auth_client: TestClient, db_session: Session, queued_tasks: list[tuple]
) -> None:
    file_id = _upload(auth_client, "broken.png", b"not an image", "image/png")
    _run_queued(queued_tasks, db_session)

    assert auth_client.get(f"/files/{file_id}/result").json()["status"] == "failed"
    file = auth_client.get(f"/files/{file_id}").json()
    assert file["status"] == "failed"
    assert file["error_message"]


def test_transient_error_is_retried_then_fails(
    auth_client: TestClient,
    db_session: Session,
    queued_tasks: list[tuple],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    attempts = []

    def _disk_error(path: str) -> dict:
        attempts.append(path)
        raise OSError("disk error")

    monkeypatch.setattr("app.tasks.text_tasks.analyze_text", _disk_error)
    file_id = _upload(auth_client, "a.txt", b"x", "text/plain")
    _run_queued(queued_tasks, db_session)

    assert len(attempts) == 4  # first run and three retries
    assert auth_client.get(f"/files/{file_id}/result").json()["error"] == "disk error"


def test_permanent_error_is_not_retried(
    auth_client: TestClient,
    db_session: Session,
    queued_tasks: list[tuple],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    attempts = []

    def _missing_file(path: str) -> dict:
        attempts.append(path)
        raise FileNotFoundError("missing file")

    monkeypatch.setattr("app.tasks.text_tasks.analyze_text", _missing_file)
    file_id = _upload(auth_client, "a.txt", b"x", "text/plain")
    _run_queued(queued_tasks, db_session)

    assert len(attempts) == 1
    assert auth_client.get(f"/files/{file_id}/result").json()["status"] == "failed"


def test_upload_survives_unavailable_queue(
    auth_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _unavailable(*args: str) -> None:
        raise ConnectionError

    monkeypatch.setattr(
        "app.services.dispatch_service.process_text.delay", _unavailable
    )
    file_id = _upload(auth_client, "a.txt", b"x", "text/plain")

    assert auth_client.get(f"/files/{file_id}/result").json()["status"] == "failed"


def test_result_is_409_while_pending(auth_client: TestClient) -> None:
    file_id = _upload(auth_client, "a.txt", b"x", "text/plain")

    response = auth_client.get(f"/files/{file_id}/result")

    assert response.status_code == 409
    assert response.json()["detail"] == "Le traitement du fichier n'est pas terminé"


@pytest.mark.eager
def test_upload_runs_whole_pipeline(auth_client: TestClient) -> None:
    file_id = _upload(
        auth_client,
        "eager.txt",
        b"un deux trois",
        "text/plain",
    )

    response = auth_client.get(f"/files/{file_id}/result")

    assert response.status_code == 200
    assert response.json()["status"] == "done"


def test_worker_knows_every_table() -> None:
    """The worker never imports the routes, so run it in a fresh process."""
    code = (
        "from app.core.celery_app import celery_app\n"
        "celery_app.loader.import_default_modules()\n"
        "from app.db.base import Base\n"
        "Base.metadata.sorted_tables\n"
    )
    subprocess.run([sys.executable, "-c", code], check=True)


def _steps(client: TestClient, file_id: str) -> dict[str, str]:
    response = client.get(f"/files/{file_id}/steps")
    return {step["name"]: step["status"] for step in response.json()}


def test_image_pipeline_exposes_its_steps(
    auth_client: TestClient, db_session: Session, queued_tasks: list[tuple]
) -> None:
    file_id = _upload(auth_client, "a.png", _png(), "image/png")
    names = ["inspect", "resize", "thumbnail", "finalize"]
    assert _steps(auth_client, file_id) == dict.fromkeys(names, "pending")

    _run_queued(queued_tasks, db_session)

    assert _steps(auth_client, file_id) == dict.fromkeys(names, "done")
    result = auth_client.get(f"/files/{file_id}/result").json()["result"]
    assert result["format"] == "PNG"
    assert result["original_size"] == [1600, 800]
    thumbnail = auth_client.get(
        f"/files/{file_id}/result/download?variant=thumbnail"
    ).content
    assert Image.open(io.BytesIO(thumbnail)).size == (200, 100)


def test_failed_step_stops_the_pipeline(
    auth_client: TestClient, db_session: Session, queued_tasks: list[tuple]
) -> None:
    file_id = _upload(auth_client, "broken.png", b"not an image", "image/png")

    _run_queued(queued_tasks, db_session)

    steps = _steps(auth_client, file_id)
    assert steps["inspect"] == "failed"
    assert steps["finalize"] == "pending"
    assert auth_client.get(f"/files/{file_id}").json()["status"] == "failed"


def test_single_step_files_have_no_steps(auth_client: TestClient) -> None:
    file_id = _upload(auth_client, "a.txt", b"x", "text/plain")

    assert _steps(auth_client, file_id) == {}
