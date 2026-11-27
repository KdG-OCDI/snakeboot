from typing import Any, Literal, Self

from pydantic import ByteSize, model_validator

from snakeboot.configuration.configuration_properties import configuration_properties
from snakeboot.configuration.section import Section
from snakeboot.configuration.security_headers_properties import SecurityHeadersProperties
from snakeboot.configuration.session_properties import SessionProperties

_OPTIONAL_KEYS = ("max_upload_size", "max_request_size", "max_upload_parts", "banner", "headers", "session")


@configuration_properties("server")
class ServerProperties(Section):
    """The section `[server]`: the web server of every application, like Spring Boot's `server.*`.

    `host` and `port` are where `python -m myapp serve` listens, like `server.address` and `server.port`; `workers` is
    how many processes serve it. `debug` turns on the framework's debug answers; `allowed_hosts` are the host names the
    server answers (`*` for any, `*.example.com` for every subdomain); `log_level` is the level of the root logger,
    like `logging.level.root`. Whichever server runs the application reads them here, so the table keeps its name when
    the framework changes.

        [server]
        host = "0.0.0.0"          # every interface, as in a container; "127.0.0.1" for this machine only
        port = 8000
        workers = 1
        debug = false
        allowed_hosts = ["*"]
        log_level = "INFO"
        max_upload_size = "20MB"  # optional: 1 MiB without it
        max_request_size = "1GB"  # optional: no limit without it
        max_upload_parts = 2500   # optional: 2000 without it
        banner = false            # optional: without it, serve and run_lifecycle print snakeboot's banner

    The optional `max_upload_size` is the most an `UploadedFile` holds, like `spring.servlet.multipart.max-file-size`:
    a number of bytes, or a size with its unit, "20MB" for 20 million bytes or "20MiB" for 20 times 1024 squared. A
    larger file is refused with `UploadTooLargeError` (413). Without the key it reads as None, and the REST API takes
    files of up to 1 MiB, Spring Boot's default. `max_request_size` is the most a whole `multipart/form-data` call
    holds, every file and field together, like `spring.servlet.multipart.max-request-size`: a larger call is refused
    with `UploadTooLargeError` too; without the key, as before, only each file is limited. `max_upload_parts` is the
    most parts of one form, its files and other fields together, like Tomcat's `max-part-count` (2000 without it); a
    call with more is an `InvalidRequestError`. The optional `banner` says whether a process that keeps running
    prints snakeboot's banner when it starts, like `spring.main.banner-mode`; without the key it does.

    The optional tables `[server.headers]` (`SecurityHeadersProperties`) and `[server.session]` (`SessionProperties`)
    follow: the security headers of every answer, and sign-in sessions for a browser.
    """

    host: str
    port: int
    workers: int
    debug: bool
    allowed_hosts: tuple[str, ...]
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
    max_upload_size: ByteSize | None
    max_request_size: ByteSize | None
    max_upload_parts: int | None
    banner: bool | None
    headers: SecurityHeadersProperties | None
    session: SessionProperties | None

    @model_validator(mode="before")
    @classmethod
    def _with_none_for_a_missing_key(cls, table: Any) -> Any:
        # A profile and the environment change keys and cannot write None: a missing key reads as None.
        return {**dict.fromkeys(_OPTIONAL_KEYS), **table} if isinstance(table, dict) else table

    @model_validator(mode="after")
    def _refuse_limits_that_take_nothing(self) -> Self:
        if self.max_upload_parts is not None and self.max_upload_parts < 1:
            raise ValueError("[server] max_upload_parts is one part or more.")
        return self
