"""The files of `static/` in the application package answer where no route does, with the index page of a frontend."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from snakeboot.configuration import ServerProperties
from snakeboot.fastapi_web import rest_api
from tests.fastapi_web.sample_frontend.frontend_application import FrontendApplication


def server(**keys: Any) -> ServerProperties:
    """`[server]` as an application.toml writes it: the required keys, and `keys`."""
    required = {
        "host": "127.0.0.1",
        "port": 8000,
        "workers": 1,
        "debug": False,
        "allowed_hosts": ["*"],
        "log_level": "INFO",
    }
    return ServerProperties.model_validate({**required, **keys})


@pytest.fixture
def client() -> TestClient:
    return TestClient(rest_api(FrontendApplication, lambda component: component(), server=server()))


def test_a_file_of_static_answers_with_its_etag_and_is_asked_again(client: TestClient) -> None:
    response = client.get("/robots.txt")

    assert (response.status_code, response.text) == (200, "User-agent: *\n")
    assert response.headers["Cache-Control"] == "no-cache"
    assert client.get("/robots.txt", headers={"If-None-Match": response.headers["ETag"]}).status_code == 304


def test_a_file_named_by_its_content_is_kept_for_a_year(client: TestClient) -> None:
    response = client.get("/assets/index-B2kq9eVx.js")

    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "public, max-age=31536000, immutable"


@pytest.mark.parametrize("path", ["/", "/campaigns", "/campaigns/42/signals"])
def test_a_path_of_the_frontend_answers_its_index_page_which_is_asked_again(client: TestClient, path: str) -> None:
    response = client.get(path)

    assert response.status_code == 200
    assert "<title>Campaigns</title>" in response.text
    assert response.headers["Cache-Control"] == "no-cache"


def test_the_api_answers_beside_the_frontend(client: TestClient) -> None:
    assert client.get("/api/campaigns").json() == ["Penta"]


@pytest.mark.parametrize("path", ["/assets/gone-0a1b2c3d.js", "/favicon.ico", "/api/signals", "/health/startup"])
def test_a_missing_file_and_a_reserved_path_are_not_found_in_the_api_s_words(client: TestClient, path: str) -> None:
    response = client.get(path)

    assert (response.status_code, response.json()) == (404, {"detail": "Not Found"})


def test_a_file_is_only_read(client: TestClient) -> None:
    assert client.post("/robots.txt").status_code == 404


def test_the_health_still_answers_next_to_the_frontend(client: TestClient) -> None:
    assert client.get("/health/liveness").json() == {"status": "UP"}


def test_a_path_out_of_static_is_not_served(client: TestClient) -> None:
    assert client.get("/../frontend_application.py").status_code == 404
    assert client.get("/%2e%2e/frontend_application.py").status_code == 404


def test_a_route_that_takes_another_method_still_answers_405_beside_the_frontend(client: TestClient) -> None:
    assert client.post("/api/campaigns").status_code == 405
