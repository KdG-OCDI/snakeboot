"""A studio whose people sign in and stay signed in through a session cookie: no bearer tokens, no database."""

from snakeboot.component_scan import application_root


@application_root(base_packages=("tests.fastapi_web.sample_sessions", "tests.fastapi_web.sample_sessions_controllers"))
class SessionStudioApplication:
    """Sessions alone: no BearerAuthentication, no database."""
