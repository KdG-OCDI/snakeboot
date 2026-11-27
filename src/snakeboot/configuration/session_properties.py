from datetime import timedelta
from typing import Any, Final, Literal, Self

from pydantic import model_validator

from snakeboot.configuration.section import Section

SESSION_DEFAULTS: Final[dict[str, object]] = {
    "timeout": timedelta(minutes=30),
    "absolute_timeout": None,
    "cookie_name": "SESSION",
    "secure": True,
    "same_site": "lax",
}
"""What a key of `[server.session]` reads as without it: Spring Boot's and Spring Session's defaults."""


class SessionProperties(Section):
    """The optional table `[server.session]`: sign-in sessions for a browser, like `server.servlet.session.*` with
    Spring Session.

    With the table, a person who signed in stays signed in through a cookie that names a session the server keeps:
    `HttpOnly`, so no script reads it, and refused on an unsafe call (POST, PUT, PATCH, DELETE) without the CSRF token
    the frontend reads from the cookie `XSRF-TOKEN` and sends back in the header `X-XSRF-TOKEN`, as with Spring
    Security's `CookieCsrfTokenRepository`. Every key is optional:

        [server.session]
        timeout = "P30D"              # after the last call, sliding; 30 minutes without it
        absolute_timeout = "P90D"     # after the sign-in, however active; none without it
        cookie_name = "SESSION"
        secure = true                 # sent over HTTPS only; false for a trial over plain HTTP
        same_site = "lax"             # or "strict", or "none" (with secure)

    A time is a number of seconds or an ISO 8601 duration. Without the table, the application keeps no sessions.
    """

    timeout: timedelta
    absolute_timeout: timedelta | None
    cookie_name: str
    secure: bool
    same_site: Literal["strict", "lax", "none"]

    @model_validator(mode="before")
    @classmethod
    def _with_the_defaults_for_a_missing_key(cls, table: Any) -> Any:
        # snakeboot's own optional tables have defaults; a profile and the environment change keys one by one.
        return {**SESSION_DEFAULTS, **table} if isinstance(table, dict) else table

    @model_validator(mode="after")
    def _refuse_what_a_browser_refuses(self) -> Self:
        if self.timeout <= timedelta(0) or (
            self.absolute_timeout is not None and self.absolute_timeout <= timedelta(0)
        ):
            raise ValueError("[server.session] timeout and absolute_timeout are longer than nothing.")
        if self.same_site == "none" and not self.secure:
            raise ValueError('[server.session] same_site = "none" needs secure = true: a browser refuses it otherwise.')
        name = self.cookie_name.replace("_", "").replace("-", "")
        if not name or not name.isascii() or not name.isalnum():
            raise ValueError(f"[server.session] cookie_name is letters, digits, _ and -, got {self.cookie_name!r}.")
        return self
