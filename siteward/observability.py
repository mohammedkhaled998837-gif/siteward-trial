"""Structured logs and process metrics for the operator.

Logs are one JSON object per line (structlog): server start, one
``request_completed`` line per request, and an ``unexpected_error``
line when a request fails. A log line carries the method, the path
with record ids redacted, the status and the duration — never the
query string, form fields, or any recorded name.

Metrics are the counters this process really accumulated, rendered
in Prometheus text exposition format at ``GET /metrics``: requests
by method and status, unexpected errors, request duration, and
process uptime. They hold no record data.
"""

import threading
import time

import structlog

log = structlog.get_logger("siteward")

_KNOWN_METHODS = frozenset({"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE"})


def configure_logging() -> None:
    """JSON log lines with level and ISO timestamp, to stderr."""
    structlog.configure(
        processors=[
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer(),
        ]
    )


def redact_path(path: str) -> str:
    """Path with record ids replaced, safe to write to a log.

    Numeric segments and the segment after ``/workers/`` (an
    employee id, which can be any text) become ``{id}``.
    """
    parts = path.split("/")
    redacted = []
    for index, part in enumerate(parts):
        previous = parts[index - 1] if index else ""
        if part.isdigit() or (previous == "workers" and part):
            redacted.append("{id}")
        else:
            redacted.append(part)
    return "/".join(redacted) or "/"


class Metrics:
    """In-process request counters, safe across handler threads."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._started = time.monotonic()
        self._requests: dict[tuple[str, int], int] = {}
        self._unexpected_errors = 0
        self._duration_seconds_total = 0.0
        self._duration_count = 0

    def record_request(self, method: str, status: int, duration_seconds: float) -> None:
        label = method if method in _KNOWN_METHODS else "OTHER"
        with self._lock:
            key = (label, status)
            self._requests[key] = self._requests.get(key, 0) + 1
            self._duration_seconds_total += duration_seconds
            self._duration_count += 1

    def record_unexpected_error(self) -> None:
        with self._lock:
            self._unexpected_errors += 1

    def render(self) -> str:
        """Prometheus text exposition of the current counters."""
        with self._lock:
            requests = sorted(self._requests.items())
            errors = self._unexpected_errors
            duration_total = self._duration_seconds_total
            duration_count = self._duration_count
        uptime = time.monotonic() - self._started
        lines = [
            "# HELP siteward_http_requests_total Requests served by method/status.",
            "# TYPE siteward_http_requests_total counter",
        ]
        for (method, status), count in requests:
            lines.append(
                f'siteward_http_requests_total{{method="{method}",'
                f'status="{status}"}} {count}'
            )
        lines += [
            "# HELP siteward_unexpected_errors_total Unexpected-error requests.",
            "# TYPE siteward_unexpected_errors_total counter",
            f"siteward_unexpected_errors_total {errors}",
            "# HELP siteward_http_request_duration_seconds Request duration.",
            "# TYPE siteward_http_request_duration_seconds summary",
            f"siteward_http_request_duration_seconds_sum {duration_total:.6f}",
            f"siteward_http_request_duration_seconds_count {duration_count}",
            "# HELP siteward_process_uptime_seconds Process uptime seconds.",
            "# TYPE siteward_process_uptime_seconds gauge",
            f"siteward_process_uptime_seconds {uptime:.3f}",
        ]
        return "\n".join(lines) + "\n"
