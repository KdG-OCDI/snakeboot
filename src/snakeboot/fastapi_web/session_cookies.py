from typing import Final

from fastapi import Request
from starlette.datastructures import MutableHeaders
from starlette.requests import cookie_parser
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from snakeboot.configuration import SessionProperties
from snakeboot.fastapi_web.bearer_token import ComponentResolver
from snakeboot.rest import CSRF_COOKIE, PresentedSession, SessionCookie, SessionKeeper, SessionPolicy
from snakeboot.security import SessionRepository

KEEPER_KEY: Final = "snakeboot.session"
"""Where the scope of a call holds its `SessionKeeper`, for the dependencies and the view of its endpoint."""

_ENDED: Final = "Thu, 01 Jan 1970 00:00:00 GMT"


class SessionMiddleware:
    """Gives every call the `SessionKeeper` of the session its cookie names, and its answer the cookies it sets.

    Like Spring Session's `SessionRepositoryFilter`: the keeper reads nothing until the call asks for its session,
    and the answer carries the session's cookie (`HttpOnly`) and its CSRF token's (for the page's script) after a
    sign-in or when the timeout slid on, or their end after a sign-out. Both are `Secure` and `SameSite` as
    `[server.session]` says.
    """

    def __init__(self, app: ASGIApp, properties: SessionProperties, resolve: ComponentResolver) -> None:
        self._app = app
        self._properties = properties
        self._policy = SessionPolicy(properties.timeout, properties.absolute_timeout, properties.cookie_name)
        self._resolve = resolve

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Calls the application with the call's keeper, and adds the cookies it sets to the answer."""
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        cookies = cookie_parser(Request(scope).headers.get("cookie", ""))
        presented = PresentedSession(cookies.get(self._policy.cookie_name), cookies.get(CSRF_COOKIE))
        keeper = SessionKeeper(self._repository, self._policy, presented)
        scope[KEEPER_KEY] = keeper

        async def with_cookies(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for cookie in keeper.cookies():
                    headers.append("Set-Cookie", self._header_of(cookie))
            await send(message)

        await self._app(scope, receive, with_cookies)

    def _repository(self) -> SessionRepository:
        repository = self._resolve(SessionRepository)
        if not isinstance(repository, SessionRepository):
            raise TypeError(f"The container gave {repository!r} as the SessionRepository.")
        return repository

    def _header_of(self, cookie: SessionCookie) -> str:
        parts = [f"{cookie.name}={cookie.value}", "Path=/", f"Max-Age={cookie.max_age}"]
        if cookie.max_age == 0:
            parts.append(f"Expires={_ENDED}")
        parts.append(f"SameSite={self._properties.same_site.capitalize()}")
        if self._properties.secure:
            parts.append("Secure")
        if cookie.http_only:
            parts.append("HttpOnly")
        return "; ".join(parts)


def keeper_of(request: Request) -> SessionKeeper:
    """Returns the `SessionKeeper` of the call, which the `SessionMiddleware` gave it."""
    keeper = request.scope.get(KEEPER_KEY)
    if not isinstance(keeper, SessionKeeper):
        raise LookupError("This call has no session: the application keeps none without [server.session].")
    return keeper
