"""Every answer carries the default security headers and those of `[server.headers]`; the probes answer any host."""

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from snakeboot.configuration import SecurityHeadersProperties
from snakeboot.fastapi_web import rest_api
from tests.fastapi_web.sample_frontend.frontend_application import FrontendApplication
from tests.fastapi_web.test_static_resources import server

POLICY = "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'"


def client_of(**keys: object) -> TestClient:
    return TestClient(rest_api(FrontendApplication, lambda component: component(), server=server(**keys)))


def test_without_the_table_every_answer_carries_the_defaults() -> None:
    headers = client_of().get("/api/campaigns").headers

    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"
    assert headers["Cache-Control"] == "no-store"
    assert "Content-Security-Policy" not in headers
    assert "Strict-Transport-Security" not in headers


def test_an_answer_that_names_its_caching_keeps_it() -> None:
    assert client_of().get("/robots.txt").headers["Cache-Control"] == "no-cache"


def test_a_refusal_carries_the_headers_too() -> None:
    response = client_of().get("/api/signals")

    assert (response.status_code, response.headers["X-Frame-Options"]) == (404, "DENY")


def test_the_table_adds_what_only_the_application_can_say() -> None:
    client = client_of(
        headers={
            "content_security_policy": POLICY,
            "frame_options": "SAMEORIGIN",
            "hsts": "max-age=31536000; includeSubDomains",
            "referrer_policy": "same-origin",
        }
    )

    headers = client.get("/").headers

    assert headers["Content-Security-Policy"] == POLICY
    assert headers["X-Frame-Options"] == "SAMEORIGIN"
    assert headers["Strict-Transport-Security"] == "max-age=31536000; includeSubDomains"
    assert headers["Referrer-Policy"] == "same-origin"


def test_swagger_ui_s_page_goes_without_the_policy_its_cdn_would_break() -> None:
    client = client_of(headers={"content_security_policy": POLICY})

    assert "Content-Security-Policy" not in client.get("/api/docs").headers
    assert client.get("/api/openapi.json").headers["Content-Security-Policy"] == POLICY


@pytest.mark.parametrize(
    ("key", "value"),
    [("frame_options", "ALLOW-FROM https://a.example"), ("content_security_policy", "default-src 'self'\r\nX: y")],
)
def test_a_value_no_header_can_carry_stops_the_start(key: str, value: str) -> None:
    with pytest.raises(ValidationError, match=key):
        SecurityHeadersProperties.model_validate({key: value})


def test_the_probes_answer_any_host_and_the_rest_only_the_allowed_ones() -> None:
    client = client_of(allowed_hosts=["studio.example.com"])

    assert client.get("/health/liveness", headers={"Host": "10.0.3.7:8000"}).status_code == 200
    assert client.get("/health", headers={"Host": "localhost"}).status_code == 200
    assert client.get("/metrics", headers={"Host": "localhost"}).status_code == 400
    assert client.get("/api/campaigns", headers={"Host": "localhost"}).status_code == 400
    assert client.get("/api/campaigns", headers={"Host": "studio.example.com"}).status_code == 200
