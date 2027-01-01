"""Departure recorder board: sign-outs per recorder as recorded.

A view over the existing visitor and contractor entry log, not
a second register. No federal rule sets a visitor log; the
instruction duty in 29 CFR 1926.21(b)(2) is what the gate log
is built on (README, Visitors & contractors), the expected
departure is entered for each visit, and no visit length is
assumed, so none is assumed here. The board is read at the
end of an as-of date the manager enters and nothing is
preselected. Per recorder as recorded it shows live
departures by then split on/before and after the expected
departure entered for that visit, the on-time share in
Decimal and undefined when there is no live departure, the
sites, hosts, and people covered, and the latest live
departure named. Withdrawn entries and departures after the
entered date are counted apart and enter no live count; a
recorder with no live departure by then is named. Signing
out, reopening, withdrawing, or restoring an entry on the
visitors screens moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from ..importing_common import identity_key
from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell


class _Recorder:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.on_time = 0
        self.withdrawn = 0
        self.after = 0
        self.sites: set[str] = set()
        self.hosts: set[str] = set()
        self.people: set[str] = set()
        self.latest_id = ""
        self.latest_date = ""
        self.latest_expected = ""

    @property
    def late(self) -> int:
        return self.live - self.on_time

    @property
    def share(self) -> str:
        return _share(self.on_time, self.live)


class DepartureRecorderBoardMixin(BoardCommonMixin):
    def _departure_recorder_rows(
        self, conn: Connection, asof: date | None
    ) -> list[_Recorder]:
        people: dict[str, _Recorder] = {}
        for row in conn.execute(
            "SELECT v.*, s.name AS site_name FROM visitor_entries v "
            "JOIN sites s ON s.id=v.site_id "
            "WHERE v.departed_at <> '' "
            "ORDER BY v.departed_at, v.id"
        ):
            name = str(row["departed_by"])
            person = people.get(identity_key(name))
            if person is None:
                person = _Recorder(name)
                people[identity_key(name)] = person
            departed = str(row["departed_at"])
            if asof is not None and departed[:10] > asof.isoformat():
                person.after += 1
                continue
            if row["withdrawn"]:
                person.withdrawn += 1
                continue
            person.live += 1
            if departed <= str(row["expected_departure"]):
                person.on_time += 1
            person.sites.add(identity_key(str(row["site_name"])))
            person.hosts.add(identity_key(str(row["host"])))
            person.people.add(identity_key(str(row["person_name"])))
            person.latest_id = str(row["entry_id"])
            person.latest_date = departed[:10]
            person.latest_expected = str(row["expected_departure"])
        return list(people.values())

    def _departure_recorder_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Departure recorder board",
            href="/departure-recorder-board",
        )

    def departure_recorder_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._departure_recorder_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._departure_recorder_rows(conn, asof)
        live = sum(p.live for p in people)
        on_time = sum(p.on_time for p in people)
        withdrawn = sum(p.withdrawn for p in people)
        after = sum(p.after for p in people)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Departure recorder board</h1>"
            "<p>Visitor and contractor sign-outs per recorder as "
            "recorded, from the <a href='/visitors'>entry "
            "log</a>: live departures by the end of the date "
            "you enter, split on/before and after the expected "
            "departure entered for that visit, sites, hosts, "
            "and people covered, and the latest live departure. "
            "No visit length is built in; the as-of date is "
            "yours to enter. Sign out, reopen, withdraw, or "
            "restore an entry on the visitors screens and the "
            "board moves.</p>"
        )
        share = "undefined" if asof is None else _share(on_time, live)
        summary = (
            f"<div class='card'><b>recorders: {len(people)}</b>"
            f" · live departures: {live}"
            f" · on/before expected: {on_time}"
            f" · after expected: {live - on_time}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}"
            f" · on-time share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who had "
                "recorded departures by then; no date is assumed.</p>"
                + summary
                + form
                + self._departure_recorder_table(people, None)
            )
            return self.html("Departure recorder board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/departure-recorder-board.csv"
            f"?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._departure_recorder_table(people, asof)
        )
        return self.html("Departure recorder board", body)

    def _departure_recorder_table(
        self, people: list[_Recorder], asof: date | None
    ) -> str:
        rows = ""
        for person in people:
            counts = (
                f"{person.live} live · {person.on_time} on/before expected · "
                f"{person.late} after expected · {person.withdrawn} withdrawn"
                f" · {person.after} after as-of · {len(person.sites)} sites"
                f" · {len(person.hosts)} hosts · {len(person.people)} people"
            )
            share = "undefined" if asof is None else person.share
            if person.latest_id and asof is not None:
                days = (asof - date.fromisoformat(person.latest_date)).days
                latest = (
                    f"{esc(person.latest_id)} departed "
                    f"{esc(person.latest_date)} expected "
                    f"{esc(person.latest_expected)}, {days} days before"
                )
            elif person.latest_id:
                latest = (
                    f"{esc(person.latest_id)} departed "
                    f"{esc(person.latest_date)} expected "
                    f"{esc(person.latest_expected)}"
                )
            else:
                latest = "no live departure by then"
            rows += (
                f"<tr><td>{esc(person.name) if person.name else 'not recorded'}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Recorder</th><th>Departures</th>"
            "<th>On-time share</th><th>Latest live departure</th></tr>"
            + rows
            + "</table>"
        )

    def departure_recorder_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._departure_recorder_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._departure_recorder_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "recorder",
                "live_departures",
                "on_before_expected",
                "after_expected",
                "withdrawn",
                "after_asof",
                "on_time_share",
                "sites",
                "hosts",
                "people",
                "latest_departure_entry",
                "latest_departure_date",
                "latest_expected_departure",
            ]
        )
        for person in people:
            values: list[object] = [
                asof.isoformat(),
                person.name if person.name else "not recorded",
                person.live,
                person.on_time,
                person.late,
                person.withdrawn,
                person.after,
                person.share,
                len(person.sites),
                len(person.hosts),
                len(person.people),
                person.latest_id,
                person.latest_date,
                person.latest_expected,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("departure-recorder-board.csv", out.getvalue())
