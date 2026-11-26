import shutil
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import StaticPool, create_engine
from sqlalchemy.orm import Session, sessionmaker

import app.models.file  # noqa: F401 — register models on Base.metadata
import app.models.job  # noqa: F401
import app.models.user  # noqa: F401
from app.core.celery_app import celery_app
from app.db.base import Base
from app.db.session import get_db
from app.main import app

TEST_UPLOAD_DIR = Path("test_uploads")


@pytest.fixture(autouse=True)
def _test_upload_dir(monkeypatch: pytest.MonkeyPatch) -> Generator[None, None, None]:
    """Redirect uploads to a temp directory and clean up after each test."""
    TEST_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr("app.services.file_service.UPLOAD_DIR", TEST_UPLOAD_DIR)
    yield
    shutil.rmtree(TEST_UPLOAD_DIR, ignore_errors=True)


@pytest.fixture(autouse=True)
def queued_tasks(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> list[tuple]:
    """Record the tasks sent to the queue instead of contacting Redis.

    Tests marked with @pytest.mark.eager run the tasks immediately instead.
    """
    calls: list[tuple] = []
    monkeypatch.setattr("app.services.dispatch_service.RESULTS_DIR", tmp_path)
    if request.node.get_closest_marker("eager"):
        monkeypatch.setattr(celery_app.conf, "task_always_eager", True)
        return calls
    for name in ("process_image", "process_text", "process_csv"):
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
