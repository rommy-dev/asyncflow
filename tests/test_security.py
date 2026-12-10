import uuid

import pytest

from app.core.config import settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_password_is_hashed_and_verified() -> None:
    hashed = hash_password("secret123")

    assert hashed != "secret123"
    assert verify_password("secret123", hashed) is True
    assert verify_password("mauvais", hashed) is False


def test_token_roundtrip() -> None:
    user_id = uuid.uuid4()
    token = create_access_token(user_id)
    decoded_user_id = decode_access_token(token)
    assert decoded_user_id == user_id


def test_tampered_token_is_rejected() -> None:
    user_id = uuid.uuid4()
    token = create_access_token(user_id)
    tampered_token = token + "tampered"
    decoded_user_id = decode_access_token(tampered_token)
    assert decoded_user_id is None


def test_expired_token_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "access_token_expire_minutes", -1)
    token = create_access_token(uuid.uuid4())

    assert decode_access_token(token) is None
