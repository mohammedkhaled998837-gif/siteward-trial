"""Exposure history board: sample history events per event type.

A view over the existing exposure history recorded on the
sample screen (converted, corrected, withdraw, restore), not a
second register. The limit on each sample is the one entered
from the standard cited there, for example the respirable
crystalline silica PEL in 29 CFR 1926.1153 or the noise limits
in 29 CFR 1926.52 (README, Exposure monitoring); the board
holds no limit of its own and assumes no event share. It is
read at an as-of date the manager enters: per event type the
events dated by then, the samples touched, the share of all
events in Decimal (undefined when there are none), and the
latest event named by sample, date, and detail. Events dated
after the entered date and undated legacy rows are counted
apart and enter no count. Converting, correcting, withdrawing,
or restoring a sample on the exposure screen moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell

_KNOWN = ("converted", "corrected", "withdraw", "restore")


class _Type:
    def __init__(self, name: str) -> None:
        self.name = name
        self.events = 0
        self.samples: set[int] = set()
        self.latest_sample = ""
        self.latest_date = ""
        self.latest_detail = ""


class ExposureHistoryBoardMixin(BoardCommonMixin):
    def _exposure_history_board_types(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Type], int, int, int]:
        types: dict[str, _Type] = {name: _Type(name) for name in _KNOWN}
        after = 0
        undated = 0
        touched: set[int] = set()
        for row in conn.execute(
            "SELECT h.*, s.sample_id AS sample_code "
            "FROM exposure_history h "
            "JOIN exposure_samples s ON s.id=h.sample_pk "
            "ORDER BY h.event_date, h.id"
        ):
            when = str(row["event_date"] or "")
            if not self.valid_date(when):
                undated += 1
                continue
            if asof is not None and when > asof.isoformat():
                after += 1
                continue
            name = str(row["event"])
            kind = types.get(name)
            if kind is None:
                kind = _Type(name)
                types[name] = kind
            kind.events += 1
            kind.samples.add(int(row["sample_pk"]))
            touched.add(int(row["sample_pk"]))
            if when >= kind.latest_date:
                kind.latest_sample = str(row["sample_code"])
                kind.latest_date = when
                kind.latest_detail = str(row["detail"] or "")
        ordered = [types[name] for name in _KNOWN] + [
            types[name] for name in sorted(types) if name not in _KNOWN
        ]
        return ordered, after, undated, len(touched)

    def _exposure_history_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Exposure history board",
            href="/exposure-history-board",
        )

    def exposure_history_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._exposure_history_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        types, after, undated, touched = self._exposure_history_board_types(conn, asof)
        events = sum(t.events for t in types)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Exposure history board</h1>"
            "<p>History events per event type, from the "
            "<a href='/exposure'>exposure monitoring register</a>: "
            "converted, corrected, withdraw, and restore events "
            "dated by the date you enter, against the limit "
            "entered on each sample from the standard cited there "
            "(for example silica 29 CFR 1926.1153 or noise "
            "29 CFR 1926.52). The board holds no limit of its own "
            "and assumes no event share; the as-of date is yours "
            "to enter. Convert, correct, withdraw, or restore a "
            "sample on its screen and the board moves.</p>"
        )
        summary = (
            f"<div class='card'><b>types: {len(types)}</b>"
            f" · events: {events}"
            f" · samples touched: {touched}"
            f" · after as-of: {after}"
            f" · undated: {undated}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read the history then; "
                "no date is assumed.</p>"
                + summary
                + form
                + self._exposure_history_board_table(types, events, None)
            )
            return self.html("Exposure history board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/exposure-history-board.csv"
            f"?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>"
            + self._exposure_history_board_table(types, events, asof)
        )
        return self.html("Exposure history board", body)

    def _exposure_history_board_table(
        self, types: list[_Type], events: int, asof: date | None
    ) -> str:
        rows = ""
        for kind in types:
            share = "undefined" if asof is None else _share(kind.events, events)
            latest = "none by then"
            if kind.latest_sample:
                latest = (
                    f"{esc(kind.latest_sample)} on "
                    f"{esc(kind.latest_date)}: {esc(kind.latest_detail)}"
                )
            rows += (
                f"<tr><td>{esc(kind.name)}</td>"
                f"<td>{kind.events} events · "
                f"{len(kind.samples)} samples touched</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Event type</th><th>Events</th>"
            "<th>Share</th><th>Latest event</th></tr>" + rows + "</table>"
        )

    def exposure_history_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._exposure_history_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        types, _after, _undated, _touched = self._exposure_history_board_types(
            conn, asof
        )
        events = sum(t.events for t in types)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "event_type",
                "events",
                "samples_touched",
                "share",
                "latest_sample",
                "latest_date",
                "latest_detail",
            ]
        )
        for kind in types:
            values: list[object] = [
                asof.isoformat(),
                kind.name,
                kind.events,
                len(kind.samples),
                _share(kind.events, events),
                kind.latest_sample,
                kind.latest_date,
                kind.latest_detail,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("exposure-history-board.csv", out.getvalue())
