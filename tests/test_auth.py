import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token, decode_access_token

USER = {"email": "alice@example.com", "password": "secret123"}


def test_register_hides_the_password(client: TestClient) -> None:
    response = client.post("/auth/register", json=USER)

    assert response.status_code == 201
    assert "password" not in response.json()
    assert "hashed_password" not in response.json()


def test_login_returns_a_valid_token(client: TestClient) -> None:
    user_id = client.post("/auth/register", json=USER).json()["id"]

    response = client.post(
        "/auth/login",
        data={"username": USER["email"], "password": USER["password"]},
    )

    token = response.json()["access_token"]
    assert str(decode_access_token(token)) == user_id


def test_register_rejects_a_taken_email(client: TestClient) -> None:
    client.post("/auth/register", json=USER)

    response = client.post(
        "/auth/register", json={**USER, "email": "Alice@Example.com"}
    )

    assert response.status_code == 409


def test_register_rejects_a_short_password(client: TestClient) -> None:
    response = client.post("/auth/register", json={**USER, "password": "short"})

    assert response.status_code == 422


@pytest.mark.parametrize(
    ("email", "password"),
    [(USER["email"], "wrong-password"), ("bob@example.com", USER["password"])],
)
def test_login_rejects_bad_credentials(
    client: TestClient, email: str, password: str
) -> None:
    client.post("/auth/register", json=USER)

    response = client.post(
        "/auth/login", data={"username": email, "password": password}
    )

    assert response.status_code == 401


def _login(client: TestClient) -> str:
    """Register USER, log in and return the token."""
    client.post("/auth/register", json=USER)
    response = client.post(
        "/auth/login",
        data={"username": USER["email"], "password": USER["password"]},
    )
    return response.json()["access_token"]


def test_me_returns_the_current_user(client: TestClient) -> None:
    token = _login(client)

    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json()["email"] == USER["email"]


def test_me_requires_a_token(client: TestClient) -> None:
    response = client.get("/auth/me")
    assert response.status_code == 401


@pytest.mark.parametrize("token", ["not-a-token", create_access_token(uuid.uuid4())])
def test_me_rejects_an_unusable_token(client: TestClient, token: str) -> None:
    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401
