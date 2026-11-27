import inspect
from collections.abc import Callable, Iterable
from typing import Annotated

from fastapi import HTTPException, Request, Security, status
from fastapi.security import APIKeyCookie, HTTPAuthorizationCredentials

from snakeboot.fastapi_web.bearer_token import BEARER_SCHEME, ComponentResolver, principal_of
from snakeboot.fastapi_web.session_cookies import keeper_of
from snakeboot.rest import CSRF_HEADER, SAFE_METHODS, BearerAuthentication, refuse_cross_origin
from snakeboot.security import Principal

SESSION_SCHEME_NAME = "SessionCookie"
"""How the OpenAPI document names the session cookie of an API with sign-in sessions."""


class SessionGuard:
    """Refuses an unsafe call that a page of another origin made, or that lacks the CSRF token of its session.

    FastAPI's dependency of every endpoint of an application with `[server.session]`, public ones included: a sign-in
    from another site is refused too. A call with a bearer token passes, when the API takes bearer tokens: a page of
    another site cannot make a browser send one.
    """

    def __init__(self, *, bearer: bool, trusted_origins: Iterable[str]) -> None:
        self._bearer = bearer
        self._trusted_origins = tuple(trusted_origins)

    def __call__(self, request: Request) -> None:
        """Raises `CrossOriginRequestError` or `InvalidCsrfTokenError`, or lets the call through."""
        if request.method in SAFE_METHODS or (self._bearer and _bears_a_token(request)):
            return
        refuse_cross_origin(request.headers, self._trusted_origins)
        keeper_of(request).check_csrf_token(request.headers.get(CSRF_HEADER))


class CallerAuthentication:
    """FastAPI's security dependency of an API with sign-in sessions: a bearer token, else the session's principal.

    A call with `Authorization: Bearer` goes to the `BearerAuthentication`, when the API has one; any other call is
    made by whoever signed in to the session its cookie names. A call by nobody is answered with 401, and a caller with
    none of `roles` with 403, as with bearer tokens alone.
    """

    def __init__(
        self, resolve: ComponentResolver, *, bearer: bool, cookie_name: str, roles: frozenset[str] = frozenset()
    ) -> None:
        self._resolve = resolve
        self._bearer = bearer
        self._cookie_name = cookie_name
        self._roles = roles

    def requiring(self, roles: frozenset[str]) -> Callable[..., Principal]:
        """Returns the dependency of an endpoint that lets in only callers with one of `roles`, or any when empty."""
        authentication = CallerAuthentication(
            self._resolve, bearer=self._bearer, cookie_name=self._cookie_name, roles=roles
        )
        cookie = APIKeyCookie(name=self._cookie_name, scheme_name=SESSION_SCHEME_NAME, auto_error=False)

        def caller(request: Request, **schemes: object) -> Principal:
            credentials = schemes.get("credentials")
            return authentication.principal_of(
                request, credentials if isinstance(credentials, HTTPAuthorizationCredentials) else None
            )

        parameters = [inspect.Parameter("request", inspect.Parameter.POSITIONAL_OR_KEYWORD, annotation=Request)]
        if self._bearer:
            bearer = Annotated[HTTPAuthorizationCredentials | None, Security(BEARER_SCHEME)]
            parameters.append(inspect.Parameter("credentials", inspect.Parameter.KEYWORD_ONLY, annotation=bearer))
        session = Annotated[str | None, Security(cookie)]
        parameters.append(inspect.Parameter("session_cookie", inspect.Parameter.KEYWORD_ONLY, annotation=session))
        caller.__signature__ = inspect.Signature(parameters, return_annotation=Principal)  # type: ignore[attr-defined]
        return caller

    def principal_of(self, request: Request, credentials: HTTPAuthorizationCredentials | None) -> Principal:
        """Returns the principal of the call, or raises the 401 or the 403 answer."""
        if credentials is not None:
            found = self._authentication().authenticate(credentials.credentials)
        else:
            found = keeper_of(request).principal()
        if found is None:
            headers = {"WWW-Authenticate": "Bearer"} if self._bearer else None
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Unauthorized", headers=headers)
        principal = principal_of(found)
        if self._roles and not principal.has_any_role(self._roles):
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Forbidden")
        return principal

    def _authentication(self) -> BearerAuthentication:
        authentication = self._resolve(BearerAuthentication)
        if not isinstance(authentication, BearerAuthentication):
            raise TypeError(f"The container gave {authentication!r} as the BearerAuthentication.")
        return authentication


def _bears_a_token(request: Request) -> bool:
    return request.headers.get("authorization", "").lower().startswith("bearer ")
