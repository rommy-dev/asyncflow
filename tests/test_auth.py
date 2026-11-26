import pytest
from fastapi.testclient import TestClient

from app.core.security import decode_access_token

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
