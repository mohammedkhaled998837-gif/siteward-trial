"""Host board: visitor entries per host at a date.

A view over the existing visitor and contractor entry log, not
a second register. No federal rule sets a visitor log; the
instruction duty in 29 CFR 1926.21(b)(2) is what the gate log
is built on (README, Visitors & contractors), the expected
departure is entered for each visit, and no visit length is
assumed, so none is assumed here. The board is read at the
end of an as-of date the manager enters and nothing is
preselected. Per host as recorded it shows live entries
entered by then split by kind, departed by then and still on
site, the departed share in Decimal and undefined when there
is no live entry, the sites covered, and the oldest entry
still on site named with its age. Withdrawn entries and
entries after the entered date are counted apart and enter
no live count; a host with no live entry by then is named.
Recording, signing out, reopening, correcting, withdrawing,
or restoring an entry on the visitors screens moves the
board.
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


class _Host:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.visitors = 0
        self.contractors = 0
        self.departed = 0
        self.withdrawn = 0
        self.after = 0
        self.sites: set[str] = set()
        self.oldest_on_site_id = ""
        self.oldest_on_site_date = ""

    @property
    def on_site(self) -> int:
        return self.live - self.departed

    @property
    def share(self) -> str:
        return _share(self.departed, self.live)


class HostBoardMixin(BoardCommonMixin):
    def _host_board_rows(self, conn: Connection, asof: date | None) -> list[_Host]:
        people: dict[str, _Host] = {}
        for row in conn.execute(
            "SELECT v.*, s.name AS site_name FROM visitor_entries v "
            "JOIN sites s ON s.id=v.site_id "
            "ORDER BY v.entry_at, v.id"
        ):
            name = str(row["host"])
            person = people.get(identity_key(name))
            if person is None:
                person = _Host(name)
                people[identity_key(name)] = person
            entered = str(row["entry_at"])[:10]
            if asof is not None and entered > asof.isoformat():
                person.after += 1
                continue
            if row["withdrawn"]:
                person.withdrawn += 1
                continue
            person.live += 1
            if str(row["kind"]) == "visitor":
                person.visitors += 1
            else:
                person.contractors += 1
            person.sites.add(identity_key(str(row["site_name"])))
            departed = str(row["departed_at"] or "")[:10]
            if departed and (asof is None or departed <= asof.isoformat()):
                person.departed += 1
            elif not person.oldest_on_site_id:
                person.oldest_on_site_id = str(row["entry_id"])
                person.oldest_on_site_date = entered
        return list(people.values())

    def _host_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Host board",
            href="/host-board",
        )

    def host_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._host_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._host_board_rows(conn, asof)
        live = sum(p.live for p in people)
        visitors = sum(p.visitors for p in people)
        contractors = sum(p.contractors for p in people)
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
            "<h1>Host board</h1>"
            "<p>Visitor and contractor entries per host as "
            "recorded, from the <a href='/visitors'>entry "
            "log</a>: live entries entered by the end of the "
            "date you enter, split by kind, departed by then "
            "and still on site, sites covered, and the oldest "
            "entry still on site. No visit length is built in; "
            "the as-of date is yours to enter. Record, sign "
            "out, reopen, correct, withdraw, or restore an "
            "entry on the visitors screens and the board "
            "moves.</p>"
        )
        share = "undefined" if asof is None else _share(departed, live)
        summary = (
            f"<div class='card'><b>hosts: {len(people)}</b>"
            f" · live entries: {live}"
            f" · visitors: {visitors}"
            f" · contractors: {contractors}"
            f" · departed: {departed}"
            f" · on site: {live - departed}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}"
            f" · departed share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who was "
                "hosting by then; no date is assumed.</p>"
                + summary
                + form
                + self._host_board_table(people, None)
            )
            return self.html("Host board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/host-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._host_board_table(people, asof)
        )
        return self.html("Host board", body)

    def _host_board_table(self, people: list[_Host], asof: date | None) -> str:
        rows = ""
        for person in people:
            counts = (
                f"{person.live} live · {person.visitors} visitors · "
                f"{person.contractors} contractors · {person.departed} departed · "
                f"{person.on_site} on site · {person.withdrawn} withdrawn · "
                f"{person.after} after as-of · {len(person.sites)} sites"
            )
            share = "undefined" if asof is None else person.share
            if person.oldest_on_site_id and asof is not None:
                days = (asof - date.fromisoformat(person.oldest_on_site_date)).days
                oldest = (
                    f"{esc(person.oldest_on_site_id)} on "
                    f"{esc(person.oldest_on_site_date)}, {days} days on site"
                )
            elif person.oldest_on_site_id:
                oldest = (
                    f"{esc(person.oldest_on_site_id)} on "
                    f"{esc(person.oldest_on_site_date)}"
                )
            elif person.live:
                oldest = "nobody on site"
            else:
                oldest = "no live entry by then"
            rows += (
                f"<tr><td>{esc(person.name) if person.name else 'not recorded'}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{oldest}</td></tr>"
            )
        return (
            "<table><tr><th>Host</th><th>Entries</th>"
            "<th>Departed share</th><th>Oldest on site</th></tr>" + rows + "</table>"
        )

    def host_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._host_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._host_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "host",
                "live_entries",
                "visitors",
                "contractors",
                "departed",
                "on_site",
                "withdrawn",
                "after_asof",
                "departed_share",
                "sites",
                "oldest_on_site_entry",
                "oldest_on_site_date",
            ]
        )
        for person in people:
            values: list[object] = [
                asof.isoformat(),
                person.name if person.name else "not recorded",
                person.live,
                person.visitors,
                person.contractors,
                person.departed,
                person.on_site,
                person.withdrawn,
                person.after,
                person.share,
                len(person.sites),
                person.oldest_on_site_id,
                person.oldest_on_site_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("host-board.csv", out.getvalue())
