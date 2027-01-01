"""Owner board: corrective actions per named owner at a date.

A view over the corrective-action register grouped by the owner
name as recorded, not a second register. The Actions rule
requires an owner (a named person) and a due date for every
action; 29 CFR 1926.20(b)(2) requires frequent and regular
inspections by competent persons
(https://www.ecfr.gov/current/title-29/section-1926.20) and
sets no due period or workload quota, so each action's entered
due date decides and the board is read at a date the manager
enters, nothing preselected. Per owner the board counts actions
created by then across every site: open overdue, due today, and
upcoming against the entered due date, closed by then on time
or late, the closed share in Decimal (undefined when the owner
has no counted action), the distinct sites, the oldest overdue
action named with its days overdue, and the next due date. An
action closed after the entered date was open then and counts
open; withdrawn actions count apart and enter no counted total;
actions created after the entered date enter no count.
Assigning, closing, reopening, or withdrawing an action on the
action screens moves the board.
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


class _Owner:
    def __init__(self, name: str) -> None:
        self.name = name
        self.counted = 0
        self.open = 0
        self.overdue = 0
        self.due_today = 0
        self.upcoming = 0
        self.closed = 0
        self.on_time = 0
        self.late = 0
        self.withdrawn = 0
        self.sites: set[int] = set()
        self.oldest_overdue_title = ""
        self.oldest_overdue_due = ""
        self.next_due = ""

    @property
    def share(self) -> str:
        return _share(self.closed, self.counted)


class OwnerBoardMixin(BoardCommonMixin):
    def _owner_board_owners(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Owner], int]:
        owners: dict[str, _Owner] = {}
        after = 0
        rows = conn.execute(
            "SELECT * FROM actions ORDER BY created_date, id"
        ).fetchall()
        for row in rows:
            if asof is not None and row["created_date"] > asof.isoformat():
                after += 1
                continue
            owner = owners.setdefault(
                identity_key(str(row["owner"])), _Owner(str(row["owner"]))
            )
            if row["status"] == "withdrawn":
                owner.withdrawn += 1
                continue
            owner.counted += 1
            owner.sites.add(int(row["site_id"]))
            closed_by = (
                row["status"] == "closed"
                and row["closed_date"]
                and (asof is None or row["closed_date"] <= asof.isoformat())
            )
            if closed_by:
                owner.closed += 1
                if row["closed_date"] <= row["due_date"]:
                    owner.on_time += 1
                else:
                    owner.late += 1
                continue
            owner.open += 1
            if not owner.next_due or row["due_date"] < owner.next_due:
                owner.next_due = str(row["due_date"])
            if asof is None:
                continue
            if row["due_date"] < asof.isoformat():
                owner.overdue += 1
                if (
                    not owner.oldest_overdue_due
                    or row["due_date"] < owner.oldest_overdue_due
                ):
                    owner.oldest_overdue_due = str(row["due_date"])
                    owner.oldest_overdue_title = str(row["title"])
            elif row["due_date"] == asof.isoformat():
                owner.due_today += 1
            else:
                owner.upcoming += 1
        ordered = sorted(owners.values(), key=lambda o: (-o.overdue, -o.open, o.name))
        return ordered, after

    def _owner_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Owner board",
            href="/owner-board",
        )

    def owner_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._owner_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        owners, after = self._owner_board_owners(conn, asof)
        counted = sum(o.counted for o in owners)
        open_count = sum(o.open for o in owners)
        overdue = sum(o.overdue for o in owners)
        due_today = sum(o.due_today for o in owners)
        upcoming = sum(o.upcoming for o in owners)
        closed = sum(o.closed for o in owners)
        on_time = sum(o.on_time for o in owners)
        late = sum(o.late for o in owners)
        withdrawn = sum(o.withdrawn for o in owners)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Owner board</h1>"
            "<p>Who owes what across every site, from the "
            "<a href='/actions'>corrective actions</a> grouped by "
            "the owner name as recorded: actions created by the "
            "date you enter, open overdue, due today, or upcoming "
            "against each entered due date, and closed by then on "
            "time or late. No workload quota or due period is "
            "built in; the as-of date is yours to enter. Close, "
            "reopen, reassign, or withdraw an action and the "
            "board moves.</p>"
        )
        share = "undefined" if asof is None else _share(closed, counted)
        summary = (
            f"<div class='card'><b>owners: {len(owners)}</b>"
            f" · counted actions: {counted}"
            f" · open: {open_count}"
            f" · overdue: {overdue}"
            f" · due today: {due_today}"
            f" · upcoming: {upcoming}"
            f" · closed: {closed}"
            f" · on time: {on_time}"
            f" · late: {late}"
            f" · closed share: {share}"
            f" · withdrawn: {withdrawn}"
            f" · created after as-of: {after}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who owed "
                "what then; no date is assumed.</p>"
                + summary
                + form
                + self._owner_board_table(owners, None)
            )
            return self.html("Owner board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/owner-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._owner_board_table(owners, asof)
        )
        return self.html("Owner board", body)

    def _owner_board_table(self, owners: list[_Owner], asof: date | None) -> str:
        rows = ""
        for owner in owners:
            if owner.counted == 0:
                state = "nothing counted"
            elif asof is None:
                state = "recorded"
            elif owner.overdue:
                state = "overdue"
            elif owner.due_today:
                state = "due today"
            elif owner.open:
                state = "upcoming"
            else:
                state = "clear"
            counts = (
                f"{owner.counted} counted · {owner.open} open · "
                f"{owner.overdue} overdue · {owner.due_today} due today · "
                f"{owner.upcoming} upcoming · {owner.closed} closed · "
                f"{owner.on_time} on time · {owner.late} late · "
                f"{owner.withdrawn} withdrawn"
            )
            share = "undefined" if asof is None else owner.share
            oldest = ""
            if owner.oldest_overdue_due and asof is not None:
                days = (asof - date.fromisoformat(owner.oldest_overdue_due)).days
                oldest = (
                    f"{esc(owner.oldest_overdue_title)} due "
                    f"{esc(owner.oldest_overdue_due)}, {days} days overdue"
                )
            rows += (
                f"<tr><td>{esc(owner.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{len(owner.sites)}</td>"
                f"<td>{oldest}</td>"
                f"<td>{esc(owner.next_due)}</td></tr>"
            )
        return (
            "<table><tr><th>Owner</th><th>State</th>"
            "<th>Actions</th><th>Closed share</th><th>Sites</th>"
            "<th>Oldest overdue</th><th>Next due</th></tr>" + rows + "</table>"
        )

    def owner_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._owner_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        owners, _after = self._owner_board_owners(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "owner",
                "counted_actions",
                "open",
                "overdue",
                "due_today",
                "upcoming",
                "closed",
                "on_time",
                "late",
                "closed_share",
                "sites",
                "withdrawn",
                "oldest_overdue_due",
                "oldest_overdue_title",
                "next_due",
            ]
        )
        for owner in owners:
            values: list[object] = [
                asof.isoformat(),
                owner.name,
                owner.counted,
                owner.open,
                owner.overdue,
                owner.due_today,
                owner.upcoming,
                owner.closed,
                owner.on_time,
                owner.late,
                owner.share,
                len(owner.sites),
                owner.withdrawn,
                owner.oldest_overdue_due,
                owner.oldest_overdue_title,
                owner.next_due,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("owner-board.csv", out.getvalue())
