"""Every business endpoint must require an authenticated user."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.v1.router import router
from app.database import Base, get_db


@pytest.fixture()
def api_client():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")

    def override_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as client:
        yield client
    engine.dispose()


UNAUTHENTICATED_CASES = [
    ("get", "/api/v1/workflows"),
    ("get", "/api/v1/templates"),
    ("get", "/api/v1/integrations"),
    ("get", "/api/v1/analytics/overview"),
    ("get", "/api/v1/tasks"),
    ("get", "/api/v1/approvals"),
    ("get", "/api/v1/notifications"),
    ("get", "/api/v1/organizations"),
    ("get", "/api/v1/users"),
    ("post", "/api/v1/ai/generate-workflow"),
    ("post", "/api/v1/ai/explain-workflow"),
    ("post", "/api/v1/ai/analyze-execution"),
    ("post", "/api/v1/ai/suggest-improvements"),
    ("post", "/api/v1/python/documents/process"),
    ("post", "/api/v1/python/invoices/extract"),
    
    ("post", "/api/v1/organizations/1/invitations"),
    ("post", "/api/v1/workflows/1/publish"),
    ("post", "/api/v1/workflows/1/execute"),
]


@pytest.mark.parametrize("method,path", UNAUTHENTICATED_CASES)
def test_endpoints_reject_anonymous_requests(api_client, method, path):
    kwargs = {"json": {}} if method == "post" else {}
    response = getattr(api_client, method)(path, **kwargs)
    assert response.status_code == 401, f"{method} {path} returned {response.status_code}"
    assert "authentication required" in response.json()["detail"].lower()


@pytest.mark.parametrize("method,path", [
    ("get", "/api/v1/workflows"),
    ("get", "/api/v1/templates"),
    ("post", "/api/v1/ai/generate-workflow"),
])
def test_endpoints_reject_tampered_tokens(api_client, method, path):
    kwargs = {"json": {}} if method == "post" else {}
    response = getattr(api_client, method)(
        path, headers={"Authorization": "Bearer not-a-real-jwt"}, **kwargs,
    )
    assert response.status_code == 401
