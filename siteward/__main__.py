"""Run Siteward locally: python3 -m siteward

Environment: SITEWARD_PORT (default 8761), SITEWARD_DB (default siteward.db),
SITEWARD_HOST (default 127.0.0.1), SITEWARD_ERROR_LOG (default
<database>.error.log beside the database file).
"""

import os
import socket
import sqlite3
import sys
import unicodedata
from typing import NoReturn
from wsgiref.simple_server import WSGIServer, make_server

from . import store
from .error_reporting import init_error_reporting
from .observability import configure_logging, log
from .web import SitewardApp, corrupt_database_message


class QuietDisconnectServer(WSGIServer):
    """A client disconnect is one named line, not a traceback.

    Nothing is saved by a disconnected submission (the app refuses
    an incomplete body by name); other errors keep the default
    traceback so real faults stay visible."""

    def handle_error(
        self,
        request: socket.socket | tuple[bytes, socket.socket],
        client_address: tuple[str, int],
    ) -> None:
        exc = sys.exc_info()[1]
        if isinstance(exc, ConnectionError):
            print(
                "Siteward: a client disconnected before its "
                "submission completed; nothing was saved.",
                file=sys.stderr,
            )
            return
        super().handle_error(request, client_address)


def _refuse(detail: str) -> NoReturn:
    log.error("cannot_start", reason=detail)
    print(f"Siteward cannot start: {detail}", file=sys.stderr)
    raise SystemExit(1)


def _typed(variable: str, default: str | None) -> str | None:
    # Read the override as typed: strip() with Python's default
    # whitespace would silently remove VT/FF/NEL around a value,
    # and an empty SITEWARD_DB would open a temporary database
    # that vanishes at exit with the day's records.  Space/tab
    # padding is the only trimming; anything else unusable is
    # refused by name before any file is created.
    raw = os.environ.get(variable)
    if raw is None:
        return default
    value = raw.strip(" \t")
    control = next((ch for ch in value if unicodedata.category(ch) == "Cc"), None)
    if control is not None:
        _refuse(
            f"{variable} contains the control character "
            f"U+{ord(control):04X}, which is not text"
        )
    if not value:
        _refuse(f"{variable} is empty; unset it or give it a value")
    return value


def _port() -> int:
    raw = os.environ.get("SITEWARD_PORT", "8761").strip(" \t")
    digits = ""
    for ch in raw:
        decimal = unicodedata.decimal(ch, None)
        if decimal is None:
            if unicodedata.category(ch) == "Cc":
                _refuse(
                    "SITEWARD_PORT contains the control character "
                    f"U+{ord(ch):04X}, which is not text"
                )
            _refuse(
                f"SITEWARD_PORT {raw!r} is not plain digits; "
                "give a whole number from 0 to 65535"
            )
        digits += str(decimal)
    significant = digits.lstrip("0") or "0"
    if not digits or len(significant) > 5 or int(significant) > 65535:
        _refuse(
            f"SITEWARD_PORT {raw!r} is not plain digits; "
            "give a whole number from 0 to 65535"
        )
    return int(significant)


USAGE = """usage: siteward [--help]
       python -m siteward [--help]

Start Siteward and serve it until stopped.  There are no other
arguments; settings come from the environment:

  SITEWARD_HOST       address to listen on (default 127.0.0.1)
  SITEWARD_PORT       port to listen on (default 8761)
  SITEWARD_DB         database file (default siteward.db)
  SITEWARD_ERROR_LOG  error log file (default <database>.error.log
                      beside the database file)
  SENTRY_DSN          optional; with the sentry extra installed,
                      sanitized error text only is reported
"""


def main() -> None:
    arguments = sys.argv[1:]
    if arguments in (["--help"], ["-h"]):
        print(USAGE, end="")
        return
    if arguments:
        print(
            f"Siteward: unknown argument {arguments[0]!r}; "
            "nothing was started. Run with --help for usage.",
            file=sys.stderr,
        )
        raise SystemExit(2)
    configure_logging()
    init_error_reporting()
    host = _typed("SITEWARD_HOST", "127.0.0.1") or "127.0.0.1"
    port = _port()
    db_path = _typed("SITEWARD_DB", "siteward.db") or "siteward.db"
    error_log_path = _typed("SITEWARD_ERROR_LOG", None)
    # Open the database once before serving: a file from a newer
    # release, or a corrupt / non-database file, is refused by
    # name here, at startup, instead of the server looking
    # healthy and the first request failing.  connect() closes
    # its connection before either error propagates.
    try:
        store.connect(db_path).close()
    except (ValueError, sqlite3.DatabaseError) as exc:
        message = (
            str(exc) if isinstance(exc, ValueError) else corrupt_database_message(exc)
        )
        log.error("cannot_start", reason=message)
        print(f"Siteward cannot start: {message}", file=sys.stderr)
        raise SystemExit(1) from None
    app = SitewardApp(db_path, error_log_path=error_log_path)
    try:
        server = make_server(host, port, app, server_class=QuietDisconnectServer)
    except OSError as exc:
        _refuse(f"cannot listen on {host}:{port} ({exc.strerror or exc})")
    with server:
        bound_port = int(server.server_address[1])
        log.info("server_started", host=host, port=bound_port)
        print(f"Siteward at http://{host}:{bound_port}/ (database: {db_path})")
        server.serve_forever()


if __name__ == "__main__":
    main()
