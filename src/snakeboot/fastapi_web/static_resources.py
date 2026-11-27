from importlib.resources import files
from pathlib import Path, PurePosixPath
from typing import Final

from starlette.datastructures import MutableHeaders
from starlette.exceptions import HTTPException
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Message, Receive, Scope, Send

STATIC_LOCATION: Final = "static"
"""The directory in the application package that holds the files the server serves, like Spring Boot's
`classpath:/static/`."""

INDEX_PAGE: Final = "index.html"
"""The page of `/`, and of every path of a single-page frontend that names no file."""

IMMUTABLE_LOCATION: Final = "assets"
"""The directory of `static/` whose files a bundler names by their content (Vite's `build.assetsDir`): a changed
file gets another name, so a browser keeps each for a year."""

IMMUTABLE: Final = "public, max-age=31536000, immutable"
"""`Cache-Control` of a file named by its content."""

REVALIDATE: Final = "no-cache"
"""`Cache-Control` of every other file: the browser keeps it, and asks with its `ETag` whether it changed."""

_READING: Final = frozenset({"GET", "HEAD"})


def static_location_of(package: str) -> Path | None:
    """Returns the `static/` directory of the application package `package`, or None when it has none."""
    location = files(package) / STATIC_LOCATION
    return Path(str(location)) if location.is_dir() else None


class StaticResources:
    """Serves the files of `static/` where no route answers, like Spring Boot's static resources.

    `GET /assets/app-4f3a.js` answers `static/assets/app-4f3a.js`, with its `ETag` and `Last-Modified`, so a browser
    asks once whether it changed (`304 Not Modified`); a file under `static/assets/` is named by its content, and kept
    for a year. With a `static/index.html`, `/` answers it, and so does any other path outside `reserved` whose last
    segment names no file (`/campaigns/42`): the routes of a single-page frontend, which its script resolves. A path
    under `reserved` (the API, the health, the metrics) that no route answers, a missing file (`/assets/gone.js`) and
    any other method answer `not_found`.
    """

    def __init__(self, location: Path, reserved: tuple[str, ...], not_found: ASGIApp) -> None:
        self._files = StaticFiles(directory=location)
        self._single_page = (location / INDEX_PAGE).is_file()
        self._reserved = reserved
        self._not_found = not_found

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Answers the file the path names, or the index page of a single-page frontend, or `not_found`."""
        path = str(scope.get("path", ""))
        if scope["type"] != "http" or scope["method"] not in _READING or self._is_reserved(path):
            await self._not_found(scope, receive, send)
            return
        relative = path.lstrip("/")
        try:
            response = await self._files.get_response(self._files.get_path(scope), scope)
        except HTTPException:
            if not self._single_page or "." in PurePosixPath(relative).name:
                await self._not_found(scope, receive, send)
                return
            relative = INDEX_PAGE
            response = await self._files.get_response(relative, scope)
        await response(scope, receive, _cached(send, relative))

    def _is_reserved(self, path: str) -> bool:
        return any(path == prefix or path.startswith(f"{prefix}/") for prefix in self._reserved)


def _cached(send: Send, relative: str) -> Send:
    caching = IMMUTABLE if relative.startswith(f"{IMMUTABLE_LOCATION}/") else REVALIDATE

    async def with_caching(message: Message) -> None:
        if message["type"] == "http.response.start":
            MutableHeaders(scope=message)["Cache-Control"] = caching
        await send(message)

    return with_caching
