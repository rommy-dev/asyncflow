import contextlib
import io
import uuid

import pytest
from fastapi.testclient import TestClient
from PIL import UnidentifiedImageError
from sqlalchemy.orm import Session, sessionmaker
from starlette.websockets import WebSocketDisconnect

from app.core.config import settings
from app.services import notification_service
from app.services.notification_service import publish_job_event
from app.tasks.image_tasks import image_pipeline
from app.tasks.text_tasks import process_text
from tests.conftest import FakeEventBus, login_headers

TASKS = {"process_text": process_text}


@pytest.fixture(autouse=True)
def _worker_session(monkeypatch: pytest.MonkeyPatch, db_session: Session) -> None:
    monkeypatch.setattr(
        "app.services.job_service.SessionLocal",
        sessionmaker(bind=db_session.get_bind()),
    )


def _upload(client: TestClient, content_type: str = "text/plain") -> str:
    files = {"file": ("a.txt", io.BytesIO(b"un deux"), content_type)}
    return client.post("/files/upload", files=files).json()["id"]


def _run(queued_tasks: list[tuple]) -> None:
    [(name, *args)] = queued_tasks
    if name == "image_pipeline":
        # A real worker records the failure and stops; run inline, it also raises.
        with contextlib.suppress(UnidentifiedImageError):
            image_pipeline(*args).apply()
    else:
        TASKS[name].apply(args=args)


def _token(client: TestClient) -> str:
    return client.headers["Authorization"].split()[1]


def _assert_closed(websocket, code: int) -> None:
    with pytest.raises(WebSocketDisconnect) as closed:
        websocket.receive_json()
    assert closed.value.code == code


def test_client_receives_each_state(
    auth_client: TestClient, queued_tasks: list[tuple], event_bus: FakeEventBus
) -> None:
    file_id = _upload(auth_client)

    with auth_client.websocket_connect(f"/files/{file_id}/ws") as websocket:
        websocket.send_json({"token": _token(auth_client)})
        assert websocket.receive_json()["status"] == "pending"

        _run(queued_tasks)

        assert websocket.receive_json()["status"] == "processing"
        done = websocket.receive_json()
        assert done["status"] == "done"
        assert done["result"]["word_count"] == 2
        _assert_closed(websocket, 1000)

    assert event_bus.subscribers[file_id] == []


def test_client_receives_the_failure(
    auth_client: TestClient, queued_tasks: list[tuple]
) -> None:
    file_id = _upload(auth_client, "image/png")

    with auth_client.websocket_connect(f"/files/{file_id}/ws") as websocket:
        websocket.send_json({"token": _token(auth_client)})
        websocket.receive_json()
        _run(queued_tasks)

        assert websocket.receive_json()["status"] == "processing"
        failed = websocket.receive_json()
        assert failed["status"] == "failed"
        assert failed["error"]


def test_finished_job_is_sent_at_once(
    auth_client: TestClient, queued_tasks: list[tuple]
) -> None:
    file_id = _upload(auth_client)
    _run(queued_tasks)

    with auth_client.websocket_connect(f"/files/{file_id}/ws") as websocket:
        websocket.send_json({"token": _token(auth_client)})
        assert websocket.receive_json()["status"] == "done"
        _assert_closed(websocket, 1000)


def test_lost_event_is_recovered_from_the_database(
    auth_client: TestClient,
    queued_tasks: list[tuple],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.api.routes.file_events.RECHECK_SECONDS", 0.05)
    monkeypatch.setattr(notification_service, "publish_job_event", lambda *_: None)
    file_id = _upload(auth_client)

    with auth_client.websocket_connect(f"/files/{file_id}/ws") as websocket:
        websocket.send_json({"token": _token(auth_client)})
        assert websocket.receive_json()["status"] == "pending"
        _run(queued_tasks)

        status = websocket.receive_json()["status"]
        if status == "processing":
            status = websocket.receive_json()["status"]
        assert status == "done"


def test_leaving_early_removes_the_subscription(
    auth_client: TestClient, event_bus: FakeEventBus
) -> None:
    file_id = _upload(auth_client)

    with auth_client.websocket_connect(f"/files/{file_id}/ws") as websocket:
        websocket.send_json({"token": _token(auth_client)})
        websocket.receive_json()
        assert len(event_bus.subscribers[file_id]) == 1

    assert event_bus.subscribers[file_id] == []


@pytest.mark.parametrize("message", [{"token": "wrong"}, {}, []])
def test_bad_authentication_is_refused(client: TestClient, message) -> None:
    with client.websocket_connect(f"/files/{uuid.uuid4()}/ws") as websocket:
        websocket.send_json(message)
        _assert_closed(websocket, 1008)


def test_another_users_file_is_refused(auth_client: TestClient) -> None:
    file_id = _upload(auth_client)
    bob = login_headers(auth_client, "bob@example.com")["Authorization"].split()[1]

    with auth_client.websocket_connect(f"/files/{file_id}/ws") as websocket:
        websocket.send_json({"token": bob})
        _assert_closed(websocket, 1008)


def test_unreachable_redis_does_not_fail_the_job(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "redis_url", "redis://localhost:1/0")
    notification_service._publisher.cache_clear()

    publish_job_event(uuid.uuid4(), {"status": "done"})

    notification_service._publisher.cache_clear()
