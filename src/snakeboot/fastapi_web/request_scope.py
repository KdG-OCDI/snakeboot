from starlette.types import ASGIApp, Receive, Scope, Send

from snakeboot.stereotype import RequestScope


class RequestScopeMiddleware:
    """Runs every call in a request scope of its own, like Spring's `RequestContextFilter`.

    The components declared with `scope="request"` are built once in it, the first time the call uses them, by the
    endpoint, an advice or a stream of server-sent events, and dropped when the answer is sent. A call that uses none
    builds nothing.
    """

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Calls the application inside a request scope; other scopes than HTTP pass through."""
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        with RequestScope.opened():
            await self._app(scope, receive, send)
