import threading
from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import override

from snakeboot.security.principal import Principal


@dataclass(frozen=True, slots=True)
class StoredSession:
    """What the server keeps of one sign-in session, like the row of Spring Session's `SPRING_SESSION`.

    `principal` is who signed in, or None for a session that only holds `attributes` (the state of a sign-in that
    is under way, say); `csrf_token` is what an unsafe call of the session must carry; `expires_at` is when it ends
    unless a call comes first, as `last_accessed_at` slides it on.
    """

    principal: Principal | None
    csrf_token: str
    created_at: datetime
    last_accessed_at: datetime
    expires_at: datetime
    attributes: Mapping[str, object] = field(default_factory=dict)


class SessionRepository(ABC):
    """Keeps the sessions of the browsers, like Spring Session's `SessionRepository`.

    A session is kept by a key that does not reveal its id: the cookie's value never reaches the store. With
    `[database]` the store is the table `snakeboot_session`, so a session outlives a restart and every process sees
    it; without it, the memory of the process.
    """

    @abstractmethod
    def find(self, key: str) -> StoredSession | None:
        """Returns the session kept by `key`, or None."""

    @abstractmethod
    def save(self, key: str, session: StoredSession) -> None:
        """Keeps `session` by `key`, in place of what `key` kept before."""

    @abstractmethod
    def delete(self, key: str) -> None:
        """Forgets the session kept by `key`; nothing happens when there is none."""

    @abstractmethod
    def delete_expired(self, now: datetime) -> None:
        """Forgets every session that expired before `now`."""


class InMemorySessionRepository(SessionRepository):
    """Keeps the sessions in the memory of the process, like a servlet container without Spring Session.

    A restart ends every session, and the processes of `[server] workers` each keep their own: for an application
    without a database, and for a test.
    """

    def __init__(self) -> None:
        self._sessions: dict[str, StoredSession] = {}
        self._lock = threading.Lock()

    @override
    def find(self, key: str) -> StoredSession | None:
        with self._lock:
            return self._sessions.get(key)

    @override
    def save(self, key: str, session: StoredSession) -> None:
        with self._lock:
            self._sessions[key] = session

    @override
    def delete(self, key: str) -> None:
        with self._lock:
            self._sessions.pop(key, None)

    @override
    def delete_expired(self, now: datetime) -> None:
        with self._lock:
            for key in [key for key, session in self._sessions.items() if session.expires_at <= now]:
                del self._sessions[key]

    def clear(self) -> None:
        """Forgets every session, as a test starts afresh."""
        with self._lock:
            self._sessions.clear()
