"""Follow-up doer board: incident follow-ups per doer as recorded.

A view over the incident follow-up register, not a second
register. OSHA incident-investigation guidance
(https://www.osha.gov/incident-investigation) sets no federal
follow-up deadline, so each item's entered due date decides on
time or late and no doer quota or on-time target is assumed;
the board is read at a date the manager enters, nothing
preselected. Per doer as recorded it shows done items by then
split on time and late, the on-time share in Decimal and
undefined when there is no live done item, sites, incidents
and owners covered, total late days, and the latest live done
item named by follow-up ID only, so a privacy case is never
named. Withdrawn items and items done after the entered date
count apart in that precedence and enter no live count; a
doer with no live done item by then is named. Completing,
reopening, withdrawing or restoring an item on the follow-up
screens moves the board.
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


class _Doer:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.on_time = 0
        self.after = 0
        self.withdrawn = 0
        self.late_days = 0
        self.sites: set[str] = set()
        self.incidents: set[int] = set()
        self.owners: set[str] = set()
        self.latest_id = ""
        self.latest_date = ""
        self.latest_due = ""

    @property
    def late(self) -> int:
        return self.live - self.on_time

    @property
    def share(self) -> str:
        return _share(self.on_time, self.live)


class FollowupDoerBoardMixin(BoardCommonMixin):
    def _followup_doer_rows(self, conn: Connection, asof: date | None) -> list[_Doer]:
        people: dict[str, _Doer] = {}
        for row in conn.execute(
            "SELECT f.followup_id, f.incident_id, f.owner, f.due_date, "
            "f.done_date, f.done_by, f.withdrawn, s.name AS site_name "
            "FROM incident_followups f "
            "JOIN incidents i ON i.id = f.incident_id "
            "JOIN sites s ON s.id = i.site_id "
            "WHERE f.status = 'done' AND f.done_by != '' "
            "ORDER BY f.done_date, f.id"
        ):
            name = str(row["done_by"])
            person = people.get(identity_key(name))
            if person is None:
                person = _Doer(name)
                people[identity_key(name)] = person
            if row["withdrawn"]:
                person.withdrawn += 1
                continue
            done = str(row["done_date"])[:10]
            if asof is not None and done > asof.isoformat():
                person.after += 1
                continue
            person.live += 1
            due = str(row["due_date"])[:10]
            if done <= due:
                person.on_time += 1
            else:
                person.late_days += (
                    date.fromisoformat(done) - date.fromisoformat(due)
                ).days
            person.sites.add(identity_key(str(row["site_name"])))
            person.incidents.add(int(row["incident_id"]))
            person.owners.add(identity_key(str(row["owner"])))
            person.latest_id = str(row["followup_id"])
            person.latest_date = done
            person.latest_due = due
        return list(people.values())

    def _followup_doer_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Follow-up doer board",
            href="/followup-doer-board",
        )

    def followup_doer_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._followup_doer_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._followup_doer_rows(conn, asof)
        live = sum(p.live for p in people)
        on_time = sum(p.on_time for p in people)
        after = sum(p.after for p in people)
        withdrawn = sum(p.withdrawn for p in people)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Follow-up doer board</h1>"
            "<p>Incident follow-ups per doer as recorded, from the "
            "<a href='/incident-followups'>incident follow-ups</a>: "
            "done items by the date you enter, split on time and "
            "late against each item's entered due date, sites, "
            "incidents and owners covered, and the latest live "
            "done item by follow-up ID. No follow-up deadline, "
            "doer quota or on-time target is built in and the "
            "as-of date is yours to enter. Complete, reopen, "
            "withdraw or restore an item on the follow-up screens "
            "and the board moves.</p>"
        )
        share = "undefined" if asof is None else _share(on_time, live)
        summary = (
            f"<div class='card'><b>doers: {len(people)}</b>"
            f" · live done: {live}"
            f" · on time: {on_time}"
            f" · late: {live - on_time}"
            f" · after as-of: {after}"
            f" · withdrawn: {withdrawn}"
            f" · on-time share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who had done "
                "items by then; no date is assumed.</p>"
                + summary
                + form
                + self._followup_doer_table(people, None)
            )
            return self.html("Follow-up doer board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + "<p><a href='/followup-doer-board.csv"
            f"?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._followup_doer_table(people, asof)
        )
        return self.html("Follow-up doer board", body)

    def _followup_doer_table(self, people: list[_Doer], asof: date | None) -> str:
        rows = ""
        for person in people:
            counts = (
                f"{person.live} live done · {person.on_time} on time · "
                f"{person.late} late · {person.late_days} late days · "
                f"{person.after} after as-of · "
                f"{person.withdrawn} withdrawn · "
                f"{len(person.sites)} sites · "
                f"{len(person.incidents)} incidents · "
                f"{len(person.owners)} owners"
            )
            share = "undefined" if asof is None else person.share
            if person.latest_id and asof is not None:
                days = (asof - date.fromisoformat(person.latest_date)).days
                latest = (
                    f"{esc(person.latest_id)} done "
                    f"{esc(person.latest_date)} due "
                    f"{esc(person.latest_due)}, {days} days before"
                )
            elif person.latest_id:
                latest = (
                    f"{esc(person.latest_id)} done "
                    f"{esc(person.latest_date)} due {esc(person.latest_due)}"
                )
            else:
                latest = "no live done item by then"
            rows += (
                f"<tr><td>{esc(person.name)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Doer</th><th>Done items</th>"
            "<th>On-time share</th><th>Latest live done item</th></tr>"
            + rows
            + "</table>"
        )

    def followup_doer_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._followup_doer_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._followup_doer_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "doer",
                "live_done",
                "on_time",
                "late",
                "late_days",
                "after_asof",
                "withdrawn",
                "on_time_share",
                "sites",
                "incidents",
                "owners",
                "latest_followup_id",
                "latest_date",
                "latest_due",
            ]
        )
        for person in people:
            values: list[object] = [
                asof.isoformat(),
                person.name,
                person.live,
                person.on_time,
                person.late,
                person.late_days,
                person.after,
                person.withdrawn,
                person.share,
                len(person.sites),
                len(person.incidents),
                len(person.owners),
                person.latest_id,
                person.latest_date,
                person.latest_due,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("followup-doer-board.csv", out.getvalue())
