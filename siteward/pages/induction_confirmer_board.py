"""Induction confirmer board: gate entries per confirmer.

A view over the existing visitor and contractor entry log, not
a second register. No federal rule sets a visitor log or an
induction form; the instruction duty in 29 CFR 1926.21(b)(2)
is what the gate log is built on (README, Visitors &
contractors), induction not confirmed is refused by name, and
no confirmer quota or departed-share target is assumed, so
none is assumed here. The board is read at the end of an
as-of date the manager enters and nothing is preselected. Per
confirmer as recorded it shows live entries by then split
departed by then and still on site, the departed share in
Decimal and undefined when there is no live entry, the sites,
hosts, and people covered, and the latest live entry named.
Withdrawn entries and entries after the entered date are
counted apart and enter no live count; a confirmer with no
live entry by then is named. Signing out, reopening,
withdrawing, or restoring an entry on the visitors screens
moves the board.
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


class _Confirmer:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.departed = 0
        self.withdrawn = 0
        self.after = 0
        self.sites: set[str] = set()
        self.hosts: set[str] = set()
        self.people: set[str] = set()
        self.latest_id = ""
        self.latest_date = ""

    @property
    def still(self) -> int:
        return self.live - self.departed

    @property
    def share(self) -> str:
        return _share(self.departed, self.live)


class InductionConfirmerBoardMixin(BoardCommonMixin):
    def _induction_confirmer_rows(
        self, conn: Connection, asof: date | None
    ) -> list[_Confirmer]:
        people: dict[str, _Confirmer] = {}
        for row in conn.execute(
            "SELECT v.*, s.name AS site_name FROM visitor_entries v "
            "JOIN sites s ON s.id=v.site_id "
            "ORDER BY v.entry_at, v.id"
        ):
            name = str(row["induction_by"])
            person = people.get(identity_key(name))
            if person is None:
                person = _Confirmer(name)
                people[identity_key(name)] = person
            entered = str(row["entry_at"])
            if asof is not None and entered[:10] > asof.isoformat():
                person.after += 1
                continue
            if row["withdrawn"]:
                person.withdrawn += 1
                continue
            person.live += 1
            departed = str(row["departed_at"])
            if departed and (asof is None or departed[:10] <= asof.isoformat()):
                person.departed += 1
            person.sites.add(identity_key(str(row["site_name"])))
            person.hosts.add(identity_key(str(row["host"])))
            person.people.add(identity_key(str(row["person_name"])))
            person.latest_id = str(row["entry_id"])
            person.latest_date = entered[:10]
        return list(people.values())

    def _induction_confirmer_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Induction confirmer board",
            href="/induction-confirmer-board",
        )

    def induction_confirmer_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._induction_confirmer_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._induction_confirmer_rows(conn, asof)
        live = sum(p.live for p in people)
        departed = sum(p.departed for p in people)
        withdrawn = sum(p.withdrawn for p in people)
        after = sum(p.after for p in people)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Induction confirmer board</h1>"
            "<p>Visitor and contractor gate entries per induction "
            "confirmer as recorded, from the <a href='/visitors'>entry "
            "log</a>: live entries by the end of the date you enter, "
            "split departed by then and still on site, sites, hosts, "
            "and people covered, and the latest live entry. No "
            "confirmer quota is built in; the as-of date is yours to "
            "enter. Sign out, reopen, withdraw, or restore an entry "
            "on the visitors screens and the board moves.</p>"
        )
        share = "undefined" if asof is None else _share(departed, live)
        summary = (
            f"<div class='card'><b>confirmers: {len(people)}</b>"
            f" · live entries: {live}"
            f" · departed: {departed}"
            f" · still on site: {live - departed}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}"
            f" · departed share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who had "
                "confirmed inductions by then; no date is assumed.</p>"
                + summary
                + form
                + self._induction_confirmer_table(people, None)
            )
            return self.html("Induction confirmer board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/induction-confirmer-board.csv"
            f"?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._induction_confirmer_table(people, asof)
        )
        return self.html("Induction confirmer board", body)

    def _induction_confirmer_table(
        self, people: list[_Confirmer], asof: date | None
    ) -> str:
        rows = ""
        for person in people:
            counts = (
                f"{person.live} live · {person.departed} departed · "
                f"{person.still} still on site · {person.withdrawn} withdrawn"
                f" · {person.after} after as-of · {len(person.sites)} sites"
                f" · {len(person.hosts)} hosts · {len(person.people)} people"
            )
            share = "undefined" if asof is None else person.share
            if person.latest_id and asof is not None:
                days = (asof - date.fromisoformat(person.latest_date)).days
                latest = (
                    f"{esc(person.latest_id)} entered "
                    f"{esc(person.latest_date)}, {days} days before"
                )
            elif person.latest_id:
                latest = f"{esc(person.latest_id)} entered {esc(person.latest_date)}"
            else:
                latest = "no live entry by then"
            rows += (
                f"<tr><td>{esc(person.name) if person.name else 'not recorded'}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Confirmer</th><th>Entries</th>"
            "<th>Departed share</th><th>Latest live entry</th></tr>" + rows + "</table>"
        )

    def induction_confirmer_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._induction_confirmer_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._induction_confirmer_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "confirmer",
                "live_entries",
                "departed",
                "still_on_site",
                "withdrawn",
                "after_asof",
                "departed_share",
                "sites",
                "hosts",
                "people",
                "latest_entry",
                "latest_entry_date",
            ]
        )
        for person in people:
            values: list[object] = [
                asof.isoformat(),
                person.name if person.name else "not recorded",
                person.live,
                person.departed,
                person.still,
                person.withdrawn,
                person.after,
                person.share,
                len(person.sites),
                len(person.hosts),
                len(person.people),
                person.latest_id,
                person.latest_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("induction-confirmer-board.csv", out.getvalue())
