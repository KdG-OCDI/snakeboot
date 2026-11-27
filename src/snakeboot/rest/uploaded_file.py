import io
import os
import shutil
from typing import IO, Final, NoReturn, override

DEFAULT_MAX_UPLOAD_SIZE: Final = 1024 * 1024
"""The most bytes an uploaded file holds when `[server] max_upload_size` says nothing: 1 MiB.

Spring Boot's default for `spring.servlet.multipart.max-file-size`. Every file has a limit; an application that takes
larger files raises it.
"""

UNNAMED_CONTENT_TYPE: Final = "application/octet-stream"
"""The content type of an uploaded file whose part names none: bytes of an unknown kind."""


class UploadedFile:
    """A file that a call uploads, like Spring's `MultipartFile`: one part of a `multipart/form-data` request.

    An endpoint takes it as a parameter, which the part of the same name fills, or a `list[UploadedFile]`, which every
    part of that name fills; the endpoint's other parameters, except those of the path, are the other fields of the
    same form, like `@RequestParam`, a `list[str]` for a field that repeats:

        @route.post("/{call_id}/application-forms", status=201)
        def upload_application_form(self, call_id: str, document: UploadedFile, title: str) -> ApplicationFormDTO:
            return self._forms.store(call_id, title, document.filename, document.content)

        @route.post("/campaigns", status=201)
        def import_campaign(self, files: list[UploadedFile], relative_paths: list[str]) -> CampaignDTO: ...

    `filename` is the name the client gave the file, `content_type` the media type it named (`application/octet-stream`
    when it named none) and `size` how many bytes it holds. `content` reads them all into memory, which suits a file
    of a few megabytes; `open()` reads them as a stream, like `getInputStream()`, and `transfer_to(path)` copies them
    to a file, like `transferTo`, without holding the file in memory: the server keeps a large upload in a temporary
    file, which it removes after the call. A file larger than `[server] max_upload_size` (1 MiB without it) never
    reaches the endpoint: the call raises `UploadTooLargeError`. A test builds one from bytes or from a binary stream:
    `UploadedFile("idea.md", "text/markdown", b"# An idea")`.
    """

    __slots__ = ("_bytes", "_file", "_size", "content_type", "filename")

    filename: str
    content_type: str
    _bytes: bytes | None
    _file: IO[bytes] | None
    _size: int

    def __init__(self, filename: str, content_type: str, content: bytes | IO[bytes]) -> None:
        object.__setattr__(self, "filename", filename)
        object.__setattr__(self, "content_type", content_type)
        if isinstance(content, bytes):
            object.__setattr__(self, "_bytes", content)
            object.__setattr__(self, "_file", None)
            object.__setattr__(self, "_size", len(content))
        else:
            object.__setattr__(self, "_bytes", None)
            object.__setattr__(self, "_file", content)
            object.__setattr__(self, "_size", _size_of(content))

    @property
    def size(self) -> int:
        """How many bytes the file holds, like `MultipartFile.getSize()`."""
        return self._size

    @property
    def content(self) -> bytes:
        """Every byte of the file, in memory, like `MultipartFile.getBytes()`."""
        with self.open() as stream:
            return stream.read()

    def open(self) -> IO[bytes]:
        """Returns a new stream of the file from its first byte, like `MultipartFile.getInputStream()`.

        Each stream reads on its own, and closing it leaves the file to the server, which removes it after the call.
        """
        if self._file is None:
            return io.BytesIO(self._bytes or b"")
        return io.BufferedReader(_FileView(self._file))

    def transfer_to(self, destination: str | os.PathLike[str]) -> None:
        """Copies the file to `destination`, a stream at a time, like `MultipartFile.transferTo(File)`."""
        with self.open() as source, open(destination, "wb") as target:  # reason: a path or a str, as given
            shutil.copyfileobj(source, target)

    @override
    def __setattr__(self, name: str, value: object) -> NoReturn:
        raise AttributeError(f"An UploadedFile is read-only: cannot set {name}.")

    @override
    def __eq__(self, other: object) -> bool:
        if not isinstance(other, UploadedFile):
            return NotImplemented
        same_file = (self.filename, self.content_type, self.size) == (other.filename, other.content_type, other.size)
        return same_file and self.content == other.content

    @override
    def __hash__(self) -> int:
        return hash((self.filename, self.content_type, self.size))

    @override
    def __repr__(self) -> str:
        return f"UploadedFile(filename={self.filename!r}, content_type={self.content_type!r})"


class _FileView(io.RawIOBase):
    """Reads a file from its first byte with a position of its own, and leaves the file open when it closes."""

    def __init__(self, file: IO[bytes]) -> None:
        super().__init__()
        self._file = file
        self._position = 0

    @override
    def readable(self) -> bool:
        return True

    @override
    def readinto(self, buffer: "memoryview | bytearray") -> int:  # type: ignore[override]  # reason: typeshed names Buffer
        self._file.seek(self._position)
        data = self._file.read(len(buffer))
        buffer[: len(data)] = data
        self._position += len(data)
        return len(data)


def _size_of(stream: IO[bytes]) -> int:
    position = stream.tell()
    stream.seek(0, io.SEEK_END)
    size = stream.tell()
    stream.seek(position)
    return size


class UploadTooLargeError(ValueError):
    """Raised when an upload holds more than the server takes, like Spring's `MaxUploadSizeExceededException`.

    The endpoint is not called. An advice answers it like any error, and `error_answer(error)` makes it
    `{"code": "upload_too_large", "detail": ...}`:

        @exception_handler(UploadTooLargeError, status=413)
        def answer_upload_too_large(self, error: Exception) -> dict[str, str]:
            return error_answer(error)

    Without an advice for it (or for a base of it), the web framework answers 413 Content Too Large with that body.
    `parameter` names the endpoint's parameter of a file larger than `[server] max_upload_size`, or is None for a call
    larger than `[server] max_request_size`; `size` is what the file or the call holds and `max_size` what the server
    takes, in bytes.
    """

    def __init__(self, parameter: str | None, size: int, max_size: int) -> None:
        self.parameter = parameter
        self.size = size
        self.max_size = max_size
        what = "The call" if parameter is None else f"The file of `{parameter}`"
        super().__init__(f"{what} holds {size} bytes, more than the {max_size} the server takes.")
