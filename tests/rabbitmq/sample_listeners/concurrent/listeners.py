"""A listener whose queue has two consumers, so two slow messages are handled side by side."""

import threading

from snakeboot.rabbitmq import rabbit_listener


class ReportListener:
    """Stands in for an inbound adapter that waits long, as one that runs a language model does."""

    def __init__(self, *, side_by_side: int = 2) -> None:
        self.together = threading.Barrier(side_by_side, timeout=5)
        self.threads: set[str] = set()
        self.lock = threading.Lock()

    @rabbit_listener(queue="reports.requested", exchange="reports", routing_key="report.requested", concurrency=2)
    def on_report_requested(self, message: dict[str, str]) -> None:
        """Writes a report: it waits until as many others are being written at the same moment, or fails."""
        with self.lock:
            self.threads.add(threading.current_thread().name)
        self.together.wait()
