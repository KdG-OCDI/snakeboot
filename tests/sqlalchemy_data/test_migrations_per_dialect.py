"""A migrations directory holds what every database runs, and per database what only it runs, like Flyway's {vendor}."""

import os
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect

from snakeboot.boot.testing import TestApplication
from snakeboot.sqlalchemy_data import Database
from snakeboot.sqlalchemy_data.entity_mapping import EntityMapping
from snakeboot.sqlalchemy_data.migration_generator import MigrationGenerator
from snakeboot.sqlalchemy_data.schema_migrations import (
    InvalidMigrationError,
    SchemaMigrations,
    migration_locations,
    migrations_in,
    refuse_dialects_apart,
)
from snakeboot.sqlalchemy_data.sqlite import sqlite_file_engine
from tests.sqlalchemy_data.sample_editions.campaigns.campaigns import CampaignRecord, CampaignRecords
from tests.sqlalchemy_data.sample_editions.editions_application import EditionsApplication

POSTGRESQL_URL = os.environ.get("SNAKEBOOT_TEST_POSTGRESQL_URL", "")


def write(location: Path, name: str, sql: str = "") -> None:
    location.mkdir(parents=True, exist_ok=True)
    (location / name).write_text(sql, encoding="utf-8")


def labels(location: Path, dialect: str | None) -> list[str]:
    return [migration.path.relative_to(location).as_posix() for migration in migrations_in([location], dialect)]


def test_a_database_runs_the_shared_migrations_and_those_of_its_own_directory(tmp_path: Path) -> None:
    write(tmp_path, "V1__create_campaign.sql")
    write(tmp_path / "postgresql", "V2__add_a_column.sql")
    write(tmp_path / "sqlite", "V2__add_a_column.sql")
    write(tmp_path, "V3__add_an_index.sql")

    assert labels(tmp_path, "postgresql") == [
        "V1__create_campaign.sql",
        "postgresql/V2__add_a_column.sql",
        "V3__add_an_index.sql",
    ]
    assert labels(tmp_path, "sqlite") == [
        "V1__create_campaign.sql",
        "sqlite/V2__add_a_column.sql",
        "V3__add_an_index.sql",
    ]
    assert labels(tmp_path, None) == ["V1__create_campaign.sql", "V3__add_an_index.sql"]


def test_a_version_written_for_every_database_and_for_one_stops_the_start(tmp_path: Path) -> None:
    write(tmp_path, "V2__add_a_column.sql")
    write(tmp_path / "sqlite", "V2__add_a_column.sql")

    with pytest.raises(InvalidMigrationError, match="Two migrations have version 2"):
        migrations_in([tmp_path], "sqlite")


def test_the_databases_reach_the_same_versions(tmp_path: Path) -> None:
    write(tmp_path / "postgresql", "V2__add_a_column.sql")
    write(tmp_path / "sqlite", "V2__add_a_column.sql")
    write(tmp_path / "postgresql", "V3__add_an_index.sql")

    with pytest.raises(InvalidMigrationError, match="3 is written for one of them only"):
        refuse_dialects_apart([tmp_path])


def test_one_database_s_directory_alone_is_no_disagreement(tmp_path: Path) -> None:
    write(tmp_path, "V1__create_campaign.sql")
    write(tmp_path / "postgresql", "V2__add_a_partial_index.sql")

    refuse_dialects_apart([tmp_path])


def test_a_test_of_the_application_runs_sqlite_s_migrations_and_checks_them_against_the_entities() -> None:
    with TestApplication.start(EditionsApplication) as application:
        records = application.get(CampaignRecords)
        records.save(CampaignRecord("penta", "Penta", datetime(2026, 11, 27, tzinfo=UTC)))

        assert records.find_by_id("penta") == CampaignRecord("penta", "Penta", datetime(2026, 11, 27, tzinfo=UTC))


def test_migrate_runs_a_file_of_the_desktop_edition_with_sqlite_s_migrations(tmp_path: Path) -> None:
    database = Database(sqlite_file_engine(str(tmp_path / "campaigns.sqlite3")))
    try:
        locations = migration_locations([CampaignRecord])
        result = SchemaMigrations(database, migrations_in(locations, "sqlite")).migrate()

        assert [migration.path.parent.name for migration in result.applied] == ["migrations", "sqlite"]
        columns = {column["name"] for column in inspect(database.engine).get_columns("campaign")}
        assert columns == {"campaign_id", "name", "measured_at"}
    finally:
        database.close()


def test_make_migration_writes_into_the_directory_of_its_database(tmp_path: Path) -> None:
    write(tmp_path, "V1__create_campaign.sql", "CREATE TABLE campaign (campaign_id VARCHAR(36) PRIMARY KEY);")
    write(tmp_path / "sqlite", "V2__nothing.sql", "SELECT 1;")
    write(tmp_path / "postgresql", "V2__nothing.sql", "SELECT 1;")
    database = Database(create_engine("sqlite://"))
    try:
        migrations = SchemaMigrations(database, migrations_in([tmp_path], "sqlite"))
        generator = MigrationGenerator(database, EntityMapping.of([CampaignRecord]), migrations)

        path = generator.write("add a name", "ALTER TABLE campaign ADD COLUMN name VARCHAR(200);", into=tmp_path)

        assert path == tmp_path / "sqlite" / "V3__add_a_name.sql"
        assert generator.write_for_sqlite("add a name", into=tmp_path) is None, "the database is SQLite already"
    finally:
        database.close()


@pytest.mark.skipif(not POSTGRESQL_URL, reason="SNAKEBOOT_TEST_POSTGRESQL_URL names no PostgreSQL")
def test_make_migration_on_postgresql_writes_sqlite_s_version_too(tmp_path: Path) -> None:
    write(tmp_path, "V1__create_campaign.sql", "CREATE TABLE campaign (campaign_id VARCHAR(36) PRIMARY KEY);")
    (tmp_path / "postgresql").mkdir()
    (tmp_path / "sqlite").mkdir()
    database = Database(create_engine(POSTGRESQL_URL))
    try:
        with database.engine.begin() as connection:
            connection.exec_driver_sql("DROP TABLE IF EXISTS campaign, snakeboot_schema_history")
        migrations = SchemaMigrations(database, migrations_in([tmp_path], "postgresql"))
        migrations.migrate()
        generator = MigrationGenerator(database, EntityMapping.of([CampaignRecord]), migrations)

        written = generator.write("add a name", generator.changes(), into=tmp_path)
        for_sqlite = generator.write_for_sqlite("add a name", into=tmp_path)

        assert written == tmp_path / "postgresql" / "V2__add_a_name.sql"
        assert for_sqlite == tmp_path / "sqlite" / "V2__add_a_name.sql"
        assert "measured_at" in for_sqlite.read_text(encoding="utf-8")
    finally:
        with database.engine.begin() as connection:
            connection.exec_driver_sql("DROP TABLE IF EXISTS campaign, snakeboot_schema_history")
        database.close()
