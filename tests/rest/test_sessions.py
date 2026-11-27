"""A session, its keeper and a redirect are plain values, in no web framework's terms."""

from datetime import UTC, datetime, timedelta

import pytest

from snakeboot.component_scan import ComponentScan
from snakeboot.rest import (
    CSRF_COOKIE,
    ControllerScan,
    CrossOriginRequestError,
    InvalidCsrfTokenError,
    InvalidRestControllerError,
    PresentedSession,
    Redirect,
    Session,
    SessionKeeper,
    SessionPolicy,
    error_answer,
    refuse_cross_origin,
)
from snakeboot.security import InMemorySessionRepository, Principal

START = datetime(2026, 11, 27, 9, 0, tzinfo=UTC)


class Clock:
    def __init__(self) -> None:
        self.now = START

    def __call__(self) -> datetime:
        return self.now


def signed_in(repository: InMemorySessionRepository, clock: Clock, policy: SessionPolicy) -> tuple[str, str]:
    """Signs bob in through a keeper of a call without a session, and returns the session's id and CSRF token."""
    keeper = SessionKeeper(lambda: repository, policy, PresentedSession(), now=clock)
    keeper.session().sign_in(Principal("bob"))
    cookies = {cookie.name: cookie.value for cookie in keeper.cookies()}
    return cookies["SESSION"], cookies[CSRF_COOKIE]


def keeper_of(
    repository: InMemorySessionRepository, clock: Clock, policy: SessionPolicy, session_id: str
) -> SessionKeeper:
    return SessionKeeper(lambda: repository, policy, PresentedSession(session_id), now=clock)


def test_a_session_a_test_builds_records_its_sign_in() -> None:
    session = Session()

    session.sign_in("bob")
    session.set("account", 42)

    assert (session.principal, session.get("account")) == (Principal("bob"), 42)
    session.sign_out()
    assert (session.principal, session.attributes) == (None, {})


def test_a_session_lasts_its_timeout_after_its_last_call() -> None:
    repository, clock, policy = InMemorySessionRepository(), Clock(), SessionPolicy(timeout=timedelta(minutes=30))
    session_id, _ = signed_in(repository, clock, policy)

    clock.now += timedelta(minutes=29)
    assert keeper_of(repository, clock, policy, session_id).principal() == Principal("bob")
    clock.now += timedelta(minutes=29)
    assert keeper_of(repository, clock, policy, session_id).principal() == Principal("bob"), "the call slid it on"
    clock.now += timedelta(minutes=31)
    assert keeper_of(repository, clock, policy, session_id).principal() is None


def test_a_slid_session_sends_its_cookies_again_with_their_new_age() -> None:
    repository, clock, policy = InMemorySessionRepository(), Clock(), SessionPolicy(timeout=timedelta(days=30))
    session_id, token = signed_in(repository, clock, policy)
    clock.now += timedelta(days=1)

    keeper = SessionKeeper(lambda: repository, policy, PresentedSession(session_id, token), now=clock)
    keeper.principal()

    assert {(cookie.name, cookie.max_age) for cookie in keeper.cookies()} == {
        ("SESSION", 30 * 24 * 3600),
        (CSRF_COOKIE, 30 * 24 * 3600),
    }


def test_a_call_within_a_minute_of_the_last_writes_nothing_and_sets_no_cookie() -> None:
    repository, clock, policy = InMemorySessionRepository(), Clock(), SessionPolicy(timeout=timedelta(days=30))
    session_id, token = signed_in(repository, clock, policy)
    clock.now += timedelta(seconds=30)

    keeper = SessionKeeper(lambda: repository, policy, PresentedSession(session_id, token), now=clock)
    keeper.principal()

    assert keeper.cookies() == []


def test_an_absolute_timeout_ends_an_active_session() -> None:
    policy = SessionPolicy(timeout=timedelta(days=30), absolute_timeout=timedelta(days=90))
    repository, clock = InMemorySessionRepository(), Clock()
    session_id, _ = signed_in(repository, clock, policy)

    for _ in range(89):
        clock.now += timedelta(days=1)
        assert keeper_of(repository, clock, policy, session_id).principal() is not None
    clock.now += timedelta(days=1)

    assert keeper_of(repository, clock, policy, session_id).principal() is None


def test_an_expired_session_is_forgotten_and_so_are_the_others_at_the_next_sign_in() -> None:
    repository, clock, policy = InMemorySessionRepository(), Clock(), SessionPolicy(timeout=timedelta(minutes=30))
    first, _ = signed_in(repository, clock, policy)
    clock.now += timedelta(hours=1)

    signed_in(repository, clock, policy)

    assert keeper_of(repository, clock, policy, first).principal() is None
    assert len(repository._sessions) == 1


def test_the_csrf_token_of_a_session_is_its_own() -> None:
    repository, clock, policy = InMemorySessionRepository(), Clock(), SessionPolicy(timeout=timedelta(minutes=30))
    session_id, token = signed_in(repository, clock, policy)
    keeper = keeper_of(repository, clock, policy, session_id)

    keeper.check_csrf_token(token)
    with pytest.raises(InvalidCsrfTokenError, match="X-XSRF-TOKEN"):
        keeper.check_csrf_token(None)
    with pytest.raises(InvalidCsrfTokenError):
        keeper.check_csrf_token("another")


def test_a_call_without_a_session_needs_no_token() -> None:
    keeper = SessionKeeper(InMemorySessionRepository, SessionPolicy(timedelta(minutes=30)), PresentedSession("gone"))

    keeper.check_csrf_token(None)
    assert keeper.principal() is None


def test_the_errors_of_a_forged_call_have_stable_codes() -> None:
    assert error_answer(InvalidCsrfTokenError("x"))["code"] == "invalid_csrf_token"
    assert error_answer(CrossOriginRequestError("x"))["code"] == "cross_origin_request"


@pytest.mark.parametrize(
    ("origin", "fetch_site", "host"),
    [
        (None, None, "studio.example"),
        ("https://studio.example", "same-origin", "studio.example"),
        ("http://localhost:5173", "same-site", "studio.example"),
    ],
    ids=["no browser", "same origin", "trusted"],
)
def test_a_call_from_the_application_s_own_or_a_trusted_origin_passes(
    origin: str | None, fetch_site: str | None, host: str
) -> None:
    refuse_cross_origin(headers_of(origin, fetch_site, host), ["http://localhost:5173"])


@pytest.mark.parametrize(
    ("origin", "fetch_site"),
    [("https://evil.example", None), (None, "cross-site"), ("null", None), ("https://studio.example.evil", None)],
)
def test_a_call_from_another_origin_is_refused(origin: str | None, fetch_site: str | None) -> None:
    with pytest.raises(CrossOriginRequestError):
        refuse_cross_origin(headers_of(origin, fetch_site, "studio.example"), [])


def headers_of(origin: str | None, fetch_site: str | None, host: str) -> dict[str, str]:
    named = {"origin": origin, "sec-fetch-site": fetch_site, "host": host}
    return {name: value for name, value in named.items() if value is not None}


def test_a_redirect_sends_the_browser_on_with_302_by_default() -> None:
    assert (Redirect("/").status, Redirect("/", status=303).status) == (302, 303)


@pytest.mark.parametrize(("location", "status"), [("", 302), ("/a\r\nSet-Cookie: x=1", 302), ("/", 200)])
def test_a_redirect_that_no_browser_follows_is_refused(location: str, status: int) -> None:
    with pytest.raises(ValueError, match="Redirect"):
        Redirect(location, status=status)


def test_an_endpoint_that_takes_a_session_needs_server_session() -> None:
    scan = ControllerScan(ComponentScan(("tests.fastapi_web.sample_sessions_controllers",), auto_configuration=()))

    with pytest.raises(InvalidRestControllerError, match=r"takes a Session, .* \[server.session\]"):
        scan.find()
    assert [endpoint.signature.session_parameters for endpoint in scan.find(sessions=True).endpoints].count(
        ("session",)
    ) == 4
