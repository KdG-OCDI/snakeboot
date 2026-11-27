"""The optional keys and tables of `[server]`: an application.toml without them needs no change."""

from datetime import timedelta

import pytest
from pydantic import ValidationError

from snakeboot.configuration import ServerProperties, SessionProperties, load_configuration
from tests.configuration.sample_service.greeting_properties import GreetingProperties

SAMPLE = "tests.configuration.sample_service"


def server_properties() -> ServerProperties:
    return load_configuration(ServerProperties, GreetingProperties, package=SAMPLE).get(ServerProperties)


def test_without_max_upload_size_it_reads_as_none() -> None:
    assert server_properties().max_upload_size is None


@pytest.mark.parametrize(("value", "size"), [("1048576", 1_048_576), ("20MB", 20_000_000), ("20MiB", 20 * 1024 * 1024)])
def test_max_upload_size_is_a_number_of_bytes_or_a_size_with_its_unit(
    monkeypatch: pytest.MonkeyPatch, value: str, size: int
) -> None:
    monkeypatch.setenv("SERVER__MAX_UPLOAD_SIZE", value)

    assert server_properties().max_upload_size == size


def test_a_max_upload_size_that_is_no_size_stops_the_start(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SERVER__MAX_UPLOAD_SIZE", "twenty megabytes")

    with pytest.raises(ValidationError, match="max_upload_size"):
        server_properties()


def test_without_the_new_keys_and_tables_they_read_as_none() -> None:
    server = server_properties()

    assert (server.max_request_size, server.max_upload_parts, server.headers, server.session) == (
        None,
        None,
        None,
        None,
    )


def test_an_empty_session_table_turns_sessions_on_with_spring_s_defaults() -> None:
    session = SessionProperties.model_validate({})

    assert (session.timeout, session.absolute_timeout, session.cookie_name) == (timedelta(minutes=30), None, "SESSION")
    assert (session.secure, session.same_site) == (True, "lax")


def test_a_session_key_comes_from_the_environment_like_any_other(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SERVER__SESSION__TIMEOUT", "P30D")

    session = server_properties().session

    assert session is not None
    assert (session.timeout, session.secure) == (timedelta(days=30), True)


@pytest.mark.parametrize(
    ("table", "problem"),
    [
        ({"same_site": "none", "secure": False}, "needs secure = true"),
        ({"timeout": "PT0S"}, "longer than nothing"),
        ({"cookie_name": "my session"}, "letters, digits"),
        ({"same_site": "loose"}, "same_site"),
    ],
)
def test_a_session_a_browser_would_refuse_stops_the_start(table: dict[str, object], problem: str) -> None:
    with pytest.raises(ValidationError, match=problem):
        SessionProperties.model_validate(table)


def test_a_limit_of_no_parts_stops_the_start(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SERVER__MAX_UPLOAD_PARTS", "0")

    with pytest.raises(ValidationError, match="one part or more"):
        server_properties()
