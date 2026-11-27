"""The same studio, whose sessions the database keeps."""

from snakeboot.component_scan import application_root


@application_root(
    base_packages=("tests.fastapi_web.sample_sessions_in_a_database", "tests.fastapi_web.sample_sessions_controllers")
)
class DatabaseSessionStudioApplication:
    """Sessions in the table snakeboot_session."""
