from typing import Any, Literal

from pydantic import ByteSize, model_validator

from snakeboot.configuration.configuration_properties import configuration_properties
from snakeboot.configuration.section import Section
from snakeboot.configuration.security_headers_properties import SecurityHeadersProperties

_OPTIONAL_KEYS = ("max_upload_size", "banner", "headers")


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
        banner = false            # optional: without it, serve and run_lifecycle print snakeboot's banner

    The optional `max_upload_size` is the most an `UploadedFile` holds, like `spring.servlet.multipart.max-file-size`:
    a number of bytes, or a size with its unit, "20MB" for 20 million bytes or "20MiB" for 20 times 1024 squared. A
    larger file is refused with `UploadTooLargeError` (413). Without the key it reads as None, and the REST API takes
    files of up to 1 MiB, Spring Boot's default. The optional `banner` says whether a process that keeps running
    prints snakeboot's banner when it starts, like `spring.main.banner-mode`; without the key it does.

    The optional table `[server.headers]` (`SecurityHeadersProperties`) follows: the security headers of every answer.
    """

    host: str
    port: int
    workers: int
    debug: bool
    allowed_hosts: tuple[str, ...]
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
    max_upload_size: ByteSize | None
    banner: bool | None
    headers: SecurityHeadersProperties | None

    @model_validator(mode="before")
    @classmethod
    def _with_none_for_a_missing_key(cls, table: Any) -> Any:
        # A profile and the environment change keys and cannot write None: a missing key reads as None.
        return {**dict.fromkeys(_OPTIONAL_KEYS), **table} if isinstance(table, dict) else table
