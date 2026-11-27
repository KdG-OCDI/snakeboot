import re
from typing import Any, Final, Literal

from pydantic import field_validator, model_validator

from snakeboot.configuration.section import Section

_HEADER_VALUE: Final = re.compile(r"[\t\x20-\x7e]+")
"""What a header carries: visible ASCII, spaces and tabs, on one line."""


class SecurityHeadersProperties(Section):
    """The optional table `[server.headers]`: the security headers of every answer, like Spring Security's `headers()`.

    Without the table, or without a key, every answer carries Spring Security's defaults that suit any application:
    `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Cache-Control: no-store` on an answer that names
    no caching of its own (the API's, the health's), so no browser or proxy keeps what an endpoint answered. The keys
    add what only the application can say:

        [server.headers]
        content_security_policy = "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'"
        frame_options = "SAMEORIGIN"                        # DENY without it
        hsts = "max-age=31536000; includeSubDomains"        # behind a proxy that speaks TLS
        referrer_policy = "same-origin"

    `content_security_policy` goes on every answer but Swagger UI's page (`/api/docs`), whose scripts come from a CDN.
    `hsts` goes on every answer, as a proxy in front may speak TLS where the server sees plain HTTP; a browser ignores
    it over plain HTTP (RFC 6797).
    """

    content_security_policy: str | None
    frame_options: Literal["DENY", "SAMEORIGIN"] | None
    hsts: str | None
    referrer_policy: str | None

    @model_validator(mode="before")
    @classmethod
    def _with_none_for_a_missing_key(cls, table: Any) -> Any:
        # A profile and the environment change keys and cannot write None: a missing key reads as None.
        keys = ("content_security_policy", "frame_options", "hsts", "referrer_policy")
        return {**dict.fromkeys(keys), **table} if isinstance(table, dict) else table

    @field_validator("content_security_policy", "hsts", "referrer_policy")
    @classmethod
    def _one_line_of_a_header(cls, value: str | None) -> str | None:
        if value is not None and _HEADER_VALUE.fullmatch(value) is None:
            raise ValueError(f"a header holds visible ASCII on one line, got {value!r}")
        return value
