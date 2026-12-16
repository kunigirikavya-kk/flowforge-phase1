
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.v1 import auth
from app.config import settings
from app.core.security import hash_password, verify_password
from app.database import Base, get_db
from app.models import Organization, User, PasswordResetToken
from app.routes import router as workflow_router

PASSWORD = "A memorable passphrase 123"
EMAIL = "kavya@example.com"


@pytest.fixture()
def auth_client():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    app = FastAPI()
    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(workflow_router, prefix="/api/v1")

    def override_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as client:
        yield client, engine
    engine.dispose()


def register(client, **overrides):
    return client.post("/api/v1/auth/register", json={
        "email": "  Kavya@Example.com  ",
        "full_name": "  Kavya  ",
        "organization_name": "  Example Workflows  ",
        "password": PASSWORD,
        **overrides,
    })


def login(client, **overrides):
    return client.post("/api/v1/auth/login", json={"email": EMAIL, "password": PASSWORD, **overrides})


@pytest.mark.parametrize("changes, field", [
    ({"email": "not-an-email"}, "email"),
    ({"full_name": "     "}, "full_name"),
    ({"organization_name": " "}, "organization_name"),
    ({"organization_name": "X" * 151}, "organization_name"),
    ({"password": "short"}, "password"),
    ({"password": " " * 12}, "password"),
    ({"password": "x" * 129}, "password"),
])
def test_register_rejects_invalid_inputs_without_echoing_password(auth_client, changes, field):
    client, _ = auth_client
    response = register(client, **changes)
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert any(item["loc"][-1] == field for item in detail)
    assert all("input" not in item and "ctx" not in item for item in detail)
    assert PASSWORD not in response.text


def test_registration_normalizes_and_duplicate_does_not_create_orphan_organization(auth_client):
    client, engine = auth_client
    response = register(client)
    assert response.status_code == 201
    user = response.json()
    assert user["email"] == EMAIL and user["full_name"] == "Kavya"
    assert user["role"] == "admin"
    assert "password_hash" not in user
    assert register(client, email="KAVYA@example.com").status_code == 409
    with Session(engine) as db:
        assert len(db.scalars(select(User)).all()) == 1
        assert len(db.scalars(select(Organization)).all()) == 1
        stored = db.scalar(select(User))
        assert stored.password_hash != PASSWORD
        assert verify_password(PASSWORD, stored.password_hash)


def test_login_errors_generic_and_legacy_passwords_still_work(auth_client):
    client, engine = auth_client
    assert register(client).status_code == 201
    assert login(client, password="").status_code == 422
    wrong = login(client, password="wrong")
    unknown = login(client, email="unknown@example.com", password="wrong")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"detail": "Invalid email or password"}
    with Session(engine) as db:
        user = db.scalar(select(User))
        user.password_hash = hash_password("legacy1234")
        db.commit()
    assert login(client, password="legacy1234").status_code == 200


def test_login_refresh_logout_and_protected_workflows(auth_client):
    client, _ = auth_client
    assert register(client).status_code == 201
    assert client.get("/api/v1/workflows").status_code == 401
    response = login(client, email="  KAVYA@EXAMPLE.COM ")
    assert response.status_code == 200
    assert "HttpOnly" in response.headers["set-cookie"]
    old_refresh = client.cookies.get(auth.REFRESH_COOKIE)
    bearer = {"Authorization": "Bearer " + response.json()["access_token"]}
    assert client.get("/api/v1/auth/me", headers=bearer).json()["email"] == EMAIL
    assert client.post("/api/v1/workflows", headers=bearer, json={"name": "Invoice approval"}).status_code == 201
    assert len(client.get("/api/v1/workflows", headers=bearer).json()) == 1
    refreshed = client.post("/api/v1/auth/refresh")
    assert refreshed.status_code == 200
    assert client.cookies.get(auth.REFRESH_COOKIE) != old_refresh
    assert client.post("/api/v1/auth/logout").status_code == 200
    assert client.post("/api/v1/auth/refresh").status_code == 401


def test_forgot_password_is_honest_if_smtp_not_configured(auth_client, monkeypatch):
    client, _ = auth_client
    monkeypatch.setattr(settings, "smtp_host", None)
    assert client.post("/api/v1/auth/forgot-password", json={"email": EMAIL}).status_code == 503


def test_reset_link_payload_one_time_and_revokes_refresh(auth_client, monkeypatch):
    client, engine = auth_client
    monkeypatch.setattr(settings, "smtp_host", "mailpit")
    deliveries = []
    monkeypatch.setattr(auth, "send_password_reset", lambda email, token: deliveries.append((email, token)))
    assert register(client).status_code == 201
    assert login(client).status_code == 200
    known = client.post("/api/v1/auth/forgot-password", json={"email": EMAIL})
    unknown = client.post("/api/v1/auth/forgot-password", json={"email": "unknown@example.com"})
    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json()
    assert len(deliveries) == 1
    assert deliveries[0][0] == EMAIL
    token = deliveries[0][1]
    assert token not in known.text
    with Session(engine) as db:
        assert db.scalar(select(PasswordResetToken)).token_hash != token
    reset = {"token": token, "new_password": "New strong passphrase 789"}
    assert client.post("/api/v1/auth/reset-password", json=reset).status_code == 200
    assert client.post("/api/v1/auth/reset-password", json=reset).status_code == 400
    assert client.post("/api/v1/auth/refresh").status_code == 401
    assert login(client).status_code == 401
    assert login(client, password=reset["new_password"]).status_code == 200


def test_inactive_user_cannot_login(auth_client):
    client, engine = auth_client
    assert register(client).status_code == 201
    with Session(engine) as db:
        user = db.scalar(select(User))
        user.is_active = False
        db.commit()
    assert login(client).status_code == 401


def test_existing_internal_email_account_can_sign_in_without_relaxing_registration(auth_client):
    client, engine = auth_client
    assert register(client, email="manager@example.local").status_code == 422
    assert register(client).status_code == 201
    with Session(engine) as db:
        user = db.scalar(select(User))
        user.email = "manager@example.local"
        db.commit()
    assert login(client, email="  MANAGER@example.local  ").status_code == 200
    assert login(client, email="manager@example.local", password="incorrect").status_code == 401
    assert login(client, email="not-an-email").status_code == 422
