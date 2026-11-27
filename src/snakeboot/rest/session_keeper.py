import hashlib
import hmac
import secrets
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import Final, override

from snakeboot.rest.request_forgery import CSRF_COOKIE, InvalidCsrfTokenError
from snakeboot.rest.session import Session, SessionWriter
from snakeboot.security import Principal, SessionRepository, StoredSession

TOUCH_AFTER: Final = timedelta(minutes=1)
"""How long after its last call a session is kept again when a call comes: the idle timeout slides by the minute, and a
browser that calls every second writes no row every second."""


def _now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class SessionPolicy:
    """How long a sign-in session lasts, and the name of its cookie: `[server.session]` in no framework's terms.

    `timeout` is how long it lasts after its last call, `absolute_timeout` (None: no such limit) how long after it
    began, however active.
    """

    timeout: timedelta
    absolute_timeout: timedelta | None = None
    cookie_name: str = "SESSION"

    def expires_at(self, created_at: datetime, last_accessed_at: datetime) -> datetime:
        """When a session that began at `created_at` and was last called at `last_accessed_at` ends."""
        idle = last_accessed_at + self.timeout
        return idle if self.absolute_timeout is None else min(idle, created_at + self.absolute_timeout)


@dataclass(frozen=True, slots=True)
class PresentedSession:
    """What a call carries of its session: the id in the session cookie, and the CSRF token in its own cookie."""

    session_id: str | None = None
    csrf_cookie: str | None = None


@dataclass(frozen=True, slots=True)
class SessionCookie:
    """A cookie the answer sets: `value` for `max_age` seconds, or, with `max_age` 0, the end of the cookie.

    `http_only` keeps it from the page's script: the session cookie is, the CSRF token's is not.
    """

    name: str
    value: str
    max_age: int
    http_only: bool


class SessionKeeper(SessionWriter):
    """The sign-in session of one call, like Spring Session's `SessionRepositoryFilter` with Spring Security's
    `CookieCsrfTokenRepository`, in no web framework's terms.

    It finds the session the session cookie names, the first time the call asks, and forgets one that expired; a call
    a minute or more after the last one slides its timeout on. It checks the CSRF token of an unsafe call, keeps what
    the endpoint changed of the `Session` at once, and says which cookies the answer sets: the session's id and its
    CSRF token after a sign-in or a slide, their end after a sign-out. The store never sees an id: it keeps each
    session by the SHA-256 of it.
    """

    def __init__(
        self,
        repository: Callable[[], SessionRepository],
        policy: SessionPolicy,
        presented: PresentedSession,
        *,
        now: Callable[[], datetime] = _now,
    ) -> None:
        self._repository = repository
        self._policy = policy
        self._presented = presented
        self._now = now
        self._loaded = False
        self._session_id: str | None = None
        self._stored: StoredSession | None = None
        self._view: Session | None = None
        self._session_cookie_due = False
        self._ended = False

    def session(self) -> Session:
        """Returns the call's `Session`, whose changes are kept at once: an empty one when the call names none."""
        self._load()
        if self._view is None:
            stored = self._stored
            self._view = Session(
                stored.principal if stored is not None else None,
                stored.attributes if stored is not None else None,
                writer=self,
            )
        return self._view

    def principal(self) -> Principal | None:
        """Returns who signed in to the session the call names, or None."""
        self._load()
        return self._stored.principal if self._stored is not None else None

    def check_csrf_token(self, token: str | None) -> None:
        """Raises `InvalidCsrfTokenError` when the call names a session and `token` is not the session's."""
        self._load()
        if self._stored is None:
            return
        if token is None or not hmac.compare_digest(token.encode(), self._stored.csrf_token.encode()):
            raise InvalidCsrfTokenError(
                "This call of a signed-in session lacks its CSRF token: send the cookie XSRF-TOKEN back in the header "
                "X-XSRF-TOKEN."
            )

    def cookies(self) -> list[SessionCookie]:
        """Returns the cookies the answer sets, reading nothing: the session's and its CSRF token's, or their end."""
        if self._ended:
            return [SessionCookie(name, "", 0, http_only=name != CSRF_COOKIE) for name in self._cookie_names()]
        stored, session_id = self._stored, self._session_id
        if stored is None or session_id is None:
            return []
        max_age = max(round((stored.expires_at - self._now()).total_seconds()), 1)
        cookies = []
        if self._session_cookie_due:
            cookies.append(SessionCookie(self._policy.cookie_name, session_id, max_age, http_only=True))
        if self._session_cookie_due or self._presented.csrf_cookie != stored.csrf_token:
            cookies.append(SessionCookie(CSRF_COOKIE, stored.csrf_token, max_age, http_only=False))
        return cookies

    @override
    def signed_in(self, session: Session) -> None:
        self._load()
        self._begin(session)

    @override
    def signed_out(self) -> None:
        self._load()
        if self._session_id is not None:
            self._repository().delete(_key_of(self._session_id))
        self._session_id, self._stored, self._ended = None, None, True

    @override
    def changed(self, session: Session) -> None:
        self._load()
        if self._stored is None or self._session_id is None:
            self._begin(session)
            return
        self._keep(replace(self._stored, attributes=session.attributes))

    def _load(self) -> None:
        if self._loaded:
            return
        self._loaded = True
        presented = self._presented.session_id
        if not presented:
            return
        repository, now = self._repository(), self._now()
        stored = repository.find(_key_of(presented))
        if stored is None or stored.expires_at <= now:
            if stored is not None:
                repository.delete(_key_of(presented))
            return
        self._session_id, self._stored = presented, stored
        if now - stored.last_accessed_at >= TOUCH_AFTER:
            self._keep(
                replace(stored, last_accessed_at=now, expires_at=self._policy.expires_at(stored.created_at, now))
            )
            self._session_cookie_due = True

    def _begin(self, session: Session) -> None:
        # A new id at every sign-in, against session fixation; the attributes stay, as with Spring's changeSessionId.
        repository, now = self._repository(), self._now()
        if self._session_id is not None:
            repository.delete(_key_of(self._session_id))
        repository.delete_expired(now)
        self._session_id = secrets.token_urlsafe(32)
        self._ended = False
        self._keep(
            StoredSession(
                principal=session.principal,
                csrf_token=secrets.token_urlsafe(32),
                created_at=now,
                last_accessed_at=now,
                expires_at=self._policy.expires_at(now, now),
                attributes=session.attributes,
            )
        )
        self._session_cookie_due = True

    def _keep(self, stored: StoredSession) -> None:
        if self._session_id is None:
            raise RuntimeError("A session is kept under its id; it has none.")
        self._repository().save(_key_of(self._session_id), stored)
        self._stored = stored

    def _cookie_names(self) -> tuple[str, str]:
        return self._policy.cookie_name, CSRF_COOKIE


def _key_of(session_id: str) -> str:
    return hashlib.sha256(session_id.encode()).hexdigest()
