"""Registers the store of the sign-in sessions with wireup.

`snakeboot.boot` adds this module to the container when the application has `[server.session]`, and the module of the
table too when it has `[database]`, like Spring Boot's auto-configuration of Spring Session.
"""

from typing import Annotated

from wireup import Inject, injectable

from snakeboot.configuration import CONFIGURATION_KEY, Configuration, DatabaseProperties
from snakeboot.lifecycle import ApplicationComponents
from snakeboot.security import InMemorySessionRepository, SessionRepository


@injectable(as_type=SessionRepository)
def session_repository(
    configuration: Annotated[Configuration, Inject(config=CONFIGURATION_KEY)], components: ApplicationComponents
) -> SessionRepository:
    """Provides the sessions in the application's database, or in the memory of the process without one."""
    if DatabaseProperties not in configuration.sections:
        return InMemorySessionRepository()
    # Imported here: without [database] the table, and SQLAlchemy beneath it, stay out of the process.
    from snakeboot.session.session_record import RepositorySessionStore, SessionRecords  # noqa: PLC0415  # reason: as above

    return RepositorySessionStore(components.get(SessionRecords))
