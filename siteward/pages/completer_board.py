"""Completer board: plan occurrences per completer as recorded.

A view over the inspection-plan register, not a second
register. 29 CFR 1926.20(b)(2) requires frequent and regular
inspections of job sites, materials, and equipment by
competent persons
(https://www.ecfr.gov/current/title-29/section-1926.20); the
entered plan items set what is owed and each occurrence's
entered due date decides on time or late, so no completion
quota or on-time target is assumed and the board is read at
a date the manager enters, nothing preselected. Per completer
as recorded it shows live completions by then split on time
and late, the on-time share in Decimal and undefined when
there is no live completion, sites and areas covered, total
late days, and the latest live completion named. A completion
dated after the entered date counts apart and enters no live
count; a completer with no live completion by then is named.
Completing or reopening an occurrence on the plan screens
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


class _Completer:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.on_time = 0
        self.after = 0
        self.late_days = 0
        self.sites: set[str] = set()
        self.areas: set[str] = set()
        self.latest_title = ""
        self.latest_date = ""
        self.latest_due = ""

    @property
    def late(self) -> int:
        return self.live - self.on_time

    @property
    def share(self) -> str:
        return _share(self.on_time, self.live)


class CompleterBoardMixin(BoardCommonMixin):
    def _completer_rows(self, conn: Connection, asof: date | None) -> list[_Completer]:
        people: dict[str, _Completer] = {}
        for row in conn.execute(
            "SELECT o.due_date, o.completed_date, o.completed_by, "
            "i.title, i.area, s.name AS site_name "
            "FROM plan_occurrences o "
            "JOIN plan_items i ON i.id = o.item_id "
            "JOIN sites s ON s.id = i.site_id "
            "WHERE o.status = 'completed' AND o.completed_by != '' "
            "ORDER BY o.completed_date, o.id"
        ):
            name = str(row["completed_by"])
            person = people.get(identity_key(name))
            if person is None:
                person = _Completer(name)
                people[identity_key(name)] = person
            done = str(row["completed_date"])[:10]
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
            person.areas.add(identity_key(str(row["area"])))
            person.latest_title = str(row["title"])
            person.latest_date = done
            person.latest_due = due
        return list(people.values())

    def _completer_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Completer board",
            href="/completer-board",
        )

    def completer_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._completer_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._completer_rows(conn, asof)
        live = sum(p.live for p in people)
        on_time = sum(p.on_time for p in people)
        after = sum(p.after for p in people)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Completer board</h1>"
            "<p>Inspection-plan completions per completer as "
            "recorded, from the <a href='/plan'>inspection plan</a>: "
            "live completions by the date you enter, split on time "
            "and late against each occurrence's entered due date, "
            "sites and areas covered, and the latest live "
            "completion. The entered plan items set what is owed; "
            "no completion quota or on-time target is built in "
            "and the as-of date is yours to enter. Complete or "
            "reopen an occurrence on the plan screens and the "
            "board moves.</p>"
        )
        share = "undefined" if asof is None else _share(on_time, live)
        summary = (
            f"<div class='card'><b>completers: {len(people)}</b>"
            f" · live completions: {live}"
            f" · on time: {on_time}"
            f" · late: {live - on_time}"
            f" · after as-of: {after}"
            f" · on-time share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who had "
                "completed by then; no date is assumed.</p>"
                + summary
                + form
                + self._completer_table(people, None)
            )
            return self.html("Completer board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + "<p><a href='/completer-board.csv"
            f"?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._completer_table(people, asof)
        )
        return self.html("Completer board", body)

    def _completer_table(self, people: list[_Completer], asof: date | None) -> str:
        rows = ""
        for person in people:
            counts = (
                f"{person.live} live · {person.on_time} on time · "
                f"{person.late} late · {person.late_days} late days · "
                f"{person.after} after as-of · {len(person.sites)} sites · "
                f"{len(person.areas)} areas"
            )
            share = "undefined" if asof is None else person.share
            if person.latest_title and asof is not None:
                days = (asof - date.fromisoformat(person.latest_date)).days
                latest = (
                    f"{esc(person.latest_title)} done "
                    f"{esc(person.latest_date)} due {esc(person.latest_due)}, "
                    f"{days} days before"
                )
            elif person.latest_title:
                latest = (
                    f"{esc(person.latest_title)} done "
                    f"{esc(person.latest_date)} due {esc(person.latest_due)}"
                )
            else:
                latest = "no live completion by then"
            rows += (
                f"<tr><td>{esc(person.name) if person.name else 'not recorded'}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Completer</th><th>Completions</th>"
            "<th>On-time share</th><th>Latest live completion</th></tr>"
            + rows
            + "</table>"
        )

    def completer_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._completer_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._completer_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "completer",
                "live_completions",
                "on_time",
                "late",
                "late_days",
                "after_asof",
                "on_time_share",
                "sites",
                "areas",
                "latest_title",
                "latest_date",
                "latest_due",
            ]
        )
        for person in people:
            values: list[object] = [
                asof.isoformat(),
                person.name if person.name else "not recorded",
                person.live,
                person.on_time,
                person.late,
                person.late_days,
                person.after,
                person.share,
                len(person.sites),
                len(person.areas),
                person.latest_title,
                person.latest_date,
                person.latest_due,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("completer-board.csv", out.getvalue())
