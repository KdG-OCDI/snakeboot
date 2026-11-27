"""An application in two editions: on SQLite on a desktop, on PostgreSQL on the web, with one set of migrations."""

from snakeboot.component_scan import application_root


@application_root
class EditionsApplication:
    """Its migrations are shared where the SQL is portable, and written per database where it is not."""
