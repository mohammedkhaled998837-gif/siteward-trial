"""Custody board: equipment held per worker at a date.

A view over the existing equipment assignment register, not a
second register. Assigning an item is refused while it is
failed, overdue, or never inspected, and equipment is inspected
frequently and regularly by designated competent persons
(1926.20(b)(2); README, equipment register); no holding period
or return deadline is built in. The board is read at an as-of
date the manager enters and nothing is assumed or preselected.
Per employee it shows assignments started by then, held then
(an item returned after the date was still held then),
returned by then, the returned share in Decimal and undefined
when none started, the sites of the held items, and the
longest-held item with its days held. Assignments starting
after the entered date enter no count. Assigning or returning
an item on the equipment screen moves the board.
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


class _Employee:
    def __init__(self, employee_id: str, name: str) -> None:
        self.employee_id = employee_id
        self.name = name
        self.started = 0
        self.held = 0
        self.returned = 0
        self.held_sites: set[str] = set()
        self.longest_item = ""
        self.longest_since = ""
        self.longest_days = -1

    @property
    def returned_share(self) -> str:
        return _share(self.returned, self.started)


class CustodyBoardMixin(BoardCommonMixin):
    def _custody_board_employees(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Employee], int]:
        people: dict[str, _Employee] = {}
        for row in conn.execute(
            "SELECT employee_id, full_name FROM workers ORDER BY id"
        ):
            people[str(row["employee_id"])] = _Employee(
                str(row["employee_id"]), str(row["full_name"])
            )
        after = 0
        for row in conn.execute(
            "SELECT a.*, i.item_id AS item_code, i.site AS item_site "
            "FROM equipment_assignments a "
            "JOIN equipment_items i ON i.id=a.item_id "
            "ORDER BY a.assigned_date, a.id"
        ):
            assigned = str(row["assigned_date"])
            if asof is not None and assigned > asof.isoformat():
                after += 1
                continue
            employee_id = str(row["employee_id"])
            person = people.get(employee_id)
            if person is None:
                person = _Employee(employee_id, employee_id)
                people[employee_id] = person
            person.started += 1
            returned = str(row["returned_date"] or "")
            if returned and (asof is None or returned <= asof.isoformat()):
                person.returned += 1
                continue
            person.held += 1
            # One site respelled with different case or spacing
            # on a held item is the same held-item site, never
            # two splitting the worker's held items.
            person.held_sites.add(identity_key(str(row["item_site"])))
            if asof is not None:
                days = (asof - date.fromisoformat(assigned)).days
                if days > person.longest_days:
                    person.longest_days = days
                    person.longest_item = str(row["item_code"])
                    person.longest_since = assigned
        return list(people.values()), after

    def _custody_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Custody board",
            href="/custody-board",
        )

    def custody_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._custody_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people, after = self._custody_board_employees(conn, asof)
        started = sum(p.started for p in people)
        held = sum(p.held for p in people)
        returned = sum(p.returned for p in people)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Custody board</h1>"
            "<p>Equipment held per worker, from the "
            "<a href='/equipment'>equipment register</a>: assignments "
            "started by the date you enter, held then (an item "
            "returned after the date was still held then) and "
            "returned by then. No holding period or return deadline "
            "is built in; the as-of date is yours to enter. Assign "
            "or return an item on the equipment screen and the "
            "board moves.</p>"
        )
        share = "undefined" if asof is None else _share(returned, started)
        summary = (
            f"<div class='card'><b>employees: {len(people)}</b>"
            f" · started: {started}"
            f" · held: {held}"
            f" · returned: {returned}"
            f" · returned share: {share}"
            f" · starting after as-of: {after}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who held what "
                "then; no date is assumed.</p>"
                + summary
                + form
                + self._custody_board_table(people, None)
            )
            return self.html("Custody board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/custody-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._custody_board_table(people, asof)
        )
        return self.html("Custody board", body)

    def _custody_board_table(self, people: list[_Employee], asof: date | None) -> str:
        rows = ""
        for person in people:
            if person.started == 0:
                state = "nothing assigned"
            elif person.held:
                state = "holding"
            else:
                state = "all returned"
            counts = (
                f"{person.started} started · {person.held} held · "
                f"{person.returned} returned · "
                f"{len(person.held_sites)} held-item sites"
            )
            share = "undefined" if asof is None else person.returned_share
            longest = ""
            if person.longest_item and asof is not None:
                longest = (
                    f"{esc(person.longest_item)} since "
                    f"{esc(person.longest_since)}, "
                    f"{person.longest_days} days"
                )
            rows += (
                f"<tr><td>{esc(person.employee_id)}</td>"
                f"<td>{esc(person.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{longest}</td></tr>"
            )
        return (
            "<table><tr><th>Employee</th><th>Name</th><th>State</th>"
            "<th>Assignments</th><th>Returned share</th>"
            "<th>Longest held</th></tr>" + rows + "</table>"
        )

    def custody_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._custody_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people, _after = self._custody_board_employees(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "employee_id",
                "name",
                "started",
                "held",
                "returned",
                "returned_share",
                "held_item_sites",
                "longest_held_item",
                "longest_held_since",
                "longest_held_days",
            ]
        )
        for person in people:
            values: list[object] = [
                asof.isoformat(),
                person.employee_id,
                person.name,
                person.started,
                person.held,
                person.returned,
                person.returned_share,
                len(person.held_sites),
                person.longest_item,
                person.longest_since,
                person.longest_days if person.longest_item else "",
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("custody-board.csv", out.getvalue())
