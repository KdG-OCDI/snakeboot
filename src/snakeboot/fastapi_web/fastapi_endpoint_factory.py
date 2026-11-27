import functools
import inspect
from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from typing import Any, Final, Protocol

from fastapi import Depends, Request, Security
from fastapi.encoders import jsonable_encoder
from starlette.responses import JSONResponse, RedirectResponse, Response

from snakeboot.fastapi_web.bearer_token import ComponentResolver, principal_of
from snakeboot.fastapi_web.event_stream import event_stream_response
from snakeboot.fastapi_web.file_download_response import file_download_response
from snakeboot.fastapi_web.multipart_form import form_parameters_of, uploaded_files_of
from snakeboot.fastapi_web.session_authentication import SessionGuard
from snakeboot.fastapi_web.session_cookies import keeper_of
from snakeboot.rest import (
    DEFAULT_MAX_UPLOAD_SIZE,
    DeclaredEndpoint,
    DeclaredErrorHandler,
    EndpointSignature,
    FileDownload,
    Redirect,
    ServerSentEvents,
)
from snakeboot.security import Principal, SecurityContext

type ErrorAnswer = Callable[[Request, Exception], Response]

PRINCIPAL_PARAMETER: Final = "snakeboot_principal"
"""The hidden parameter through which FastAPI hands a view the `Principal` that the authentication found."""

GUARD_PARAMETER: Final = "snakeboot_session_guard"
"""The hidden parameter through which FastAPI runs the `SessionGuard` before a view."""

REQUEST_PARAMETER: Final = "snakeboot_request"
"""The hidden parameter through which FastAPI hands a view that takes a `Session` the call, which holds its keeper."""


class CallerSecurity(Protocol):
    """The security dependency of the API: bearer tokens alone (`BearerToken`), or sign-in sessions too."""

    def requiring(self, roles: frozenset[str]) -> Callable[..., Principal]:
        """Returns the dependency of an endpoint that lets in only callers with one of `roles`, or any when empty."""
        ...


class FastApiEndpointFactory:
    """Turns the endpoints and error answers of the controller scan into the functions FastAPI calls.

    FastAPI reads a view's signature to find path, query and body parameters. A view built here shows FastAPI the
    parameters the call carries, and hides `self` and every `Principal` and `Session` parameter; an endpoint that needs
    a signed-in caller gets the security dependency of its roles instead, and with sign-in sessions every endpoint
    gets the `SessionGuard` first. An endpoint that takes an
    `UploadedFile` or a `list[UploadedFile]` shows a form (`multipart/form-data`); the view hands each file over,
    refusing one larger than `max_upload_size` bytes with `UploadTooLargeError`. When called, the view asks the
    resolver for the controller, fills the principals and the sessions and calls the method with the caller signed in
    to the `SecurityContext`. `ServerSentEvents` become a streamed response, a `FileDownload` the file, a `Redirect` its
    status and `Location`, `None` (`-> None`) an empty response; FastAPI renders any other answer with the endpoint's
    response model.

    Resolving per call (not once at start-up) keeps a test's overrides working.
    """

    def __init__(
        self,
        resolve: ComponentResolver,
        authentication: CallerSecurity | None,
        *,
        max_upload_size: int = DEFAULT_MAX_UPLOAD_SIZE,
        guard: SessionGuard | None = None,
    ) -> None:
        self._resolve = resolve
        self._authentication = authentication
        self._max_upload_size = max_upload_size
        self._guard = guard

    def create(self, endpoint: DeclaredEndpoint) -> Callable[..., Any]:
        """Returns the FastAPI view of `endpoint`."""
        method, owner, signature = endpoint.method, endpoint.controller_class, endpoint.signature
        status, resolve, max_upload_size = endpoint.route_mapping.status, self._resolve, self._max_upload_size

        @functools.wraps(method)
        def view(**values: Any) -> Any:
            caller, request = values.pop(PRINCIPAL_PARAMETER, None), values.pop(REQUEST_PARAMETER, None)
            values.pop(GUARD_PARAMETER, None)
            principals = {parameter: principal_of(caller) for parameter in signature.principal_parameters}
            sessions = {parameter: keeper_of(request).session() for parameter in signature.session_parameters}
            for parameter in signature.upload_parameters:
                values[parameter] = uploaded_files_of(parameter, values[parameter], max_upload_size)
            with _signed_in(caller):
                answer = method(resolve(owner), **values, **principals, **sessions)
            return _response_of(answer, status, signature)

        view.__signature__ = inspect.Signature(self._parameters_of(endpoint))  # type: ignore[attr-defined]
        return view

    def create_error_answer(self, handler: DeclaredErrorHandler) -> ErrorAnswer:
        """Returns the exception handler that answers with the status and the body of `handler`."""
        method, owner, status, resolve = handler.method, handler.advice_class, handler.mapping.status, self._resolve

        def answer(_request: Request, error: Exception) -> Response:
            return JSONResponse(jsonable_encoder(method(resolve(owner), error)), status_code=status)

        return answer

    def _parameters_of(self, endpoint: DeclaredEndpoint) -> list[inspect.Parameter]:
        # Keyword-only, so a parameter with a default may come before one without, as in the method.
        keyword = inspect.Parameter.KEYWORD_ONLY
        parameters = [parameter.replace(kind=keyword) for parameter in form_parameters_of(endpoint)]
        if self._guard is not None:
            parameters.append(inspect.Parameter(GUARD_PARAMETER, keyword, default=Depends(self._guard)))
        if self._authentication is not None and not endpoint.route_mapping.public:
            security = Security(self._authentication.requiring(endpoint.roles))
            parameters.append(inspect.Parameter(PRINCIPAL_PARAMETER, keyword, default=security, annotation=Principal))
        if endpoint.signature.session_parameters:
            parameters.append(inspect.Parameter(REQUEST_PARAMETER, keyword, annotation=Request))
        return parameters


def _response_of(answer: object, status: int, signature: EndpointSignature) -> object:
    if isinstance(answer, ServerSentEvents):
        return event_stream_response(answer, status)
    if isinstance(answer, FileDownload):
        return file_download_response(answer, status)
    if isinstance(answer, Redirect):
        return RedirectResponse(answer.location, status_code=answer.status)
    return Response(status_code=status) if signature.response is None else answer


def _signed_in(caller: object) -> AbstractContextManager[object]:
    return SecurityContext.signed_in(caller) if isinstance(caller, Principal) else nullcontext()
