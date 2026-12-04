import io
import re
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any, Final

from alembic.autogenerate import produce_migrations
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.operations.ops import AlterColumnOp, ExecuteSQLOp, MigrateOperation, ModifyTableOps
from sqlalchemy import MetaData, create_engine, inspect
from sqlalchemy.pool import StaticPool

from snakeboot.sqlalchemy_data.database import Database
from snakeboot.sqlalchemy_data.entity_mapping import EntityMapping
from snakeboot.sqlalchemy_data.schema_migrations import (
    DIALECTS,
    HISTORY_TABLE,
    MIGRATION_FILE,
    InvalidMigrationError,
    SchemaMigrations,
    migration_locations,
    migrations_in,
)
from snakeboot.sqlalchemy_data.sqlite import open_transactions_with_sqlalchemy

SQLITE: Final = "sqlite"

_DESCRIPTION: Final = re.compile(r"[^a-z0-9]+")

_CONSTRAINTS: Final = frozenset({"unique_constraint", "foreign_key_constraint"})

type _ObjectFilter = Callable[[Any, str | None, str, bool, Any], bool]
"""Alembic's include_object hook: whether autogenerate compares an object, given its kind and where it was found."""


class MigrationGenerator:
    """Writes the SQL that brings the database's schema to the entities, as the next migration.

    Alembic compares the tables of the entities with the database, which must have run every migration, and the
    difference is written as plain SQL in the database's dialect: the migration stays readable, and stays valid when
    the persistence framework changes. A table the entities do not know is never dropped.

    On PostgreSQL the default schema is compared, and the schemas the entities name (`@entity(..., schema=...)`), no
    other: a schema that does not exist yet gets its `CREATE SCHEMA IF NOT EXISTS` before its tables. On SQLite, which
    has no schemas, the tables are compared without theirs.
    """

    def __init__(self, database: Database, mapping: EntityMapping, migrations: SchemaMigrations) -> None:
        self._database = database
        self._mapping = mapping
        self._migrations = migrations

    def changes(self) -> str:
        """Returns the SQL statements the schema lacks, or an empty text when it fits the entities.

        Alembic compares a foreign key by its columns, its target, `ON DELETE` and whether it is deferred, not by its
        name, and a partial index without its condition: a schema that differs only there fits.
        """
        return _sql_of(self._operations(_known, compare_types=True), self._database.engine.dialect.name)

    def changes_sqlite_shows(self) -> str:
        """Returns, in PostgreSQL's SQL, the tables, columns, NOT NULLs and indexes the schema lacks, or an empty text.

        For a schema on SQLite that migrations written for PostgreSQL built, as in the database in memory of a test.
        SQLite keeps whatever type name a migration declares, records no NOT NULL that a primary key implies, and shows
        not every unique constraint or foreign key: the types and the constraints are left to `changes()` on PostgreSQL.
        """
        keys = {(table.name, column.name) for table in self._mapping.tables for column in table.primary_key}
        operations = self._operations(_known_without_constraints, compare_types=False)
        return _sql_of([operation for operation in operations if not _key_made_not_null(operation, keys)], "postgresql")

    def write(self, description: str, sql: str, into: Path | None = None) -> Path:
        """Writes `sql` as the migration after the last one, in `into` or the one migrations directory there is.

        A migrations directory that holds a directory of a database (`postgresql/`, `sqlite/`) gets the migration in
        the directory of this database, as its SQL is this database's own.
        """
        location = into or self._only_location()
        if any((location / dialect).is_dir() for dialect in DIALECTS):
            location /= self._database.engine.dialect.name
        location.mkdir(parents=True, exist_ok=True)
        version = max((migration.version[0] for migration in self._migrations.migrations), default=0) + 1
        path = location / f"V{version}__{_DESCRIPTION.sub('_', description.lower()).strip('_')}.sql"
        if MIGRATION_FILE.fullmatch(path.name) is None:
            raise InvalidMigrationError(f"{description!r} gives no migration name: describe it in words.")
        path.write_text(sql, encoding="utf-8", newline="\n")
        return path

    def write_for_sqlite(self, description: str, into: Path | None = None) -> Path | None:
        """Writes the same change in SQLite's SQL into `sqlite/` too, when the migrations directory has one and the
        database is another; returns the path, or None when there is nothing to write.

        SQLite needs no server: a database in memory runs SQLite's migrations, and Alembic compares it with the
        entities. A change SQLite cannot make in place (another type of a column, say) needs a hand.
        """
        location = into or self._only_location()
        if self._database.engine.dialect.name == SQLITE or not (location / SQLITE).is_dir():
            return None
        engine = create_engine("sqlite://", poolclass=StaticPool)
        open_transactions_with_sqlalchemy(engine, begin="BEGIN")
        memory = Database(engine)
        try:
            migrations = SchemaMigrations(
                memory, migrations_in(migration_locations(self._mapping.entity_types), SQLITE)
            )
            migrations.migrate()
            on_sqlite = MigrationGenerator(memory, self._mapping, migrations)
            sql = on_sqlite.changes()
            return on_sqlite.write(description, sql, into) if sql else None
        finally:
            memory.close()

    def _operations(self, include: _ObjectFilter, *, compare_types: bool) -> list[MigrateOperation]:
        if pending := self._migrations.pending():
            names = ", ".join(migration.path.name for migration in pending)
            raise InvalidMigrationError(f"The database has not run {names}: run migrate before make_migration.")
        target = self._target()
        schemas = set(self._mapping.schemas) if self._database.engine.dialect.name != SQLITE else set()
        with self._database.engine.connect() as connection:
            options = {"compare_type": compare_types, "include_object": include, "target_metadata": target}
            if schemas:
                options |= {"include_schemas": True, "include_name": _only_schemas_of(schemas)}
            comparing = MigrationContext.configure(connection, opts=options)
            operations = produce_migrations(comparing, target).upgrade_ops
            changes = list(_flattened(operations.ops if operations else []))
            missing = sorted(schemas - set(inspect(connection).get_schema_names()))
            quote = connection.dialect.identifier_preparer.quote_schema
        creations: list[MigrateOperation] = [
            ExecuteSQLOp(f"CREATE SCHEMA IF NOT EXISTS {quote(schema)}") for schema in missing
        ]
        return [*creations, *changes]

    def _target(self) -> MetaData:
        if self._database.engine.dialect.name == SQLITE:
            return self._mapping.without_schemas()
        target = MetaData()
        for table in self._mapping.tables:
            table.to_metadata(target)
        return target

    def _only_location(self) -> Path:
        locations = migration_locations(self._mapping.entity_types)
        if len(locations) != 1:
            raise InvalidMigrationError(
                f"The entities live in {len(locations)} packages: say which one's migrations directory to write in "
                "with --into."
            )
        return locations[0]


def _only_schemas_of(schemas: set[str]) -> Callable[[str | None, str, dict[str, Any]], bool]:
    # Alembic's include_name hook: the default schema (None) and the entities' schemas, never another one's tables.
    def include(name: str | None, type_: str, _parent_names: dict[str, Any]) -> bool:
        return type_ != "schema" or name is None or name in schemas

    return include


def _known(  # noqa: PLR0917  # reason: Alembic calls its include_object hook with five positional arguments
    _object: Any,
    name: str | None,
    type_: str,
    reflected: bool,  # noqa: FBT001  # reason: as Alembic passes it
    compare_to: Any,
) -> bool:
    # The history table, and any table the entities do not declare, stay as they are.
    return not (type_ == "table" and (name == HISTORY_TABLE or (reflected and compare_to is None)))


def _known_without_constraints(  # noqa: PLR0917  # reason: Alembic calls its include_object hook with five positional arguments
    object_: Any,
    name: str | None,
    type_: str,
    reflected: bool,  # noqa: FBT001  # reason: as Alembic passes it
    compare_to: Any,
) -> bool:
    # SQLite's reflection misses a UNIQUE written next to a column's type, and has no name for a foreign key that the
    # migration left unnamed: the constraints are compared on PostgreSQL.
    return type_ not in _CONSTRAINTS and _known(object_, name, type_, reflected, compare_to)


def _key_made_not_null(operation: MigrateOperation, keys: set[tuple[str, str]]) -> bool:
    # PostgreSQL makes every column of a primary key NOT NULL; SQLite records only the NOT NULL a migration writes.
    return (
        isinstance(operation, AlterColumnOp)
        and operation.modify_nullable is False
        and (operation.table_name, operation.column_name) in keys
    )


def _flattened(operations: list[MigrateOperation]) -> Iterator[MigrateOperation]:
    for operation in operations:
        if isinstance(operation, ModifyTableOps):
            yield from _flattened(operation.ops)
        else:
            yield operation


def _sql_of(operations: list[MigrateOperation], dialect_name: str) -> str:
    buffer = io.StringIO()
    rendering = MigrationContext.configure(
        dialect_name=dialect_name, opts={"as_sql": True, "output_buffer": buffer, "literal_binds": True}
    )
    writer = Operations(rendering)
    for operation in operations:
        writer.invoke(operation)
    # Alembic ends some lines with a space; a hook that trims it would change the checksum of a migration that ran.
    lines = (line.rstrip() for line in buffer.getvalue().strip().splitlines())
    return "\n".join(lines) + "\n" if operations else ""
