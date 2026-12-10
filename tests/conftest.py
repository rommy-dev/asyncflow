import asyncio
import queue
import time
from collections import defaultdict
from collections.abc import Generator
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import StaticPool, create_engine
from sqlalchemy.orm import Session, sessionmaker

import app.models.file  # noqa: F401 — register models on Base.metadata
import app.models.job  # noqa: F401
import app.models.user  # noqa: F401
from app.core.celery_app import celery_app
from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.services import notification_service
from app.services.notification_service import get_subscriber
from app.services.storage import Storage, get_storage


@pytest.fixture(autouse=True)
def storage(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> Generator[Storage, None, None]:
    """Give every test its own local storage folder."""
    monkeypatch.setattr(settings, "storage_backend", "local")
    monkeypatch.setattr(settings, "local_storage_path", str(tmp_path / "storage"))
    get_storage.cache_clear()
    yield get_storage()
    get_storage.cache_clear()


class FakeEventBus:
    """In-memory stand-in for Redis pub/sub."""

    def __init__(self) -> None:
        self.subscribers: defaultdict[str, list[queue.Queue]] = defaultdict(list)

    def publish(self, file_id, event: dict) -> None:
        for events in self.subscribers.get(str(file_id), []):
            events.put(event)

    @asynccontextmanager
    async def subscribe(self, file_id):
        events: queue.Queue = queue.Queue()
        self.subscribers[str(file_id)].append(events)

        class Subscription:
            async def next_event(self, timeout: float) -> dict | None:
                deadline = time.monotonic() + timeout
                while events.empty() and time.monotonic() < deadline:
                    await asyncio.sleep(0.01)
                return None if events.empty() else events.get()

        try:
            yield Subscription()
        finally:
            self.subscribers[str(file_id)].remove(events)


@pytest.fixture(autouse=True)
def event_bus(monkeypatch: pytest.MonkeyPatch) -> Generator[FakeEventBus, None, None]:
    bus = FakeEventBus()
    monkeypatch.setattr(notification_service, "publish_job_event", bus.publish)
    app.dependency_overrides[get_subscriber] = lambda: bus.subscribe
    yield bus
    app.dependency_overrides.pop(get_subscriber, None)


@pytest.fixture(autouse=True)
def queued_tasks(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> list[tuple]:
    """Record the tasks sent to the queue instead of contacting Redis.

    Tests marked with @pytest.mark.eager run the tasks immediately instead.
    """
    calls: list[tuple] = []
    if request.node.get_closest_marker("eager"):
        monkeypatch.setattr(celery_app.conf, "task_always_eager", True)
        return calls
    monkeypatch.setattr(
        "app.services.dispatch_service.start_image_pipeline",
        lambda *args: calls.append(("image_pipeline", *args)),
    )
    for name in ("process_text", "process_csv"):
        monkeypatch.setattr(
            f"app.services.dispatch_service.{name}.delay",
            lambda *args, name=name: calls.append((name, *args)),
        )
    return calls


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """In-memory SQLite session — isolated per test."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """TestClient with DB dependency overridden to use the isolated test session."""

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


def login_headers(client: TestClient, email: str) -> dict[str, str]:
    """Register a user, log in and return the Authorization header."""
    password = "secret123"
    client.post("/auth/register", json={"email": email, "password": password})
    response = client.post(
        "/auth/login", data={"username": email, "password": password}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture()
def auth_client(client: TestClient) -> TestClient:
    client.headers.update(login_headers(client, "alice@example.com"))
    return client
