"""Verifier board: verified closures per verifier at a date.

A view over the corrective-action register grouped by the
verifier name as recorded, not a second register. The Actions
rule requires evidence and who verified it to close an action,
and a rejected fix reopens the action with the reason
(README, Actions); it sets no verification quota or on-time
target, so each action's entered due date decides on time or
late and the board is read at a date the manager enters,
nothing preselected. Per verifier it counts standing verified
closures closed by then split on time / late, the on-time
share in Decimal (undefined when none closed by then), the
sites and owners touched, and the latest verified closure
named. Withdrawn verified closures and closures after the
entered date count apart; reopening an action clears its
recorded verifier on the action screen, so the board reads
the verifier as now recorded. Closing, reopening, withdrawing,
or restoring an action on the action screens moves the board.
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


class _Verifier:
    def __init__(self, name: str) -> None:
        self.name = name
        self.verified = 0
        self.on_time = 0
        self.withdrawn = 0
        self.after = 0
        self.sites: set[str] = set()
        self.owners: set[str] = set()
        self.latest_title = ""
        self.latest_date = ""

    @property
    def late(self) -> int:
        return self.verified - self.on_time

    @property
    def share(self) -> str:
        return _share(self.on_time, self.verified)


class VerifierBoardMixin(BoardCommonMixin):
    def _verifier_board_rows(
        self, conn: Connection, asof: date | None
    ) -> list[_Verifier]:
        people: dict[str, _Verifier] = {}
        for row in conn.execute(
            "SELECT a.*, s.name AS site_name FROM actions a "
            "JOIN sites s ON s.id=a.site_id "
            "WHERE a.verified_by != '' AND a.closed_date != '' "
            "ORDER BY a.closed_date, a.id"
        ):
            name = str(row["verified_by"])
            person = people.get(identity_key(name))
            if person is None:
                person = _Verifier(name)
                people[identity_key(name)] = person
            closed = str(row["closed_date"])[:10]
            if asof is not None and closed > asof.isoformat():
                person.after += 1
                continue
            if str(row["status"]) == "withdrawn":
                person.withdrawn += 1
                continue
            person.verified += 1
            if closed <= str(row["due_date"])[:10]:
                person.on_time += 1
            person.sites.add(identity_key(str(row["site_name"])))
            person.owners.add(identity_key(str(row["owner"])))
            person.latest_title = str(row["title"])
            person.latest_date = closed
        return list(people.values())

    def _verifier_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Verifier board",
            href="/verifier-board",
        )

    def verifier_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._verifier_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._verifier_board_rows(conn, asof)
        verified = sum(p.verified for p in people)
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
            "<h1>Verifier board</h1>"
            "<p>Verified closures per verifier as recorded, from "
            "the <a href='/actions'>corrective actions</a>: "
            "standing closures closed by the end of the date you "
            "enter, split on time and late against each action's "
            "entered due date, sites and owners touched, and the "
            "latest verified closure. Reopening an action clears "
            "its recorded verifier, so this reads the verifier "
            "as now recorded. No verification quota or on-time "
            "target is built in; the as-of date is yours to "
            "enter. Close, reopen, withdraw, or restore an "
            "action on the action screens and the board "
            "moves.</p>"
        )
        share = "undefined" if asof is None else _share(on_time, verified)
        summary = (
            f"<div class='card'><b>verifiers: {len(people)}</b>"
            f" · verified closures: {verified}"
            f" · on time: {on_time}"
            f" · late: {verified - on_time}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}"
            f" · on-time share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who had "
                "verified closures by then; no date is assumed.</p>"
                + summary
                + form
                + self._verifier_board_table(people, None)
            )
            return self.html("Verifier board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/verifier-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._verifier_board_table(people, asof)
        )
        return self.html("Verifier board", body)

    def _verifier_board_table(self, people: list[_Verifier], asof: date | None) -> str:
        rows = ""
        for person in people:
            counts = (
                f"{person.verified} verified · {person.on_time} on time · "
                f"{person.late} late · {person.withdrawn} withdrawn · "
                f"{person.after} after as-of · {len(person.sites)} sites · "
                f"{len(person.owners)} owners"
            )
            share = "undefined" if asof is None else person.share
            if person.latest_title and asof is not None:
                days = (asof - date.fromisoformat(person.latest_date)).days
                latest = (
                    f"{esc(person.latest_title)} on "
                    f"{esc(person.latest_date)}, {days} days before"
                )
            elif person.latest_title:
                latest = f"{esc(person.latest_title)} on {esc(person.latest_date)}"
            else:
                latest = "no verified closure by then"
            rows += (
                f"<tr><td>{esc(person.name)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Verifier</th><th>Closures</th>"
            "<th>On-time share</th><th>Latest verified</th></tr>" + rows + "</table>"
        )

    def verifier_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._verifier_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._verifier_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "verifier",
                "verified_closures",
                "on_time",
                "late",
                "withdrawn",
                "after_asof",
                "on_time_share",
                "sites",
                "owners",
                "latest_verified_title",
                "latest_verified_date",
            ]
        )
        for person in people:
            values: list[object] = [
                asof.isoformat(),
                person.name,
                person.verified,
                person.on_time,
                person.late,
                person.withdrawn,
                person.after,
                person.share,
                len(person.sites),
                len(person.owners),
                person.latest_title,
                person.latest_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("verifier-board.csv", out.getvalue())
