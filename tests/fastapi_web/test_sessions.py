"""With `[server.session]`, a browser signs in once and stays signed in through a cookie, guarded against forgery."""

from collections.abc import Iterator

import pytest

from snakeboot.boot.testing import RestClient, TestApplication
from snakeboot.rest import CSRF_COOKIE, CSRF_HEADER
from snakeboot.testing import signed_in_as
from tests.fastapi_web.sample_sessions.studio_sessions import SessionStudioApplication
from tests.fastapi_web.sample_sessions_in_a_database.database_studio import DatabaseSessionStudioApplication

ORIGIN = "https://studio.example"


@pytest.fixture(params=[SessionStudioApplication, DatabaseSessionStudioApplication], ids=["in memory", "in a database"])
def studio(request: pytest.FixtureRequest) -> Iterator[TestApplication]:
    with TestApplication.start(request.param) as started:
        yield started


@pytest.fixture
def client(studio: TestApplication) -> RestClient:
    return studio.client()


def sign_in(client: RestClient, name: str = "bob") -> None:
    """Signs in as a page of the studio does: with the CSRF token of the session it began before, when it has one."""
    token = {CSRF_HEADER: client.cookies[CSRF_COOKIE]} if CSRF_COOKIE in client.cookies else {}
    response = client.post(
        "/api/session/sign-in", json={"name": name, "password": "secret"}, headers={"Origin": ORIGIN, **token}
    )
    assert response.status_code == 204


def csrf(client: RestClient) -> dict[str, str]:
    return {CSRF_HEADER: client.cookies[CSRF_COOKIE], "Origin": ORIGIN}


def test_a_signed_in_browser_is_its_principal_on_every_later_call(client: RestClient) -> None:
    sign_in(client, "ann")

    assert client.get("/api/session/me").json() == {"name": "ann", "roles": ["admin"]}
    assert client.get("/api/session/admin").json() == {"admin": True}


def test_the_session_cookie_is_out_of_the_script_s_reach_and_the_token_s_cookie_is_not(client: RestClient) -> None:
    response = client.post("/api/session/sign-in", json={"name": "bob", "password": "secret"})

    session_cookie, token_cookie = response.headers.get_list("set-cookie")
    assert session_cookie.startswith("SESSION=")
    assert "; HttpOnly" in session_cookie
    assert "; Secure" in session_cookie
    assert "SameSite=Lax" in session_cookie
    assert "Max-Age=2592000" in session_cookie, "thirty days, the timeout of [server.session]"
    assert token_cookie.startswith(f"{CSRF_COOKIE}=")
    assert "HttpOnly" not in token_cookie


def test_without_a_session_a_call_is_unauthorized(client: RestClient) -> None:
    assert client.get("/api/session/me").status_code == 401


def test_a_caller_without_the_role_is_forbidden(client: RestClient) -> None:
    sign_in(client, "bob")

    assert client.get("/api/session/admin").status_code == 403


def test_an_unsafe_call_without_the_csrf_token_is_refused(client: RestClient) -> None:
    sign_in(client)

    response = client.post("/api/session/notes", json={"text": "hi"}, headers={"Origin": ORIGIN})

    assert (response.status_code, response.json()["code"]) == (403, "invalid_csrf_token")


def test_an_unsafe_call_with_the_csrf_token_of_its_session_is_taken(client: RestClient) -> None:
    sign_in(client)

    response = client.post("/api/session/notes", json={"text": "hi"}, headers=csrf(client))

    assert (response.status_code, response.json()) == (201, {"by": "bob", "text": "hi"})


def test_another_token_is_refused_too(client: RestClient) -> None:
    sign_in(client)

    response = client.post("/api/session/notes", json={"text": "hi"}, headers={CSRF_HEADER: "guess", "Origin": ORIGIN})

    assert response.status_code == 403


@pytest.mark.parametrize(
    "headers", [{"Origin": "https://evil.example"}, {"Sec-Fetch-Site": "cross-site"}, {"Origin": "null"}]
)
def test_an_unsafe_call_from_a_page_of_another_origin_is_refused(client: RestClient, headers: dict[str, str]) -> None:
    sign_in(client)

    response = client.post("/api/session/notes", json={"text": "hi"}, headers={**csrf(client), **headers})

    assert (response.status_code, response.json()["code"]) == (403, "cross_origin_request")


def test_a_sign_in_from_a_page_of_another_origin_is_refused(client: RestClient) -> None:
    response = client.post(
        "/api/session/sign-in", json={"name": "bob", "password": "secret"}, headers={"Origin": "https://evil.example"}
    )

    assert response.status_code == 403
    assert "set-cookie" not in response.headers


def test_a_sign_in_in_a_session_that_began_before_needs_its_csrf_token(client: RestClient) -> None:
    client.get("/api/session/state")

    response = client.post("/api/session/sign-in", json={"name": "bob", "password": "secret"})

    assert (response.status_code, response.json()["code"]) == (403, "invalid_csrf_token")


def test_signing_in_gives_the_browser_a_new_session_id(client: RestClient) -> None:
    client.get("/api/session/state")
    anonymous = client.cookies["SESSION"]

    sign_in(client)

    assert client.cookies["SESSION"] != anonymous
    assert client.get("/api/session/state").json() == {"state": "s-42", "signed_in": True}, "the attributes stay"


def test_signing_out_ends_the_session_and_its_cookies(client: RestClient) -> None:
    sign_in(client)

    response = client.post("/api/session/sign-out", headers=csrf(client))

    assert response.status_code == 204
    assert all("Max-Age=0" in cookie for cookie in response.headers.get_list("set-cookie"))
    assert client.get("/api/session/me").status_code == 401


def test_a_stolen_cookie_of_an_ended_session_signs_nobody_in(client: RestClient) -> None:
    sign_in(client)
    stolen = client.cookies["SESSION"]
    client.post("/api/session/sign-out", headers=csrf(client))
    client.cookies.set("SESSION", stolen)

    assert client.get("/api/session/me").status_code == 401


def test_a_link_signs_in_and_sends_the_browser_on(client: RestClient) -> None:
    response = client.get("/api/session/link?token=link-carol", follow_redirects=False)

    assert (response.status_code, response.headers["Location"]) == (303, "/campaigns")
    assert client.get("/api/session/me").json()["name"] == "carol"


def test_a_session_holds_attributes_before_anybody_signs_in(client: RestClient) -> None:
    assert client.get("/api/session/state").json() == {"state": "s-42", "signed_in": False}
    assert client.get("/api/session/state").json() == {"state": "s-42", "signed_in": False}


def test_the_tokens_of_signed_in_as_work_on_an_api_with_sessions_alone(client: RestClient) -> None:
    response = client.post("/api/session/notes", json={"text": "hi"}, headers=signed_in_as("dave"))

    assert (response.status_code, response.json()["by"]) == (201, "dave")


def test_the_openapi_document_names_the_session_cookie(client: RestClient) -> None:
    schemes = client.get("/api/openapi.json").json()["components"]["securitySchemes"]

    assert schemes["SessionCookie"] == {"type": "apiKey", "in": "cookie", "name": "SESSION"}


def test_the_database_keeps_a_session_by_a_hash_of_its_id() -> None:
    from snakeboot.session.session_record import SessionRecords  # noqa: PLC0415  # reason: only with [database]

    with TestApplication.start(DatabaseSessionStudioApplication) as studio:
        client = studio.client()
        sign_in(client)

        [record] = studio.get(SessionRecords).find_all()
        assert record.session_key != client.cookies["SESSION"]
        assert (record.principal_name, record.attributes) == ("bob", {})
