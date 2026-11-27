from typing import Final

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from snakeboot.configuration import SecurityHeadersProperties

DEFAULT_FRAME_OPTIONS: Final = "DENY"
"""`X-Frame-Options` without `[server.headers] frame_options`: no page frames an answer, Spring Security's default."""

NO_STORE: Final = "no-store"
"""`Cache-Control` of an answer that names no caching of its own: nobody keeps what an endpoint answered."""


class SecurityHeadersMiddleware:
    """Adds the security headers of `[server.headers]` to every answer, like Spring Security's `headers()`.

    `X-Content-Type-Options: nosniff`, `X-Frame-Options` and, on an answer without one, `Cache-Control: no-store` go
    on every answer; the `Content-Security-Policy` on every answer but the pages of `unguarded_paths` (Swagger UI,
    whose scripts come from a CDN); `Strict-Transport-Security` and `Referrer-Policy` when the table names them. A
    header the answer sets itself stays as it is.
    """

    def __init__(
        self, app: ASGIApp, properties: SecurityHeadersProperties | None, unguarded_paths: frozenset[str]
    ) -> None:
        self._app = app
        self._headers = _headers_of(properties)
        self._content_security_policy = properties.content_security_policy if properties is not None else None
        self._unguarded_paths = unguarded_paths

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Calls the application and adds the headers to its answer; other scopes than HTTP pass through."""
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        headers = dict(self._headers)
        if self._content_security_policy is not None and scope["path"] not in self._unguarded_paths:
            headers["Content-Security-Policy"] = self._content_security_policy

        async def with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                answered = MutableHeaders(scope=message)
                for name, value in headers.items():
                    if name not in answered:
                        answered[name] = value
            await send(message)

        await self._app(scope, receive, with_headers)


def _headers_of(properties: SecurityHeadersProperties | None) -> dict[str, str]:
    headers = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": DEFAULT_FRAME_OPTIONS,
        "Cache-Control": NO_STORE,
    }
    if properties is None:
        return headers
    if properties.frame_options is not None:
        headers["X-Frame-Options"] = properties.frame_options
    if properties.hsts is not None:
        headers["Strict-Transport-Security"] = properties.hsts
    if properties.referrer_policy is not None:
        headers["Referrer-Policy"] = properties.referrer_policy
    return headers
