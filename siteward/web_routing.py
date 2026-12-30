"""Routing: match the address to a page handler.

The route table itself lives in web_routes_*.py, split by
domain; this mixin assembles the segments in their original
order and applies the address-parameter refusal each entry
declares before calling its handler.
"""

import re
from collections.abc import Callable

from .observability import Metrics
from .pages.common import Connection, Fields, Files, PageMixin, Response
from .web_address import AddressParams, address_param_errors
from .web_routes_core import core_routes
from .web_routes_records import records_routes
from .web_routes_safety import safety_routes
from .web_routes_work import work_routes


class AppRoutingMixin(PageMixin):
    metrics: Metrics

    _address_param_errors = staticmethod(address_param_errors)

    def route(
        self,
        conn: Connection,
        method: str,
        path: str,
        q: Fields,
        f: Fields,
        files: Files,
    ) -> Response:
        if path == "/healthz" and method in ("GET", "HEAD"):
            # Liveness for a container or supervisor health check:
            # the database connection opened for this request is
            # the whole check, and no record data is shown. The
            # local-Host refusal above still applies, and a POST
            # still needs a form token, so this never writes.
            conn.execute("SELECT 1").fetchone()
            return (
                "200 OK",
                [("Content-Type", "text/plain; charset=utf-8")],
                b"ok\n",
            )
        if path == "/metrics" and method in ("GET", "HEAD"):
            # Prometheus text exposition of this process's own
            # counters; no record data, and the local-Host refusal
            # above still applies.
            return (
                "200 OK",
                [("Content-Type", "text/plain; version=0.0.4; charset=utf-8")],
                self.metrics.render().encode("utf-8"),
            )
        routes: list[tuple[str, Callable[..., Response], AddressParams | None]] = [
            *core_routes(self),
            *records_routes(self),
            *work_routes(self),
            *safety_routes(self),
        ]
        for pattern, handler, spec in routes:
            m = re.match(pattern, path)
            if m:
                if r"(\d+)" in pattern:
                    for group in m.groups():
                        # A record number with more significant
                        # digits than the database can hold is
                        # refused by name here, before any handler
                        # converts or binds it: conversion of a
                        # thousands-of-digits number raises, and
                        # binding one overflows, either of which
                        # would surface as a server error instead of
                        # a named refusal showing and saving nothing.
                        significant = group.lstrip("0\u0660\u06f0")
                        if group.isdigit() and len(significant) > 18:
                            return self.html(
                                "Bad request",
                                "<h1>Bad request</h1><p>The record "
                                "number in the address is too large "
                                f"({len(significant)} digits) to be "
                                "a stored record. Nothing is shown "
                                "and nothing was saved; check the "
                                "number and open the record again.</p>",
                                "400 Bad Request",
                            )
                self._address_errors = []
                if spec is not None and not (spec.skip_post and method == "POST"):
                    errors = self._address_param_errors(q, spec)
                    if errors and not spec.collect:
                        return self.html(
                            spec.title,
                            spec.heading + self.errors_block(errors) + spec.suffix,
                            spec.status,
                        )
                    self._address_errors = errors
                return handler(conn, method, q, f, files, *m.groups())
        return self.html("Not found", "<h1>Not found</h1>", "404 Not Found")
