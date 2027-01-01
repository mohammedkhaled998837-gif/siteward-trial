"""Corrective-action board: actions per site at an entered date.

A view over the corrective-action register, not a second
register. 29 CFR 1926.20(b)(2) requires frequent and regular
inspections of job sites, materials, and equipment by
competent persons
(https://www.ecfr.gov/current/title-29/section-1926.20); it
sets no due period for a corrective action, so each action's
entered due date decides and the board is read at a date the
manager enters, nothing preselected. Per site the board
counts actions created by then: open overdue, due today, and
upcoming against the entered due date, closed by then on time
or late, the closed share in Decimal (undefined when the
site has no counted action), the oldest overdue due date, and
the owners with overdue actions by name. An action closed
after the entered date was open then and counts open;
withdrawn actions are counted apart and enter no counted
total; actions created after the entered date enter no
count. Assigning, closing, reopening, or withdrawing an
action on the action screens moves the board.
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


class _Site:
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
        self.oldest_overdue = ""
        self.next_due = ""
        self.overdue_owners: dict[str, tuple[str, int]] = {}

    @property
    def share(self) -> str:
        return _share(self.closed, self.counted)


class ActionBoardMixin(BoardCommonMixin):
    def _action_board_sites(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Site], int]:
        sites: dict[int, _Site] = {}
        for row in conn.execute("SELECT id, name FROM sites ORDER BY name, id"):
            sites[int(row["id"])] = _Site(str(row["name"]))
        after = 0
        rows = conn.execute(
            "SELECT * FROM actions ORDER BY created_date, id"
        ).fetchall()
        for row in rows:
            if asof is not None and row["created_date"] > asof.isoformat():
                after += 1
                continue
            site = sites.get(int(row["site_id"]))
            if site is None:
                continue
            if row["status"] == "withdrawn":
                site.withdrawn += 1
                continue
            site.counted += 1
            closed_by = (
                row["status"] == "closed"
                and row["closed_date"]
                and (asof is None or row["closed_date"] <= asof.isoformat())
            )
            if closed_by:
                site.closed += 1
                if row["closed_date"] <= row["due_date"]:
                    site.on_time += 1
                else:
                    site.late += 1
                continue
            site.open += 1
            if not site.next_due or row["due_date"] < site.next_due:
                site.next_due = row["due_date"]
            if asof is None:
                continue
            if row["due_date"] < asof.isoformat():
                site.overdue += 1
                if not site.oldest_overdue or row["due_date"] < site.oldest_overdue:
                    site.oldest_overdue = row["due_date"]
                # One owner respelled with different case or
                # spacing is the same owner; the first recorded
                # spelling stays the name shown.
                owner = str(row["owner"])
                key = identity_key(owner)
                name, count = site.overdue_owners.get(key, (owner, 0))
                site.overdue_owners[key] = (name, count + 1)
            elif row["due_date"] == asof.isoformat():
                site.due_today += 1
            else:
                site.upcoming += 1
        ordered = sorted(sites.values(), key=lambda s: s.name)
        return ordered, after

    def _action_board_asof(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Action board",
            href="/action-board",
        )

    def action_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._action_board_asof(q, csv_export=False)
        if bad is not None:
            return bad
        sites, after = self._action_board_sites(conn, asof)
        counted = sum(s.counted for s in sites)
        withdrawn = sum(s.withdrawn for s in sites)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Action board</h1>"
            "<p>Corrective actions per site, from the "
            "<a href='/actions'>corrective-action register</a>: "
            "open actions read overdue, due today, or upcoming "
            "against the due date entered for each action, and "
            "closed actions read on time or late against it. "
            "29 CFR 1926.20(b)(2) requires frequent and regular "
            "inspections by competent persons; it sets no due "
            "period here, so no due date is assumed. Assign, "
            "close, reopen, or withdraw an action on the action "
            "screens and the board moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which "
                "actions are overdue, due today, or upcoming then; "
                "no date is assumed.</p>"
                f"<div class='card'><b>sites: {len(sites)}</b>"
                f" · counted: {counted}"
                f" · withdrawn: {withdrawn}</div>"
                + form
                + self._action_board_table(sites, None)
            )
            return self.html("Action board", body)
        with_actions = sum(1 for s in sites if s.counted)
        open_count = sum(s.open for s in sites)
        overdue = sum(s.overdue for s in sites)
        due_today = sum(s.due_today for s in sites)
        upcoming = sum(s.upcoming for s in sites)
        closed = sum(s.closed for s in sites)
        on_time = sum(s.on_time for s in sites)
        late = sum(s.late for s in sites)
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · with actions: {with_actions}"
            f" · without: {len(sites) - with_actions}"
            f" · counted: {counted}"
            f" · open: {open_count}"
            f" · overdue: {overdue}"
            f" · due today: {due_today}"
            f" · upcoming: {upcoming}"
            f" · closed: {closed}"
            f" · on time: {on_time}"
            f" · late: {late}"
            f" · closed share: {_share(closed, counted)}"
            f" · withdrawn: {withdrawn}"
            f" · created after as-of: {after}</div>"
            + form
            + f"<p><a href='/action-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._action_board_table(sites, asof)
        )
        return self.html("Action board", body)

    def _action_board_table(self, sites: list[_Site], asof: date | None) -> str:
        rows = ""
        for site in sites:
            if site.counted == 0:
                state = "no counted action"
            elif asof is None:
                state = "counted"
            elif site.overdue:
                days = (asof - date.fromisoformat(site.oldest_overdue)).days
                state = f"overdue, oldest {days} days"
            elif site.due_today:
                state = "due today"
            elif site.open:
                state = "upcoming"
            else:
                state = "all closed"
            owners = ", ".join(
                f"{esc(name)} ({count} overdue)"
                for name, count in sorted(site.overdue_owners.values())
            )
            if asof is None:
                counts = f"{site.counted} counted"
                share = "undefined"
            else:
                counts = (
                    f"{site.counted} counted · {site.open} open · "
                    f"{site.overdue} overdue · "
                    f"{site.due_today} due today · "
                    f"{site.upcoming} upcoming · "
                    f"{site.closed} closed · {site.on_time} on time · "
                    f"{site.late} late"
                )
                share = site.share
            rows += (
                f"<tr><td>{esc(site.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{esc(site.oldest_overdue)}</td>"
                f"<td>{esc(site.next_due)}</td>"
                f"<td>{owners}</td>"
                f"<td>{site.withdrawn} withdrawn</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>State</th>"
            "<th>Actions</th><th>Closed share</th>"
            "<th>Oldest overdue due</th><th>Next due</th>"
            "<th>Owners overdue</th><th>Closed out</th></tr>" + rows + "</table>"
        )

    def action_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._action_board_asof(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        sites, _after = self._action_board_sites(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "site",
                "counted",
                "open",
                "overdue",
                "due_today",
                "upcoming",
                "closed",
                "on_time",
                "late",
                "closed_share",
                "oldest_overdue_due",
                "next_due",
                "owners_overdue",
                "withdrawn",
            ]
        )
        for site in sites:
            owners = "; ".join(
                f"{name} ({count})"
                for name, count in sorted(site.overdue_owners.values())
            )
            values: list[object] = [
                asof.isoformat(),
                site.name,
                site.counted,
                site.open,
                site.overdue,
                site.due_today,
                site.upcoming,
                site.closed,
                site.on_time,
                site.late,
                site.share,
                site.oldest_overdue,
                site.next_due,
                owners,
                site.withdrawn,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("action-board.csv", out.getvalue())
