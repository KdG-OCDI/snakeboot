from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from typing import Any, Final, override

from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from starlette.datastructures import FormData
from starlette.exceptions import HTTPException
from starlette.formparsers import MultiPartException, MultiPartParser
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import Message, Receive, Scope

from snakeboot.rest import UploadTooLargeError

DEFAULT_MAX_UPLOAD_PARTS: Final = 2000
"""The most parts, files and other fields together, of one form when `[server] max_upload_parts` says nothing:
Starlette's own limits, 1000 files and 1000 fields, together."""

IN_MEMORY_PART_SIZE: Final = 64 * 1024
"""The most bytes of one uploaded file kept in memory; Starlette writes a larger file to a temporary file.

Starlette's own is 1 MiB, so a form of a thousand files of a megabyte each would fill a gigabyte of memory; this keeps
such a form within 64 MiB, like Spring's `file-size-threshold` (0 by default: every file on disk).
"""

MultiPartParser.spool_max_size = IN_MEMORY_PART_SIZE

_MULTIPART: Final = "multipart/form-data"

type RouteHandler = Callable[[Request], Coroutine[Any, Any, Response]]


@dataclass(frozen=True, slots=True)
class UploadLimits:
    """What one `multipart/form-data` call may hold: `max_request_size` bytes in all (None: no limit of its own), and
    `max_parts` parts, files and other fields together."""

    max_request_size: int | None = None
    max_parts: int = DEFAULT_MAX_UPLOAD_PARTS

    def route_class(self) -> type[APIRoute]:
        """Returns FastAPI's route that reads every form within these limits."""
        limits = self

        class LimitedRoute(APIRoute):
            @override
            def get_route_handler(self) -> RouteHandler:
                return _within(limits, super().get_route_handler())

        return LimitedRoute


def _within(limits: UploadLimits, handle: RouteHandler) -> RouteHandler:
    # FastAPI reads the form before the endpoint, and answers whatever goes wrong while it reads with its own 400. A
    # call larger than the limit is an UploadTooLargeError, a form that cannot be read an invalid request: both are
    # raised here, where the application's advices and snakeboot's answers find them.
    async def handle_within_limits(request: Request) -> Response:
        limited = _LimitedRequest(request.scope, request.receive, limits)
        limited.refuse_a_declared_size_too_large()
        try:
            return await handle(limited)
        except HTTPException as error:
            if limited.exceeded is not None:
                raise limited.exceeded from error
            unreadable = error.__cause__ or error.__context__
            if isinstance(unreadable, MultiPartException):
                problem = {"loc": ("body",), "msg": unreadable.message, "type": "multipart"}
                raise RequestValidationError([problem]) from error
            raise

    return handle_within_limits


class _LimitedRequest(Request):
    """A request whose form holds at most `max_parts` parts, and whose multipart body at most `max_request_size`
    bytes."""

    def __init__(self, scope: Scope, receive: Receive, limits: UploadLimits) -> None:
        self._limits = limits
        self._received = 0
        self.exceeded: UploadTooLargeError | None = None
        limited = limits.max_request_size is not None and _is_multipart(scope)
        super().__init__(scope, self._counting(receive) if limited else receive)

    def refuse_a_declared_size_too_large(self) -> None:
        """Raises `UploadTooLargeError` before a byte is read when the call says it holds more than the limit."""
        maximum, declared = self._limits.max_request_size, self.headers.get("content-length", "")
        if maximum is not None and _is_multipart(self.scope) and declared.isdigit() and int(declared) > maximum:
            raise UploadTooLargeError(None, int(declared), maximum)

    @override
    def form(
        self,
        *,
        max_files: int | float = DEFAULT_MAX_UPLOAD_PARTS,
        max_fields: int | float = DEFAULT_MAX_UPLOAD_PARTS,
        max_part_size: int = 1024 * 1024,
    ) -> Any:
        """Reads the form, which FastAPI awaits, refusing one of more parts than the limits take."""
        return self._form_within_the_limits(max_part_size)

    async def _form_within_the_limits(self, max_part_size: int) -> FormData:
        # Starlette counts the files and the other fields apart; the limit holds for both together.
        parts = self._limits.max_parts
        form = await super().form(max_files=parts, max_fields=parts, max_part_size=max_part_size)
        if len(form.multi_items()) > parts:
            await form.close()
            raise MultiPartException(f"Too many parts. Maximum number of parts is {parts}.")
        return form

    def _counting(self, receive: Receive) -> Receive:
        maximum = self._limits.max_request_size or 0

        async def receive_within_the_limit() -> Message:
            message = await receive()
            if message["type"] == "http.request":
                self._received += len(message.get("body", b""))
                if self._received > maximum:
                    self.exceeded = UploadTooLargeError(None, self._received, maximum)
                    raise self.exceeded
            return message

        return receive_within_the_limit


def _is_multipart(scope: Scope) -> bool:
    for key, value in scope.get("headers", ()):
        if key.lower() == b"content-type":
            return bytes(value).decode("latin-1").lower().startswith(_MULTIPART)
    return False
