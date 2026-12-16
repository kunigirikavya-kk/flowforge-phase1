from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.api_client import AuthenticatedAPIClient, SessionExpiredError
from app.config import settings
from app.core.security import create_access_token


class FakeResponse:
    def __init__(self, status_code: int, data: dict, cookies: dict | None = None):
        self.status_code = status_code
        self.ok = status_code < 400
        self._data = data
        self.cookies = cookies or {}
        self.content = b"1" if data else b""
        self.text = str(data)
        self.reason = "Unauthorized"

    def json(self):
        return self._data


def signed_access_token(expiration: datetime) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": "42",
            "org": 7,
            "role": "admin",
            "iat": now,
            "exp": expiration,
            "type": "access",
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )


class FakeSession:
    def __init__(self):
        self.expired_tokens: set[str] = set()
        self.refresh_calls: list[str | None] = []
        self.workflow_authorization: list[str | None] = []
        self.workflow_cookies: list[dict | None] = []
        self.invalid_refresh = False
        self.rotations = 0

    def post(self, url, json=None, cookies=None, timeout=None):
        if url.endswith("/auth/login"):
            return FakeResponse(200, {"access_token": signed_access_token(
                datetime.now(timezone.utc) + timedelta(minutes=15)
            )}, {"flowforge_refresh": "refresh-A"})
        if url.endswith("/auth/refresh"):
            refresh = (cookies or {}).get("flowforge_refresh")
            self.refresh_calls.append(refresh)
            if self.invalid_refresh or refresh not in {"refresh-A", "refresh-B"}:
                return FakeResponse(401, {"detail": "Refresh token is invalid"})
            self.rotations += 1
            new_refresh = "refresh-B" if self.rotations == 1 else "refresh-C"
            new_access = signed_access_token(
                datetime.now(timezone.utc) + timedelta(minutes=15 + self.rotations)
            )
            return FakeResponse(
                200,
                {"access_token": new_access, "expires_in": 900},
                {"flowforge_refresh": new_refresh},
            )
        return FakeResponse(200, {"detail": "ok"})

    def request(self, method, url, headers=None, cookies=None, timeout=None, **kwargs):
        token = (headers or {}).get("Authorization", "").removeprefix("Bearer ")
        if url.endswith("/workflows"):
            self.workflow_authorization.append(token or None)
            self.workflow_cookies.append(cookies)
            try:
                claims = jwt.decode(
                    token,
                    settings.jwt_secret_key,
                    algorithms=[settings.jwt_algorithm],
                )
                valid = claims.get("type") == "access" and token not in self.expired_tokens
            except jwt.InvalidTokenError:
                valid = False
            if not valid:
                return FakeResponse(401, {"detail": "Invalid or expired token"})
            return FakeResponse(200, [{"id": 3, "name": "Invoice Automation"}])
        return FakeResponse(200, {"detail": "ok"})


def test_expired_access_token_refreshes_and_retries_authenticated_workflow_request():
    requester = FakeSession()
    expired_access = signed_access_token(datetime.now(timezone.utc) - timedelta(seconds=1))
    client = AuthenticatedAPIClient(
        "http://localhost:8000/api/v1",
        access_token=expired_access,
        refresh_token="refresh-A",
        session=requester,
    )

    result = client.request("GET", "/workflows")

    assert result == [{"id": 3, "name": "Invoice Automation"}]
    assert requester.refresh_calls == ["refresh-A"]
    assert client.refresh_token == "refresh-B"
    assert requester.workflow_authorization[-1] == client.access_token
    assert requester.workflow_cookies == [None, None]


def test_refresh_rotation_is_used_on_later_request():
    requester = FakeSession()
    expired_access = signed_access_token(datetime.now(timezone.utc) - timedelta(seconds=1))
    client = AuthenticatedAPIClient(
        "http://localhost:8000/api/v1",
        access_token=expired_access,
        refresh_token="refresh-A",
        session=requester,
    )
    client.request("GET", "/workflows")
    requester.expired_tokens.add(client.access_token)

    client.request("GET", "/workflows")

    assert requester.refresh_calls == ["refresh-A", "refresh-B"]
    assert client.refresh_token == "refresh-C"


def test_failed_refresh_clears_session_and_reports_expiration():
    requester = FakeSession()
    requester.invalid_refresh = True
    tokens = []
    client = AuthenticatedAPIClient(
        "http://localhost:8000/api/v1",
        access_token="invalid-access",
        refresh_token="expired-refresh",
        session=requester,
        on_tokens_changed=lambda access, refresh: tokens.append((access, refresh)),
    )

    with pytest.raises(SessionExpiredError, match="session expired"):
        client.request("GET", "/workflows")

    assert client.access_token is None
    assert client.refresh_token is None
    assert tokens[-1] == (None, None)
    assert requester.workflow_authorization == ["invalid-access"]
    assert requester.refresh_calls == ["expired-refresh"]


def test_invalid_access_token_without_refresh_does_not_retry():
    requester = FakeSession()
    client = AuthenticatedAPIClient(
        "http://localhost:8000/api/v1",
        access_token="not-a-jwt",
        session=requester,
    )

    with pytest.raises(SessionExpiredError):
        client.request("GET", "/workflows")

    assert requester.workflow_authorization == ["not-a-jwt"]
    assert requester.refresh_calls == []


def test_authenticated_workflow_request_uses_bearer_access_token():
    requester = FakeSession()
    token = signed_access_token(datetime.now(timezone.utc) + timedelta(minutes=15))
    client = AuthenticatedAPIClient(
        "http://localhost:8000/api/v1",
        access_token=token,
        refresh_token="refresh-A",
        session=requester,
    )

    assert client.request("GET", "/workflows")[0]["id"] == 3
    assert requester.workflow_authorization == [token]


def test_login_captures_server_refresh_cookie():
    requester = FakeSession()
    client = AuthenticatedAPIClient("http://localhost:8000/api/v1", session=requester)

    result = client.login("admin@example.test", "password")

    assert result["access_token"] == client.access_token
    assert client.refresh_token == "refresh-A"


def test_backend_issues_short_lived_access_tokens():
    token = create_access_token(42, 7, "admin")
    claims = jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
    )

    assert claims["exp"] - claims["iat"] == settings.access_token_minutes * 60
    assert settings.access_token_minutes == 15
