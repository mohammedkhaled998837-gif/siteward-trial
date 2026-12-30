"""Permit events board: finish events per type at a date.

A view over the permit finish events recorded on the permits
screen, not a second register. Closing or cancelling a
permit records its finish event with the entered time and
reason; completing a confined-space permit records it as
cancelled and retained for at least 1 year (README, Permits;
1926.1205(e)(1)/(f)).
Links:
https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1205

The board is read at an as-of date the manager enters and
nothing is assumed or preselected; no source sets a share of
finish events, so none is held. Per event type it shows the
events dated by then, the permits touched, the share of
counted events in Decimal (undefined when none), and the
latest event named with its permit and entered time. Events
dated after the entered date and undated legacy rows enter
no count and are named apart. Closing or cancelling a
permit on the permits screen moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell


class _EventType:
    def __init__(self, name: str) -> None:
        self.name = name
        self.events = 0
        self.permits: set[int] = set()
        self.latest_key: tuple[str, int] = ("", 0)
        self.latest = ""
        self.latest_permit = ""
        self.latest_date = ""


class PermitEventsBoardMixin(BoardCommonMixin):
    def _permit_events_board_types(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_EventType], int, int, int]:
        types: dict[str, _EventType] = {}
        rows = list(
            conn.execute(
                "SELECT e.*, p.permit_id AS permit_ref "
                "FROM permit_events e "
                "JOIN permits p ON p.id=e.permit_id "
                "ORDER BY e.id"
            )
        )
        for row in rows:
            types.setdefault(str(row["event"]), _EventType(str(row["event"])))
        after = 0
        undated = 0
        counted = 0
        for row in rows:
            if not str(row["at"]):
                undated += 1
                continue
            if asof is not None and str(row["at"])[:10] > asof.isoformat():
                after += 1
                continue
            counted += 1
            kind = types[str(row["event"])]
            kind.events += 1
            kind.permits.add(int(row["permit_id"]))
            key = (str(row["at"]), int(row["id"]))
            if key > kind.latest_key:
                kind.latest_key = key
                kind.latest = f"at {row['at']}"
                if str(row["note"]):
                    kind.latest += f" — {row['note']}"
                kind.latest_permit = str(row["permit_ref"])
                kind.latest_date = str(row["at"])
        ordered = [types[name] for name in sorted(types)]
        return ordered, counted, after, undated

    def _permit_events_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Permit events board",
            href="/permit-events-board",
        )

    def permit_events_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._permit_events_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        types, counted, after, undated = self._permit_events_board_types(conn, asof)
        permits = len({pk for kind in types for pk in kind.permits})
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Permit events board</h1>"
            "<p>Finish events per event type, from the "
            "<a href='/permits'>permits</a> register: closing or "
            "cancelling a permit records its finish event with "
            "the entered time and reason, and completing a "
            "confined-space permit records it as cancelled and "
            "retained. The as-of date is yours to enter; close "
            "or cancel a permit and the board moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which "
                "finish events had happened by then; no date is "
                "assumed.</p>"
                f"<div class='card'><b>event types: {len(types)}</b>"
                f" · events: {counted}"
                f" · permits touched: {permits}"
                f" · undated: {undated}</div>"
                + form
                + self._permit_events_board_table(types, counted, None)
            )
            return self.html("Permit events board", body)
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>event types: {len(types)}</b>"
            f" · events: {counted}"
            f" · permits touched: {permits}"
            f" · after as-of: {after}"
            f" · undated: {undated}</div>"
            + form
            + f"<p><a href='/permit-events-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>"
            + self._permit_events_board_table(types, counted, asof)
        )
        return self.html("Permit events board", body)

    def _permit_events_board_table(
        self, types: list[_EventType], counted: int, asof: date | None
    ) -> str:
        rows = ""
        for kind in types:
            state = "recorded" if kind.events else "none by then"
            counts = f"{kind.events} events · {len(kind.permits)} permits"
            share = "undefined" if asof is None else _share(kind.events, counted)
            latest = ""
            if kind.latest:
                latest = f"{esc(kind.latest_permit)} {esc(kind.latest)}"
            rows += (
                f"<tr><td>{esc(kind.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Event type</th><th>State</th>"
            "<th>Events</th><th>Share</th>"
            "<th>Latest event</th></tr>" + rows + "</table>"
        )

    def permit_events_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._permit_events_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        types, counted, _after, _undated = self._permit_events_board_types(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "event_type",
                "events",
                "permits",
                "share",
                "latest_permit",
                "latest_event",
                "latest_date",
            ]
        )
        for kind in types:
            values: list[object] = [
                asof.isoformat(),
                kind.name,
                kind.events,
                len(kind.permits),
                _share(kind.events, counted),
                kind.latest_permit,
                kind.latest,
                kind.latest_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("permit-events-board.csv", out.getvalue())
