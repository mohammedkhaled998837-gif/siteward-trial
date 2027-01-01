"""WSGI dispatch and request security for the local web UI.

AppDispatchMixin owns the request lifecycle: local-Host and
form-origin/token refusals, body-size and duplicate-field
refusals, the database connection, and the error log. Page
handlers come from the page mixins; routing from
web_routing.AppRoutingMixin.
"""

import hashlib
import hmac
import re
import secrets
import sqlite3
import time
import traceback
from collections.abc import Callable, Iterable
from datetime import date, datetime, timezone
from typing import Any
from urllib.parse import parse_qs, urlparse

from . import clock, store
from .error_reporting import capture_sanitized
from .observability import Metrics, log, redact_path
from .pages.common import (
    Connection,
    Fields,
    Files,
    PageMixin,
    Response,
    _decode_strict,
    esc,
    page,
    parse_multipart,
)


def corrupt_database_message(exc: sqlite3.DatabaseError) -> str:
    """Named refusal for a file SQLite cannot read as a database.

    An OperationalError is a path/permission problem (missing
    folder, read-only file), not corruption: say so, so nobody
    restores a backup over a healthy database.
    """
    if isinstance(exc, sqlite3.OperationalError):
        return (
            "the database file could not be opened "
            f"({exc}); nothing was changed. Check that the "
            "folder exists and the file can be written, then "
            "try again."
        )
    return (
        "the database file is corrupt or not a Siteward database "
        f"({exc}); nothing was changed. Set the file aside and "
        "restore a backup copy, then try again."
    )


class AppDispatchMixin(PageMixin):
    """Request lifecycle and security checks for SitewardApp."""

    db_path: str
    error_log_path: str | None
    metrics: Metrics
    # Provided by AppRoutingMixin and the page mixins.
    route: Callable[[Connection, str, str, Fields, Fields, Files], Response]
    _control_char: Callable[..., str | None]

    def __init__(
        self,
        db_path: str,
        today_fn: Callable[[], date] | None = None,
        error_log_path: str | None = None,
    ) -> None:
        self.db_path = db_path
        # No explicit pin: ask the one clock at call time, so a
        # test-package pin reaches default constructions. An
        # explicit today_fn is used exactly as given.
        self.today_fn = today_fn if today_fn is not None else lambda: clock.today()
        if error_log_path is None and db_path != ":memory:":
            error_log_path = str(db_path) + ".error.log"
        self.error_log_path = error_log_path
        self.metrics = Metrics()
        self._address_errors: list[str] = []

    def _log_error(
        self, conn: Connection, method: str, path: str, exc: Exception
    ) -> None:
        """Append an unexpected error to the local error log.

        Context is method + path only (no query string or form
        fields, which can carry names), and every recorded worker
        or injured person's name is redacted from the traceback
        before it is written. A log failure never masks the
        original error response."""
        self.metrics.record_unexpected_error()
        log.error(
            "unexpected_error",
            method=method,
            path=redact_path(path),
            error_type=type(exc).__name__,
        )
        try:
            names: set[str] = set()
            for sql in (
                "SELECT full_name FROM workers",
                "SELECT employee_name FROM incidents",
            ):
                for row in conn.execute(sql):
                    if row[0]:
                        names.add(row[0])
            text = "".join(
                traceback.format_exception(type(exc), exc, exc.__traceback__)
            )
            for name in sorted(names, key=len, reverse=True):
                text = text.replace(name, "[name redacted]")
            stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
            sanitized = f"{stamp} {method} {redact_path(path)}\n{text}\n"
            if self.error_log_path:
                with open(self.error_log_path, "a", encoding="utf-8") as fh:
                    fh.write(sanitized)
            # Optional Sentry reporting gets this same sanitized
            # text and nothing else; it is off unless the owner
            # set SENTRY_DSN (see error_reporting).
            capture_sanitized(sanitized)
        except Exception:  # noqa: BLE001 - log must not mask
            pass

    def __call__(
        self,
        environ: dict[str, Any],
        start_response: Callable[
            [str, list[tuple[str, str]]], Callable[[bytes], object]
        ],
    ) -> Iterable[bytes]:
        # One structured log line and one metrics count per request,
        # whatever the outcome. The path is redacted and the query
        # string and form fields are never logged.
        started = time.monotonic()
        captured: list[str] = []

        def capture(
            status: str, headers: list[tuple[str, str]]
        ) -> Callable[[bytes], object]:
            captured.append(status)
            return start_response(status, headers)

        method = environ.get("REQUEST_METHOD", "")
        path = environ.get("PATH_INFO", "/")
        try:
            return self._handle(environ, capture)
        finally:
            duration = time.monotonic() - started
            status_code = int(captured[0].split()[0]) if captured else 500
            self.metrics.record_request(method, status_code, duration)
            log.info(
                "request_completed",
                method=method,
                path=redact_path(path),
                status=status_code,
                duration_ms=round(duration * 1000, 3),
            )

    def _handle(
        self,
        environ: dict[str, Any],
        start_response: Callable[
            [str, list[tuple[str, str]]], Callable[[bytes], object]
        ],
    ) -> Iterable[bytes]:
        # The Host check guards reads as well as POSTs: a page whose
        # name resolves to 127.0.0.1 (DNS rebinding) must not read
        # worker names or reports through a foreign Host header.
        rejection = self._local_host_rejection(environ)
        if rejection:
            start_response(
                "403 Forbidden", [("Content-Type", "text/html; charset=utf-8")]
            )
            return [page("Forbidden", "<h1>Forbidden</h1><p>" + rejection + "</p>", "")]
        method = environ["REQUEST_METHOD"]
        path = environ.get("PATH_INFO", "/")
        self._page_path = path
        parsed_query = parse_qs(environ.get("QUERY_STRING", ""), keep_blank_values=True)
        query = {k: v[0] for k, v in parsed_query.items()}
        # A query parameter sent twice with different values is
        # ambiguous (e.g. /reports?site=1&site=2); the first value
        # must not silently win and show that site's figures.
        query_conflicts = [k for k, v in parsed_query.items() if len(set(v)) > 1]
        # Decide from the declared length alone, before reading a
        # byte: draining an oversized body first would let a huge
        # (or never-sent) body hold the handler, and int() on a
        # thousands-of-digits header raises instead of refusing.
        declared = str(environ.get("CONTENT_LENGTH") or "").strip()
        limit = 20 * 1024 * 1024
        if declared and not (declared.isascii() and declared.isdigit()):
            status, headers, payload = self.html(
                "Bad request",
                "<h1>Bad request</h1><p>The Content-Length header "
                f"'{esc(declared[:80])}' is not a plain whole number "
                "of bytes. Nothing was saved; send the submission "
                "again.</p>",
                "400 Bad Request",
            )
            headers.append(("Connection", "close"))
            start_response(status, headers)
            return [payload]
        digits = declared.lstrip("0") or "0"
        if len(digits) > len(str(limit)) or int(digits) > limit:
            status, headers, payload = self.html(
                "Upload too large",
                "<h1>Upload too large</h1><p>Nothing was saved and "
                "0 imported: submissions are limited to 20 MB. Split "
                "the file or remove what is not needed, then upload "
                "again.</p>",
                "413 Payload Too Large",
            )
            headers.append(("Connection", "close"))
            start_response(status, headers)
            return [payload]
        length = int(digits)
        try:
            body = environ["wsgi.input"].read(length) if length else b""
        except ConnectionError:
            # The client went away mid-body: nothing was parsed or
            # saved, and the refusal is named, not a traceback.
            status, headers, payload = self.html(
                "Bad request",
                "<h1>Bad request</h1><p>The submission arrived "
                "incomplete: the connection closed before the "
                "whole submission was received. Nothing was "
                "saved; send the submission again.</p>",
                "400 Bad Request",
            )
            headers.append(("Connection", "close"))
            start_response(status, headers)
            return [payload]
        if len(body) < length:
            # A short body is an incomplete submission: the part
            # that arrived must not be saved as if it were whole.
            status, headers, payload = self.html(
                "Bad request",
                "<h1>Bad request</h1><p>The submission arrived "
                f"incomplete ({len(body)} of {length} bytes). "
                "Nothing was saved; send the submission again.</p>",
                "400 Bad Request",
            )
            headers.append(("Connection", "close"))
            start_response(status, headers)
            return [payload]
        ctype = environ.get("CONTENT_TYPE", "")
        try:
            conn = store.connect(self.db_path)
        except (ValueError, sqlite3.DatabaseError) as exc:
            # The file was replaced by a newer release's database,
            # or by a corrupt / non-database file, while the
            # program runs: show the named refusal on screen
            # instead of raising out of the WSGI app. connect()
            # has already closed its connection, so the file is
            # not left locked.
            message = (
                str(exc)
                if isinstance(exc, ValueError)
                else corrupt_database_message(exc)
            )
            status, headers, payload = self.html(
                "Database refused",
                "<h1>Database refused</h1><p>" + esc(message) + "</p>",
                "503 Service Unavailable",
            )
            start_response(status, headers)
            return [payload]
        try:
            secret = store.get_setting(conn, "csrf_secret")
            if not secret:
                secret = secrets.token_hex(32)
                store.set_setting(conn, "csrf_secret", secret)
                conn.commit()
            self._csrf = hmac.new(
                secret.encode(), b"siteward-csrf", hashlib.sha256
            ).hexdigest()
            conflicts: list[str] = []
            try:
                if ctype.startswith("multipart/form-data"):
                    fields, files, conflicts = parse_multipart(body, ctype)
                elif method == "POST":
                    parsed = parse_qs(_decode_strict(body), keep_blank_values=True)
                    fields = {k: v[0] for k, v in parsed.items()}
                    # A field sent twice with different values is
                    # ambiguous; the first value must not silently
                    # win over the second (or the reverse).
                    conflicts = [k for k, v in parsed.items() if len(set(v)) > 1]
                    files = {}
                else:
                    fields, files = {}, {}
            except (UnicodeDecodeError, ValueError):
                status, headers, payload = self.html(
                    "Bad request",
                    "<h1>Bad request</h1><p>The submitted data could not "
                    "be decoded. Nothing was saved.</p>",
                    "400 Bad Request",
                )
                start_response(status, headers)
                return [payload]
            if method == "POST":
                rejection = self._check_post_origin(environ, fields)
                if rejection:
                    start_response(
                        "403 Forbidden", [("Content-Type", "text/html; charset=utf-8")]
                    )
                    return [
                        page(
                            "Forbidden",
                            "<h1>Forbidden</h1><p>" + rejection + "</p>",
                            self._csrf,
                        )
                    ]
                if conflicts:
                    names = ", ".join(esc(name) for name in conflicts)
                    status, headers, payload = self.html(
                        "Bad request",
                        "<h1>Bad request</h1><p>These fields were "
                        "submitted more than once with different "
                        f"values: {names}. Nothing was saved; submit "
                        "each field once with the value you mean.</p>",
                        "400 Bad Request",
                    )
                    start_response(status, headers)
                    return [payload]
                # A file name is stored with the batch, photo or
                # evidence record and printed wherever that record
                # is shown, so it carries the same 300-character
                # limit as every typed name; a pasted column shift
                # must not freeze a huge name into the history.
                long_names = [
                    f"{esc(field)} ({len(filename)} characters)"
                    for field, (filename, _ctype, _data) in files.items()
                    if len(filename) > 300
                ]
                if long_names:
                    status, headers, payload = self.html(
                        "Bad request",
                        "<h1>Bad request</h1><p>The uploaded file "
                        "name is too long: "
                        + ", ".join(long_names)
                        + "; the limit is 300 characters. Nothing "
                        "was saved; rename the file and upload it "
                        "again.</p>",
                        "400 Bad Request",
                    )
                    start_response(status, headers)
                    return [payload]
                # The same name also refuses control characters
                # (NUL, BEL, ESC, DEL, ...): the cap guards size,
                # not character class, and the name is printed
                # wherever its batch, photo or evidence record is
                # shown. Tab is whitespace and allowed; a clean
                # Arabic name records whole.
                poisoned_names = [
                    problem
                    for field, (filename, _ctype, _data) in files.items()
                    if (
                        problem := self._control_char(
                            f"Uploaded file name ({field})", filename
                        )
                    )
                ]
                if poisoned_names:
                    status, headers, payload = self.html(
                        "Bad request",
                        "<h1>Bad request</h1><p>"
                        + " ".join(esc(problem) for problem in poisoned_names)
                        + " Nothing was saved; rename the file and "
                        "upload it again.</p>",
                        "400 Bad Request",
                    )
                    start_response(status, headers)
                    return [payload]
            if method == "POST" and re.fullmatch(
                r"[0-9a-f]{32}", fields.get("submit_token", "")
            ):
                # One rendered form, one recording: a resubmitted
                # page carries the same submit token and is refused
                # by name, saving nothing a second time. The token
                # is recorded in the same transaction as the work,
                # so a failed attempt rolls it back too.
                token = fields["submit_token"]
                # Claim the token in one statement: a check first
                # and an insert after it race when the same form
                # is pressed in two windows at once — both checks
                # see nothing, and the second insert used to fail
                # uncaught instead of being refused by name.
                try:
                    claimed = conn.execute(
                        "INSERT INTO used_submissions"
                        "(token, submitted_date) VALUES(?,?) "
                        "ON CONFLICT(token) DO NOTHING",
                        (token, self.today_fn().isoformat()),
                    )
                except sqlite3.OperationalError:
                    # Another press held the write lock past the
                    # busy timeout. Nothing was saved by this
                    # press; refuse by name instead of crashing.
                    conn.rollback()
                    status, headers, payload = self.html(
                        "Still recording",
                        "<h1>Still recording</h1><p>Another "
                        "submission is still being recorded, so "
                        "nothing was saved by this one. Wait a "
                        "moment, then send it again.</p>",
                        "503 Service Unavailable",
                    )
                    start_response(status, headers)
                    return [payload]
                if claimed.rowcount == 0:
                    status, headers, payload = self.html(
                        "Already submitted",
                        "<h1>Already submitted</h1><p>This form was "
                        "already submitted, so nothing was saved "
                        "again. Reload the page if you mean to record "
                        "another one.</p>",
                        "409 Conflict",
                    )
                    start_response(status, headers)
                    return [payload]
                conn.execute(
                    "DELETE FROM used_submissions "
                    "WHERE submitted_date<>'' AND submitted_date < "
                    "date(?, '-366 days')",
                    (self.today_fn().isoformat(),),
                )
            if query_conflicts:
                names = ", ".join(esc(name) for name in query_conflicts)
                status, headers, payload = self.html(
                    "Bad request",
                    "<h1>Bad request</h1><p>These parameters were "
                    "given more than once with different values: "
                    f"{names}. Nothing was saved and no figures "
                    "are shown; give each parameter once with the "
                    "value you mean.</p>",
                    "400 Bad Request",
                )
                start_response(status, headers)
                return [payload]
            try:
                status, headers, payload = self.route(
                    conn, method, path, query, fields, files
                )
            except Exception as exc:  # noqa: BLE001 - top level
                conn.rollback()
                self._log_error(conn, method, path, exc)
                status, headers, payload = self.html(
                    "Server error",
                    "<h1>Server error</h1><p>Nothing was saved. Go "
                    "back and try again; if it repeats, the database "
                    "file is unchanged by this attempt.</p>",
                    "500 Internal Server Error",
                )
            else:
                conn.commit()
        finally:
            conn.close()
        start_response(status, headers)
        return [payload]

    @staticmethod
    def _local_host_rejection(environ: dict[str, Any]) -> str:
        """Named refusal unless the Host header names this machine.

        The header name arrives normalized by the WSGI handler; the
        value's case is normalized here, so LOCALHOST and localhost
        are the same local host, and a foreign host is refused
        whatever case it arrives in.
        """
        host = (environ.get("HTTP_HOST", "") or "").strip()
        if host.startswith("["):
            end = host.find("]")
            hostname = host[1:end].lower() if end > 0 else ""
        else:
            hostname = host.rsplit(":", 1)[0].strip("[]").lower()
        if hostname in ("127.0.0.1", "localhost", "::1"):
            return ""
        shown = esc(host) if host else "(missing)"
        return (
            f"Requests are only accepted for this local program; "
            f"Host '{shown}' is not a local host (127.0.0.1, "
            "localhost, or ::1). Nothing was read or saved."
        )

    def _check_post_origin(self, environ: dict[str, Any], fields: Fields) -> str:
        host = environ.get("HTTP_HOST", "")
        for header in ("HTTP_ORIGIN", "HTTP_REFERER"):
            value = environ.get(header, "")
            if value and urlparse(value).netloc.lower() != host.lower():
                return "This form was submitted from another site and was rejected."
        token = fields.get("csrf_token", "")
        if not hmac.compare_digest(token, self._csrf):
            return "Missing or invalid form token; submission rejected."
        return ""
