"""Invitation lifecycle: create -> register via token -> membership + role."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.v1 import auth
from app.api.v1.organizations import router as organizations_router
from app.core.security import hash_password
from app.database import Base, get_db
from app.models import (
    Invitation,
    Organization,
    OrganizationMembership,
    User,
)

PASSWORD = "A memorable passphrase 123"


@pytest.fixture()
def org_client():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    app = FastAPI()
    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(organizations_router, prefix="/api/v1")

    def override_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as client:
        yield client, engine
    engine.dispose()


@pytest.fixture()
def admin_token(org_client):
    client, engine = org_client
    with Session(engine) as db:
        org = Organization(name="Acme", slug="acme")
        db.add(org)
        db.flush()
        db.add(User(
            email="admin@acme.example.com", full_name="Admin", role="admin",
            password_hash=hash_password(PASSWORD), organization_id=org.id,
            is_active=True,
        ))
        db.commit()
    response = client.post("/api/v1/auth/login", json={
        "email": "admin@acme.example.com", "password": PASSWORD,
    })
    assert response.status_code == 200
    return response.json()["access_token"]


def invite_member(org_client, admin_token, email="new.hire@acme.example.com", role="employee"):
    client, engine = org_client
    response = client.post(
        "/api/v1/organizations/1/invitations",
        json={"email": email, "role": role},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 200, response.text
    return response.json()["invite_token"]


def test_invited_user_registers_and_joins_organization(org_client, admin_token):
    client, engine = org_client
    token = invite_member(org_client, admin_token)

    response = client.post("/api/v1/auth/register", json={
        "email": "New.Hire@Acme.example.com",
        "full_name": "  New Hire  ",
        "password": PASSWORD,
        "invite_token": token,
    })
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["role"] == "employee"
    assert body["organization_id"] == 1

    with Session(engine) as db:
        user = db.scalar(select(User).where(User.email == "new.hire@acme.example.com"))
        assert user is not None
        membership = db.scalar(select(OrganizationMembership).where(
            OrganizationMembership.user_id == user.id
        ))
        assert membership is not None and membership.role == "employee"
        invitation = db.scalar(select(Invitation))
        assert invitation.accepted_at is not None


def test_invitation_cannot_be_reused(org_client, admin_token):
    client, _ = org_client
    token = invite_member(org_client, admin_token, email="first@acme.example.com")
    first = client.post("/api/v1/auth/register", json={
        "email": "first@acme.example.com", "full_name": "First", "password": PASSWORD,
        "invite_token": token,
    })
    assert first.status_code == 201
    second = client.post("/api/v1/auth/register", json={
        "email": "second@acme.example.com", "full_name": "Second", "password": PASSWORD,
        "invite_token": token,
    })
    assert second.status_code == 400
    assert "invalid" in second.json()["detail"].lower()


def test_invitation_rejects_mismatched_email(org_client, admin_token):
    client, _ = org_client
    token = invite_member(org_client, admin_token, email="intended@acme.example.com")
    response = client.post("/api/v1/auth/register", json={
        "email": "someone.else@acme.example.com", "full_name": "Else", "password": PASSWORD,
        "invite_token": token,
    })
    assert response.status_code == 400
    assert "email" in response.json()["detail"].lower()


def test_expired_invitation_is_rejected(org_client, admin_token):
    client, engine = org_client
    token = invite_member(org_client, admin_token)
    with Session(engine) as db:
        invitation = db.scalar(select(Invitation))
        from datetime import datetime, timedelta, timezone
        invitation.expires_at = datetime.now(timezone.utc) - timedelta(days=1)
        db.commit()

    response = client.post("/api/v1/auth/register", json={
        "email": "new.hire@acme.example.com", "full_name": "New Hire", "password": PASSWORD,
        "invite_token": token,
    })
    assert response.status_code == 400
    assert "expired" in response.json()["detail"].lower()


def test_unknown_invite_token_is_rejected(org_client, admin_token):
    client, _ = org_client
    response = client.post("/api/v1/auth/register", json={
        "email": "new.hire@acme.example.com", "full_name": "New Hire", "password": PASSWORD,
        "invite_token": "not-a-real-token",
    })
    assert response.status_code == 400


def test_register_requires_organization_name_or_invitation(org_client, admin_token):
    client, _ = org_client
    response = client.post("/api/v1/auth/register", json={
        "email": "solo@acme.example.com", "full_name": "Solo", "password": PASSWORD,
    })
    assert response.status_code == 422
    assert any(
        "Organization name is required" in str(item.get("msg", ""))
        for item in response.json()["detail"]
    )


def test_members_cannot_create_invitations(org_client, admin_token):
    client, engine = org_client
    token = invite_member(org_client, admin_token, email="member@acme.example.com")
    register = client.post("/api/v1/auth/register", json={
        "email": "member@acme.example.com", "full_name": "Member", "password": PASSWORD,
        "invite_token": token,
    })
    assert register.status_code == 201
    member_token = register.json()["access_token"] if "access_token" in register.json() else None
    if member_token is None:
        login = client.post("/api/v1/auth/login", json={
            "email": "member@acme.example.com", "password": PASSWORD,
        })
        member_token = login.json()["access_token"]
    response = client.post(
        "/api/v1/organizations/1/invitations",
        json={"email": "someone@acme.example.com", "role": "employee"},
        headers={"Authorization": f"Bearer {member_token}"},
    )
    assert response.status_code == 403
