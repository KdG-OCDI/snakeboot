"""Entities in schemas of their own, like JPA's `@Table(schema = ...)`: one bounded context per schema of one database.

On SQLite, which has no schemas, every table is in the one database. The tests on PostgreSQL run in a container and
are skipped without a running Docker.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Protocol
from uuid import UUID, uuid4

import pytest
from sqlalchemy import inspect, text

from snakeboot.data import (
    REPOSITORY_ATTRIBUTE,
    Column,
    CrudRepository,
    DataIntegrityViolationError,
    ForeignKey,
    Id,
    Index,
    InvalidEntityError,
    description_of,
    entity,
)
from snakeboot.sqlalchemy_data import Database
from snakeboot.sqlalchemy_data.entity_mapping import EntityMapping
from snakeboot.sqlalchemy_data.migration_generator import MigrationGenerator
from snakeboot.sqlalchemy_data.schema_migrations import (
    BASELINE_CHECKSUM,
    HISTORY_TABLE,
    SchemaMigrations,
    migrations_in,
)
from snakeboot.sqlalchemy_data.sqlalchemy_repository_operations import SqlAlchemyRepositoryOperations
from snakeboot.sqlalchemy_data.testing import in_memory_database, postgresql_database
from snakeboot.testing import PostgreSQLContainer
from tests.containers import docker_runs

POSTGRESQL = PostgreSQLContainer()

needs_docker = pytest.mark.skipif(not docker_runs(), reason="a PostgreSQL in a container needs a running Docker")


@entity("schemas_league")
@dataclass
class LeagueRecord:
    league_id: Annotated[UUID, Id()]
    name: Annotated[str, Column(length=100)]


@entity("player", schema="arena", indexes=(Index("arena_player_league_idx", "league_id"),))
@dataclass
class PlayerRecord:
    player_id: Annotated[UUID, Id()]
    league_id: Annotated[UUID, ForeignKey("schemas_league.league_id")]
    name: Annotated[str, Column(length=100)]


@entity("replay", schema="chronicle")
@dataclass
class ReplayRecord:
    replay_id: Annotated[UUID, Id()]
    player_id: Annotated[UUID, ForeignKey("arena.player.player_id", on_delete="cascade")]
    moves: int


ENTITIES = (LeagueRecord, PlayerRecord, ReplayRecord)


class Players(CrudRepository[PlayerRecord, UUID], Protocol):
    def find_by_name(self, name: str) -> list[PlayerRecord]: ...


class Replays(CrudRepository[ReplayRecord, UUID], Protocol): ...


class Leagues(CrudRepository[LeagueRecord, UUID], Protocol): ...


@dataclass
class Repositories:
    leagues: Leagues
    players: Players
    replays: Replays


def repositories_on(database: Database) -> Repositories:
    operations = SqlAlchemyRepositoryOperations(database, EntityMapping.of(ENTITIES))
    return Repositories(
        getattr(Leagues, REPOSITORY_ATTRIBUTE)(operations),
        getattr(Players, REPOSITORY_ATTRIBUTE)(operations),
        getattr(Replays, REPOSITORY_ATTRIBUTE)(operations),
    )


def a_player_with_a_replay(repositories: Repositories) -> tuple[PlayerRecord, ReplayRecord]:
    league = repositories.leagues.save(LeagueRecord(uuid4(), "Premier"))
    player = repositories.players.save(PlayerRecord(uuid4(), league.league_id, "Ada"))
    replay = repositories.replays.save(ReplayRecord(uuid4(), player.player_id, 9))
    return player, replay


# What @entity declares


def test_the_schema_qualifies_the_table() -> None:
    assert (description_of(PlayerRecord).schema, description_of(PlayerRecord).qualified_table) == (
        "arena",
        "arena.player",
    )
    assert (description_of(LeagueRecord).schema, description_of(LeagueRecord).qualified_table) == (
        None,
        "schemas_league",
    )


def test_the_tables_of_the_mapping_are_in_their_schemas() -> None:
    mapping = EntityMapping.of(ENTITIES)

    assert [table.key for table in mapping.tables] == ["arena.player", "chronicle.replay", "schemas_league"]
    assert mapping.schemas == ["arena", "chronicle"]


def test_an_application_without_schemas_has_none() -> None:
    assert EntityMapping.of([LeagueRecord]).schemas == []
    assert EntityMapping.of([]).schemas == []


@pytest.mark.parametrize("schema", ["", "arena.games"])
def test_a_schema_is_one_name(schema: str) -> None:
    with pytest.raises(InvalidEntityError, match="a schema is one name"):

        @entity("schemas_wrong", schema=schema)
        @dataclass
        class WrongRecord:
            wrong_id: Annotated[UUID, Id()]


@pytest.mark.parametrize("target", ["player", "a.b.c.d", "arena..player_id", ".player.player_id"])
def test_a_foreign_key_names_a_column_with_or_without_its_schema(target: str) -> None:
    with pytest.raises(InvalidEntityError, match="names no column"):
        ForeignKey(target)


def test_a_foreign_key_without_the_schema_of_its_table_says_how_to_name_it() -> None:
    @entity("schemas_badge")
    @dataclass
    class BadgeRecord:
        badge_id: Annotated[UUID, Id()]
        player_id: Annotated[UUID, ForeignKey("player.player_id")]

    with pytest.raises(InvalidEntityError, match=r"A table in a schema is named with it: arena\.player\.player_id"):
        EntityMapping.of([*ENTITIES, BadgeRecord])


def test_the_same_table_in_two_schemas_is_two_tables_but_not_on_sqlite() -> None:
    @entity("scoreboard", schema="arena")
    @dataclass
    class ArenaScoreboard:
        scoreboard_id: Annotated[UUID, Id()]

    @entity("scoreboard", schema="chronicle")
    @dataclass
    class ChronicleScoreboard:
        scoreboard_id: Annotated[UUID, Id()]

    mapping = EntityMapping.of([ArenaScoreboard, ChronicleScoreboard])

    assert [table.key for table in mapping.tables] == ["arena.scoreboard", "chronicle.scoreboard"]
    with pytest.raises(InvalidEntityError, match="'scoreboard' in arena and in chronicle; SQLite has no schemas"):
        in_memory_database([ArenaScoreboard, ChronicleScoreboard])


# On SQLite: every schema is the one database


@pytest.fixture
def on_sqlite() -> Iterator[Database]:
    database = in_memory_database(ENTITIES)
    yield database
    database.close()


def test_on_sqlite_the_tables_of_every_schema_are_in_the_one_database(on_sqlite: Database) -> None:
    assert set(inspect(on_sqlite.engine).get_table_names()) >= {"schemas_league", "player", "replay"}


def test_on_sqlite_repositories_save_and_find_in_schemas(on_sqlite: Database) -> None:
    repositories = repositories_on(on_sqlite)
    player, replay = a_player_with_a_replay(repositories)

    assert [found.player_id for found in repositories.players.find_by_name("Ada")] == [player.player_id]
    assert repositories.replays.find_by_id(replay.replay_id) == replay


def test_on_sqlite_a_foreign_key_across_schemas_holds(on_sqlite: Database) -> None:
    repositories = repositories_on(on_sqlite)
    player, replay = a_player_with_a_replay(repositories)

    repositories.players.delete(player)

    assert repositories.replays.find_by_id(replay.replay_id) is None  # on_delete="cascade", across schemas
    with pytest.raises(DataIntegrityViolationError):
        repositories.replays.save(ReplayRecord(uuid4(), uuid4(), 1))


def test_on_sqlite_migrations_name_the_tables_without_a_schema(tmp_path: Path) -> None:
    empty = in_memory_database([], migrations=())
    try:
        generator = MigrationGenerator(empty, EntityMapping.of(ENTITIES), SchemaMigrations(empty, []))
        sql = generator.changes()
    finally:
        empty.close()
    (tmp_path / "V1__create_the_contexts.sql").write_text(sql, encoding="utf-8")

    migrated = in_memory_database(ENTITIES, migrations=migrations_in([tmp_path]))  # compared with the entities

    assert "CREATE TABLE player" in sql
    assert "REFERENCES player (player_id)" in sql
    assert "SCHEMA" not in sql
    assert "arena." not in sql
    repositories_on(migrated).leagues.save(LeagueRecord(uuid4(), "Premier"))
    migrated.close()


# On PostgreSQL: a schema per context


@pytest.fixture
def on_postgresql() -> Iterator[Database]:
    """A database of its own on the container's PostgreSQL, without the history table of its template."""
    database = postgresql_database(POSTGRESQL.image, [])
    with database.engine.begin() as connection:
        connection.exec_driver_sql(f"DROP TABLE {HISTORY_TABLE}")
    yield database
    database.close()


def generator_for(database: Database, location: Path) -> MigrationGenerator:
    mapping = EntityMapping.of(ENTITIES)
    return MigrationGenerator(database, mapping, SchemaMigrations(database, migrations_in([location])))


@needs_docker
def test_make_migration_creates_a_new_schema_before_its_tables(on_postgresql: Database, tmp_path: Path) -> None:
    sql = generator_for(on_postgresql, tmp_path).changes()

    statements = [statement for statement in sql.splitlines() if statement]
    assert statements[:2] == ["CREATE SCHEMA IF NOT EXISTS arena;", "CREATE SCHEMA IF NOT EXISTS chronicle;"]
    assert "CREATE TABLE arena.player (" in sql
    assert "CREATE TABLE chronicle.replay (" in sql
    assert "CREATE TABLE schemas_league (" in sql
    assert "REFERENCES arena.player (player_id) ON DELETE CASCADE" in sql
    assert "REFERENCES schemas_league (league_id)" in sql
    assert "CREATE INDEX arena_player_league_idx ON arena.player (league_id);" in sql


@needs_docker
def test_on_postgresql_the_schemas_fit_the_entities_after_migrate(on_postgresql: Database, tmp_path: Path) -> None:
    generator = generator_for(on_postgresql, tmp_path)
    generator.write("create the contexts", generator.changes(), into=tmp_path)

    SchemaMigrations(on_postgresql, migrations_in([tmp_path]), schemas=["arena", "chronicle"]).migrate()

    assert generator_for(on_postgresql, tmp_path).changes() == ""
    with on_postgresql.engine.connect() as connection:
        assert inspect(connection).get_table_names(schema="arena") == ["player"]
        assert HISTORY_TABLE in inspect(connection).get_table_names()  # the history stays in the default schema


@needs_docker
def test_on_postgresql_repositories_and_foreign_keys_work_across_schemas(
    on_postgresql: Database, tmp_path: Path
) -> None:
    generator = generator_for(on_postgresql, tmp_path)
    generator.write("create the contexts", generator.changes(), into=tmp_path)
    SchemaMigrations(on_postgresql, migrations_in([tmp_path])).migrate()
    repositories = repositories_on(on_postgresql)
    player, replay = a_player_with_a_replay(repositories)

    assert [found.player_id for found in repositories.players.find_by_name("Ada")] == [player.player_id]
    repositories.players.delete(player)
    assert repositories.replays.find_by_id(replay.replay_id) is None
    with pytest.raises(DataIntegrityViolationError):
        repositories.replays.save(ReplayRecord(uuid4(), uuid4(), 1))


@needs_docker
def test_make_migration_compares_no_other_schema(on_postgresql: Database, tmp_path: Path) -> None:
    generator = generator_for(on_postgresql, tmp_path)
    generator.write("create the contexts", generator.changes(), into=tmp_path)
    SchemaMigrations(on_postgresql, migrations_in([tmp_path])).migrate()
    with on_postgresql.engine.begin() as connection:
        connection.exec_driver_sql("CREATE SCHEMA elsewhere")
        connection.exec_driver_sql("CREATE TABLE elsewhere.player (other_id INTEGER PRIMARY KEY)")
        connection.exec_driver_sql("CREATE TABLE arena.not_an_entity (id INTEGER PRIMARY KEY)")

    assert generator_for(on_postgresql, tmp_path).changes() == ""


@needs_docker
def test_tables_only_in_a_schema_of_the_entities_ask_for_a_baseline(on_postgresql: Database, tmp_path: Path) -> None:
    generator = generator_for(on_postgresql, tmp_path)
    sql = generator.changes()
    with on_postgresql.engine.begin() as connection:
        connection.exec_driver_sql("CREATE SCHEMA arena")
        connection.exec_driver_sql("CREATE TABLE arena.player (player_id UUID PRIMARY KEY)")
    (tmp_path / "V1__create_the_contexts.sql").write_text(sql, encoding="utf-8")
    schema = SchemaMigrations(
        on_postgresql, migrations_in([tmp_path]), baseline_version="1", schemas=["arena", "chronicle"]
    )

    result = schema.migrate()

    assert ([m.label for m in result.baselined], result.applied) == (["1"], ())
    with on_postgresql.engine.connect() as connection:
        history = connection.execute(text(f"SELECT version, checksum FROM {HISTORY_TABLE}")).all()
    assert [tuple(row) for row in history] == [("1", BASELINE_CHECKSUM)]


@needs_docker
def test_the_database_of_a_test_is_built_in_the_schemas(tmp_path: Path) -> None:
    on_postgresql = postgresql_database(POSTGRESQL.image, [])
    try:
        sql = generator_for(on_postgresql, tmp_path).changes()
    finally:
        on_postgresql.close()
    (tmp_path / "V1__create_the_contexts.sql").write_text(sql, encoding="utf-8")

    database = postgresql_database(POSTGRESQL.image, ENTITIES, migrations=migrations_in([tmp_path]))  # compared
    try:
        repositories = repositories_on(database)
        a_player_with_a_replay(repositories)
        database.restore()  # type: ignore[attr-defined]  # the copy of a test empties its schemas too

        assert repositories.players.find_by_name("Ada") == []
    finally:
        database.close()
