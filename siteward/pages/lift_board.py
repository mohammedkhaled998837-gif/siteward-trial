"""Lift board: crane lift plans per site at an entered date.

A view over the crane lift plan register, not a second register.
29 CFR 1926.1417(c)(1) requires the rated capacities (load
charts) be readily available in the cab; 1926.1417(o)(1) forbids
operating in excess of the rated capacity; 1926.1417(o)(3)
requires the load weight be verified from a recognised source
or calculation, or by trial hoist where it exceeds 75 percent
of the maximum rated capacity at the longest radius
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1417).
No paragraph sets a critical-lift threshold, so critical follows
the threshold percent the manager entered for each plan, exactly
as on the register, and the board is read at a date the manager
enters; nothing is assumed or preselected. Per site the board
names the live plans by status at that date (planned, approved,
completed, from the planned, approved and completed dates, so
an approval or completion after the date enters no count then),
the critical and above-75-percent plans, the plans past their
planned date and not completed by then with the oldest named,
the pending pre-lift checklist items as they stand now on plans
not completed by then (the completion gate), the highest
percent of chart, and the completed share in Decimal (undefined
when the site has no live plan then). Sites with no live plan
are named, never hidden; withdrawn plans are counted apart, and
plans planned after the entered date enter no live count.
Planning, approving, checking, completing, correcting,
withdrawing, or restoring a plan on the lift screens moves the
board.
"""

import csv
import io
from datetime import date
from decimal import Decimal
from urllib.parse import quote

from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .committee import _csv_cell
from .common import Connection, Fields, Files, Response, esc
from .lifts_actions import (
    lift_critical,
    lift_percent,
    lift_ratio,
    percent_text,
)


class _Site:
    def __init__(self, name: str) -> None:
        self.name = name
        self.planned = 0
        self.approved = 0
        self.completed = 0
        self.critical = 0
        self.above = 0
        self.past = 0
        self.pending = 0
        self.withdrawn = 0
        self.after = 0
        self.oldest_id = ""
        self.oldest_pk = 0
        self.oldest_planned = ""
        self.oldest_days = 0
        self.highest_id = ""
        self.highest_pk = 0
        self.highest_pct = Decimal(0)

    @property
    def live(self) -> int:
        return self.planned + self.approved + self.completed


class LiftBoardMixin(BoardCommonMixin):
    def _lift_board_sites(self, conn: Connection, asof: date) -> list[_Site]:
        sites: dict[int, _Site] = {}
        for row in conn.execute("SELECT id, name FROM sites ORDER BY name, id"):
            sites[int(row["id"])] = _Site(str(row["name"]))
        rows = conn.execute(
            "SELECT * FROM lift_plans ORDER BY planned_date, id"
        ).fetchall()
        day = asof.isoformat()
        for plan in rows:
            site = sites.get(int(plan["site_id"]))
            if site is None:
                continue
            if plan["planned_date"] > day:
                site.after += 1
                continue
            if plan["withdrawn"]:
                site.withdrawn += 1
                continue
            if plan["completed_date"] and plan["completed_date"] <= day:
                site.completed += 1
                status = "completed"
            elif plan["approved_date"] and plan["approved_date"] <= day:
                site.approved += 1
                status = "approved"
            else:
                site.planned += 1
                status = "planned"
            if lift_critical(plan):
                site.critical += 1
            if lift_ratio(plan) > Decimal(75):
                site.above += 1
            pct = lift_percent(plan)
            if pct > site.highest_pct:
                site.highest_pct = pct
                site.highest_id = str(plan["plan_id"])
                site.highest_pk = int(plan["id"])
            if status != "completed":
                site.pending += int(
                    conn.execute(
                        "SELECT COUNT(*) FROM lift_checklist_items "
                        "WHERE plan_pk=? AND withdrawn=0 "
                        "AND status='pending'",
                        (plan["id"],),
                    ).fetchone()[0]
                )
                if plan["planned_date"] < day:
                    site.past += 1
                    days = (asof - date.fromisoformat(plan["planned_date"])).days
                    if days > site.oldest_days:
                        site.oldest_days = days
                        site.oldest_id = str(plan["plan_id"])
                        site.oldest_pk = int(plan["id"])
                        site.oldest_planned = str(plan["planned_date"])
        return sorted(sites.values(), key=lambda s: s.name)

    def _lift_board_asof(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Lift board",
            href="/lift-board",
        )

    def lift_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._lift_board_asof(q, csv_export=False)
        if bad is not None:
            return bad
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Lift board</h1>"
            "<p>Crane lift plans per site, from the "
            "<a href='/lifts'>crane lift plan register</a>: live "
            "plans by status at the date you enter, the critical "
            "plans by the threshold entered for each plan, the "
            "plans above 75 percent of chart, the plans past "
            "their planned date and not completed, the pending "
            "pre-lift checklist items, and the completed share. "
            "No threshold or date is assumed; plan, approve, "
            "check, complete, correct, withdraw, or restore a "
            "plan on the lift screens and the board moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which "
                "plans are planned, approved, completed, critical, "
                "or past their planned date; no date is assumed.</p>" + form
            )
            return self.html("Lift board", body)
        sites = self._lift_board_sites(conn, asof)
        with_live = sum(1 for s in sites if s.live)
        live = sum(s.live for s in sites)
        completed = sum(s.completed for s in sites)
        summary = (
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · with live plan: {with_live}"
            f" · no live plan: {len(sites) - with_live}"
            f" · live plans: {live}"
            f" · planned: {sum(s.planned for s in sites)}"
            f" · approved: {sum(s.approved for s in sites)}"
            f" · completed: {completed}"
            f" · critical: {sum(s.critical for s in sites)}"
            f" · above 75 percent: {sum(s.above for s in sites)}"
            f" · past planned date: {sum(s.past for s in sites)}"
            f" · pending checklist items: {sum(s.pending for s in sites)}"
            f" · withdrawn: {sum(s.withdrawn for s in sites)}"
            f" · planned after as-of: {sum(s.after for s in sites)}"
            f" · completed share: {_share(completed, live)}</div>"
        )
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/lift-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._lift_board_table(sites)
        )
        return self.html("Lift board", body)

    def _lift_board_table(self, sites: list[_Site]) -> str:
        rows = ""
        for site in sites:
            if not site.live:
                rows += (
                    f"<tr><td>{esc(site.name)}</td>"
                    "<td>no live plan</td><td></td>"
                    "<td>undefined</td>"
                    f"<td>{site.withdrawn} withdrawn · "
                    f"{site.after} planned after as-of</td></tr>"
                )
                continue
            oldest = ""
            if site.oldest_id:
                oldest = (
                    f" · oldest <a href='/lifts/{site.oldest_pk}'>"
                    f"{esc(site.oldest_id)}</a> planned "
                    f"{site.oldest_planned}, past planned date "
                    f"{site.oldest_days} days"
                )
            rows += (
                f"<tr><td>{esc(site.name)}</td>"
                f"<td>{site.live} live · planned {site.planned} · "
                f"approved {site.approved} · completed {site.completed} · "
                f"critical {site.critical} · "
                f"above 75 percent {site.above} · "
                f"pending checklist items {site.pending} · "
                f"highest <a href='/lifts/{site.highest_pk}'>"
                f"{esc(site.highest_id)}</a> {percent_text(site.highest_pct)} "
                "of chart</td>"
                f"<td>past planned date {site.past}{oldest}</td>"
                f"<td>{_share(site.completed, site.live)}</td>"
                f"<td>{site.withdrawn} withdrawn · "
                f"{site.after} planned after as-of</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>Lift plans</th>"
            "<th>Planned date</th><th>Completed share</th>"
            "<th>Counted apart</th></tr>" + rows + "</table>"
        )

    def lift_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._lift_board_asof(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        sites = self._lift_board_sites(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "site",
                "live_plans",
                "planned",
                "approved",
                "completed",
                "critical",
                "above_75_percent",
                "past_planned_date",
                "pending_checklist_items",
                "completed_share",
                "oldest_past_plan",
                "oldest_planned_date",
                "oldest_past_days",
                "highest_plan",
                "highest_percent_of_chart",
                "withdrawn",
                "planned_after_asof",
            ]
        )
        for site in sites:
            writer.writerow(
                [
                    _csv_cell(v)
                    for v in [
                        asof.isoformat(),
                        site.name,
                        site.live,
                        site.planned,
                        site.approved,
                        site.completed,
                        site.critical,
                        site.above,
                        site.past,
                        site.pending,
                        _share(site.completed, site.live),
                        site.oldest_id,
                        site.oldest_planned,
                        site.oldest_days if site.oldest_id else "",
                        site.highest_id,
                        f"{percent_text(site.highest_pct)}" if site.highest_id else "",
                        site.withdrawn,
                        site.after,
                    ]
                ]
            )
        return self.download("lift-board.csv", out.getvalue())
