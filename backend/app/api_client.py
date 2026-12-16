from __future__ import annotations

from typing import Any, Callable
from urllib.parse import urljoin

import requests

REFRESH_COOKIE = "flowforge_refresh"


class APIError(RuntimeError):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"API request failed ({status_code}): {detail}")


class SessionExpiredError(APIError):
    def __init__(self, detail: str = "Your session expired. Please sign in again."):
        super().__init__(401, detail)


class AuthenticatedAPIClient:
    """Requests client with one refresh attempt and one retry per API call."""

    def __init__(
        self,
        base_url: str,
        access_token: str | None = None,
        refresh_token: str | None = None,
        session: requests.Session | None = None,
        on_tokens_changed: Callable[[str | None, str | None], None] | None = None,
    ):
        self.base_url = base_url.rstrip("/") + "/"
        self.access_token = access_token
        self.refresh_token = refresh_token
        self.session = session or requests.Session()
        self.on_tokens_changed = on_tokens_changed

    def _set_tokens(self, access: str | None, refresh: str | None) -> None:
        self.access_token = access
        self.refresh_token = refresh
        if self.on_tokens_changed:
            self.on_tokens_changed(access, refresh)

    def _url(self, path: str) -> str:
        return urljoin(self.base_url, path.lstrip("/"))

    @staticmethod
    def _json(response: requests.Response) -> Any:
        if response.content:
            try:
                return response.json()
            except ValueError:
                return None
        return None

    @staticmethod
    def _raise_api_error(response: requests.Response) -> None:
        try:
            detail = response.json().get("detail", response.text)
        except (ValueError, AttributeError):
            detail = response.text
        if isinstance(detail, (dict, list)):
            detail = str(detail)
        raise APIError(response.status_code, str(detail or response.reason))

    def login(self, email: str, password: str) -> dict:
        response = self.session.post(
            self._url("/auth/login"),
            json={"email": email, "password": password},
            timeout=30,
        )
        if not response.ok:
            self._raise_api_error(response)
        result = self._json(response) or {}
        refresh = response.cookies.get(REFRESH_COOKIE)
        if refresh is None:
            refresh = self.session.cookies.get(REFRESH_COOKIE)
        if not result.get("access_token") or not refresh:
            self._set_tokens(None, None)
            raise SessionExpiredError("Login response did not contain valid session credentials.")
        self._set_tokens(result["access_token"], refresh)
        return result

    def _refresh(self) -> bool:
        if not self.refresh_token:
            return False
        try:
            response = self.session.post(
                self._url("/auth/refresh"),
                cookies={REFRESH_COOKIE: self.refresh_token},
                timeout=30,
            )
            if not response.ok:
                return False
            result = self._json(response) or {}
            rotated_refresh = response.cookies.get(REFRESH_COOKIE)
            if rotated_refresh is None:
                rotated_refresh = self.session.cookies.get(REFRESH_COOKIE)
            if not result.get("access_token") or not rotated_refresh:
                return False
            self._set_tokens(result["access_token"], rotated_refresh)
            return True
        except requests.RequestException:
            return False

    def request(
        self,
        method: str,
        path: str,
        *,
        retry_auth: bool = True,
        **kwargs: Any,
    ) -> Any:
        headers = dict(kwargs.pop("headers", {}))
        if self.access_token:
            headers["Authorization"] = f"Bearer {self.access_token}"
        cookies = dict(kwargs.pop("cookies", {}))
        if path.rstrip("/") == "/auth/logout" and self.refresh_token:
            cookies[REFRESH_COOKIE] = self.refresh_token
        timeout = kwargs.pop("timeout", 30)
        if cookies:
            kwargs["cookies"] = cookies
        response = self.session.request(
            method,
            self._url(path),
            headers=headers,
            timeout=timeout,
            **kwargs,
        )

        auth_endpoint = path.rstrip("/") in {"/auth/login", "/auth/refresh"}
        if response.status_code == 401 and retry_auth and not auth_endpoint:
            if self._refresh():
                retry_headers = dict(kwargs.pop("headers", {}))
                retry_headers["Authorization"] = f"Bearer {self.access_token}"
                retry_cookies = dict(cookies)
                if retry_cookies:
                    kwargs["cookies"] = retry_cookies
                retry = self.session.request(
                    method,
                    self._url(path),
                    headers=retry_headers,
                    timeout=timeout,
                    **kwargs,
                )
                if retry.status_code == 401:
                    self._set_tokens(None, None)
                    raise SessionExpiredError()
                if not retry.ok:
                    self._raise_api_error(retry)
                return self._json(retry)
            self._set_tokens(None, None)
            raise SessionExpiredError()

        if not response.ok:
            self._raise_api_error(response)
        return self._json(response)

    def logout(self) -> str | None:
        logout_error = None
        if self.refresh_token:
            try:
                self.request("POST", "/auth/logout", retry_auth=False)
            except (APIError, requests.RequestException) as exc:
                logout_error = str(exc)
        self._set_tokens(None, None)
        return (
            f"Local sign-out completed, but server sign-out failed: {logout_error}"
            if logout_error
            else None
        )
