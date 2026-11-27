from collections.abc import Iterable, Mapping
from typing import Final
from urllib.parse import urlsplit

CSRF_COOKIE: Final = "XSRF-TOKEN"
"""The cookie that hands a signed-in page its CSRF token: its script reads it, like Spring's `CookieCsrfTokenRepository`
(and the default of Angular and axios)."""

CSRF_HEADER: Final = "X-XSRF-TOKEN"
"""The header in which an unsafe call of a session sends the CSRF token back."""

SAFE_METHODS: Final = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})
"""The methods that change nothing, and so need neither the CSRF token nor the caller's own origin."""

CROSS_SITE: Final = "cross-site"
"""`Sec-Fetch-Site` of a call that a page of another site made the browser send."""


class InvalidCsrfTokenError(PermissionError):
    """Raised when an unsafe call of a sign-in session lacks its CSRF token or carries another, like Spring Security's
    `InvalidCsrfTokenException`: a page of another site made the browser send the session cookie.

    The endpoint is not called. An advice answers it like any error; without one the API answers 403 with
    `{"code": "invalid_csrf_token", "detail": ...}`.
    """


class CrossOriginRequestError(PermissionError):
    """Raised when a page of another origin made the browser send an unsafe call to an application with sign-in
    sessions: its `Origin` names another host than the call's own (or than `[cors] allowed_origins`), or its
    `Sec-Fetch-Site` says `cross-site`.

    The endpoint is not called. An advice answers it like any error; without one the API answers 403 with
    `{"code": "cross_origin_request", "detail": ...}`.
    """


def refuse_cross_origin(headers: Mapping[str, str], trusted: Iterable[str]) -> None:
    """Raises `CrossOriginRequestError` when the browser says a page of another origin made the call.

    `headers` are the call's, by their names in lower case: its `origin`, `sec-fetch-site` and `host`; `trusted` are
    the origins whose pages may call too, as `[cors]` names them. A call without the first two (a client that is no
    browser) passes: the CSRF token of its session still guards it.
    """
    origin, fetch_site, host = headers.get("origin"), headers.get("sec-fetch-site"), headers.get("host")
    if fetch_site == CROSS_SITE:
        raise CrossOriginRequestError("A page of another site made this call (Sec-Fetch-Site: cross-site).")
    if origin is None or origin in set(trusted):
        return
    if host is None or urlsplit(origin).netloc.lower() != host.lower():
        raise CrossOriginRequestError(f"A page of another origin, {origin}, made this call.")
