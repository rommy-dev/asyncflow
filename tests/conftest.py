import shutil
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import StaticPool, create_engine
from sqlalchemy.orm import Session, sessionmaker

import app.models.file  # noqa: F401 — register models on Base.metadata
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
