"""The table of the sign-in sessions, in snakeboot's own terms: an entity, its repository and the store on top of them.

`snakeboot.boot` maps it when the application has both `[server.session]` and `[database]`: then the table is part of
the schema and `make_migration` writes it into the application's migrations, like the table Spring Session's JDBC
repository asks for once its starter is there. An application without sessions needs no such table.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Any, Protocol, override

from snakeboot.data import Column, CrudRepository, Id, Index, entity
from snakeboot.security import Principal, SessionRepository, StoredSession


@entity("snakeboot_session", indexes=(Index("snakeboot_session_expires_at_idx", "expires_at"),))
@dataclass
class SessionRecord:
    """One session of a browser, kept by the SHA-256 of its id (`session_key`), never by the id itself.

    `principal_name` and `principal_roles` say who signed in (no name: nobody yet), `attributes` what travels with the
    session; `expires_at` is when it ends unless a call comes first.
    """

    session_key: Annotated[str, Id(), Column(length=64)]
    principal_name: Annotated[str | None, Column(length=500)]
    principal_roles: list[str]
    attributes: dict[str, Any]
    csrf_token: Annotated[str, Column(length=64)]
    created_at: datetime
    last_accessed_at: datetime
    expires_at: datetime


class SessionRecords(CrudRepository[SessionRecord, str], Protocol):
    """The sessions that have not ended yet, and some that ended and wait to be forgotten."""

    def delete_by_expires_at_less_than_equal(self, now: datetime) -> int:
        """Forgets every session that ended at `now` or before, and returns how many."""
        ...


class RepositorySessionStore(SessionRepository):
    """Keeps the sessions in the table `snakeboot_session`, like Spring Session's `JdbcIndexedSessionRepository`."""

    def __init__(self, records: SessionRecords) -> None:
        self._records = records

    @override
    def find(self, key: str) -> StoredSession | None:
        record = self._records.find_by_id(key)
        return _stored(record) if record is not None else None

    @override
    def save(self, key: str, session: StoredSession) -> None:
        principal = session.principal
        self._records.save(
            SessionRecord(
                session_key=key,
                principal_name=principal.name if principal is not None else None,
                principal_roles=sorted(principal.roles) if principal is not None else [],
                attributes=dict(session.attributes),
                csrf_token=session.csrf_token,
                created_at=session.created_at,
                last_accessed_at=session.last_accessed_at,
                expires_at=session.expires_at,
            )
        )

    @override
    def delete(self, key: str) -> None:
        self._records.delete_by_id(key)

    @override
    def delete_expired(self, now: datetime) -> None:
        self._records.delete_by_expires_at_less_than_equal(now)


def _stored(record: SessionRecord) -> StoredSession:
    name = record.principal_name
    return StoredSession(
        principal=Principal(name, frozenset(record.principal_roles)) if name is not None else None,
        csrf_token=record.csrf_token,
        created_at=record.created_at,
        last_accessed_at=record.last_accessed_at,
        expires_at=record.expires_at,
        attributes=record.attributes,
    )
