"""Inspection-plan board: plan occurrences per site at a date.

A view over the inspection-plan register, not a second
register. 29 CFR 1926.20(b)(2) requires frequent and regular
inspections of job sites, materials, and equipment by
competent persons
(https://www.ecfr.gov/current/title-29/section-1926.20); the
entered plan items set what is owed and how often, so the
board is read at a date the manager enters, nothing
preselected. Per site it counts occurrences due by then:
completed by then on time or late against the due date, open
overdue or due today, missed, and cancelled with reason; the
completion share is completed over counted minus cancelled,
in Decimal (undefined when that denominator is empty), with
the oldest overdue due date and the owners overdue by name.
Occurrences due after the entered date read upcoming while
open; a completion dated after it was open then. Completing,
marking missed, cancelling, or restoring an occurrence on
the plan screens moves the board.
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
        self.completed = 0
        self.on_time = 0
        self.late = 0
        self.open = 0
        self.overdue = 0
        self.due_today = 0
        self.missed = 0
        self.cancelled = 0
        self.upcoming = 0
        self.oldest_overdue = ""
        self.next_due = ""
        self.overdue_owners: dict[str, tuple[str, int]] = {}

    @property
    def share(self) -> str:
        return _share(self.completed, self.counted - self.cancelled)


class PlanBoardMixin(BoardCommonMixin):
    def _plan_board_sites(self, conn: Connection, asof: date | None) -> list[_Site]:
        sites: dict[int, _Site] = {}
        for row in conn.execute("SELECT id, name FROM sites ORDER BY name, id"):
            sites[int(row["id"])] = _Site(str(row["name"]))
        rows = conn.execute(
            "SELECT o.due_date, o.status, o.completed_date, "
            "i.site_id, i.owner, i.id AS item_id FROM plan_occurrences o "
            "JOIN plan_items i ON i.id = o.item_id "
            "ORDER BY o.due_date, o.id"
        ).fetchall()
        # First recorded spelling of an owner, by plan item order.
        owner_names: dict[str, str] = {}
        for row in sorted(rows, key=lambda r: int(r["item_id"])):
            owner_names.setdefault(identity_key(str(row["owner"])), str(row["owner"]))
        for row in rows:
            site = sites.get(int(row["site_id"]))
            if site is None:
                continue
            if asof is not None and row["due_date"] > asof.isoformat():
                if row["status"] == "open":
                    site.upcoming += 1
                    if not site.next_due or row["due_date"] < site.next_due:
                        site.next_due = row["due_date"]
                continue
            site.counted += 1
            completed_by = (
                row["status"] == "completed"
                and row["completed_date"]
                and (asof is None or row["completed_date"] <= asof.isoformat())
            )
            if completed_by:
                site.completed += 1
                if row["completed_date"] <= row["due_date"]:
                    site.on_time += 1
                else:
                    site.late += 1
            elif row["status"] == "missed":
                site.missed += 1
            elif row["status"] == "cancelled":
                site.cancelled += 1
            else:
                site.open += 1
                if asof is None:
                    continue
                if row["due_date"] < asof.isoformat():
                    site.overdue += 1
                    if not site.oldest_overdue or row["due_date"] < site.oldest_overdue:
                        site.oldest_overdue = row["due_date"]
                    # One owner respelled (case/spacing) is one
                    # overdue owner; first spelling stays its name.
                    owner = str(row["owner"])
                    key = identity_key(owner)
                    name, count = site.overdue_owners.get(key, (owner_names[key], 0))
                    site.overdue_owners[key] = (name, count + 1)
                elif row["due_date"] == asof.isoformat():
                    site.due_today += 1
        return sorted(sites.values(), key=lambda s: s.name)

    def _plan_board_asof(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Plan board",
            href="/plan-board",
        )

    def plan_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._plan_board_asof(q, csv_export=False)
        if bad is not None:
            return bad
        sites = self._plan_board_sites(conn, asof)
        counted = sum(s.counted for s in sites)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Plan board</h1>"
            "<p>Inspection-plan occurrences per site, from the "
            "<a href='/plan'>inspection plan</a>: occurrences due "
            "by the entered date read completed on time or late, "
            "open overdue or due today, missed, or cancelled, "
            "and open occurrences due later read upcoming. "
            "29 CFR 1926.20(b)(2) requires frequent and regular "
            "inspections by competent persons; the entered plan "
            "items set what is owed, so no frequency is assumed. "
            "Complete, mark missed, cancel, or restore an "
            "occurrence on the plan screens and the board "
            "moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which "
                "occurrences are overdue, due today, or upcoming "
                "then; no date is assumed.</p>"
                f"<div class='card'><b>sites: {len(sites)}</b>"
                f" · counted: {counted}</div>"
                + form
                + self._plan_board_table(sites, None)
            )
            return self.html("Plan board", body)
        with_counted = sum(1 for s in sites if s.counted)
        completed = sum(s.completed for s in sites)
        cancelled = sum(s.cancelled for s in sites)
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · with counted: {with_counted}"
            f" · without: {len(sites) - with_counted}"
            f" · counted: {counted}"
            f" · completed: {completed}"
            f" · on time: {sum(s.on_time for s in sites)}"
            f" · late: {sum(s.late for s in sites)}"
            f" · open: {sum(s.open for s in sites)}"
            f" · overdue: {sum(s.overdue for s in sites)}"
            f" · due today: {sum(s.due_today for s in sites)}"
            f" · missed: {sum(s.missed for s in sites)}"
            f" · cancelled: {cancelled}"
            f" · upcoming: {sum(s.upcoming for s in sites)}"
            f" · completion: {_share(completed, counted - cancelled)}"
            "</div>"
            + form
            + f"<p><a href='/plan-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._plan_board_table(sites, asof)
        )
        return self.html("Plan board", body)

    def _plan_board_table(self, sites: list[_Site], asof: date | None) -> str:
        rows = ""
        for site in sites:
            if site.counted == 0:
                state = "no counted occurrence"
            elif asof is None:
                state = "counted"
            elif site.overdue:
                days = (asof - date.fromisoformat(site.oldest_overdue)).days
                state = f"overdue, oldest {days} days"
            elif site.due_today:
                state = "due today"
            elif site.open:
                state = "open"
            else:
                state = "all recorded"
            owners = ", ".join(
                f"{esc(name)} ({count} overdue)"
                for name, count in sorted(site.overdue_owners.values())
            )
            if asof is None:
                counts = f"{site.counted} counted"
                share = "undefined"
            else:
                counts = (
                    f"{site.counted} counted · {site.completed} completed · "
                    f"{site.on_time} on time · {site.late} late · "
                    f"{site.open} open · {site.overdue} overdue · "
                    f"{site.due_today} due today · {site.missed} missed · "
                    f"{site.cancelled} cancelled · "
                    f"{site.upcoming} upcoming"
                )
                share = site.share
            rows += (
                f"<tr><td>{esc(site.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{esc(site.oldest_overdue)}</td>"
                f"<td>{esc(site.next_due)}</td>"
                f"<td>{owners}</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>State</th>"
            "<th>Occurrences</th><th>Completion</th>"
            "<th>Oldest overdue due</th><th>Next due</th>"
            "<th>Owners overdue</th></tr>" + rows + "</table>"
        )

    def plan_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._plan_board_asof(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        sites = self._plan_board_sites(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "site",
                "counted",
                "completed",
                "on_time",
                "late",
                "open",
                "overdue",
                "due_today",
                "missed",
                "cancelled",
                "upcoming",
                "completion",
                "oldest_overdue_due",
                "next_due",
                "owners_overdue",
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
                site.completed,
                site.on_time,
                site.late,
                site.open,
                site.overdue,
                site.due_today,
                site.missed,
                site.cancelled,
                site.upcoming,
                site.share,
                site.oldest_overdue,
                site.next_due,
                owners,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("plan-board.csv", out.getvalue())
