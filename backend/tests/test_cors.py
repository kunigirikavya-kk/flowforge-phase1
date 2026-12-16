from fastapi.testclient import TestClient

from app.config import Settings, settings
from app.main import app


def test_vite_fallback_port_is_allowed_by_default(monkeypatch):
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    monkeypatch.delenv("cors_origins", raising=False)
    assert Settings(_env_file=None).cors_origins == [
        "http://localhost:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
    ]


def test_auth_cors_preflight_accepts_configured_origins():
    # No lifespan/database is needed for a CORS preflight.
    with_client = TestClient(app)
    for origin in settings.cors_origins:
        response = with_client.options(
            "/api/v1/auth/login",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type,authorization",
            },
        )
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == origin
        assert response.headers["access-control-allow-credentials"] == "true"


def test_untrusted_origin_is_not_allowed():
    origin = "https://untrusted-flowforge-test.invalid"
    assert origin not in settings.cors_origins
    response = TestClient(app).options(
        "/api/v1/auth/login",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers
