"""An application that serves a built single-page frontend from `static/`, beside its API."""

from snakeboot.component_scan import application_root


@application_root
class FrontendApplication:
    pass
