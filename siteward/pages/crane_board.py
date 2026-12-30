"""Crane board: crane lift plans per crane at a date.

A view over the crane lift plan register, not a second register.
29 CFR 1926.1417(c)(1) requires the rated capacities (load
charts) be readily available in the cab; 1926.1417(o)(1) forbids
operating in excess of the rated capacity; 1926.1417(o)(3)
requires the load weight be verified from a recognised source
or calculation, or by trial hoist where it exceeds 75 percent
of the maximum rated capacity at the longest radius
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1417)
(README, Crane lift plans). No paragraph sets a critical-lift
threshold or a crane quota, so critical follows the threshold
percent the manager entered for each plan, exactly as on the
register, the crane is read as recorded, and the board is read
at a date the manager enters; nothing is assumed or
preselected. Per crane the board names the live plans by
status at that date (planned, approved, completed, from the
planned, approved and completed dates, so an approval or
completion after the date enters no count then), the critical
and above-75-percent plans, the plans past their planned date
and not completed by then with the oldest named, the pending
pre-lift checklist items as they stand now on plans not
completed by then (the completion gate), the operators and
sites touched, the highest percent of chart, and the completed
share in Decimal (undefined when the crane has no live plan
then). Withdrawn plans and plans planned after the entered
date are counted apart and enter no live count; a crane with
no live plan by then is named. Planning, approving, checking,
completing, correcting, withdrawing, or restoring a plan on
the lift screens moves the board.
"""

import csv
import io
from datetime import date
from decimal import Decimal
from urllib.parse import quote

from .boards_common import BoardCommonMixin
from .boards_common import share as _crane_share
from .committee import _csv_cell
from .common import Connection, Fields, Files, Response, esc
from .lifts_actions import (
    lift_critical,
    lift_percent,
    lift_ratio,
    percent_text,
)


class _Crane:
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
        self.operators: set[str] = set()
        self.sites: set[int] = set()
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


class CraneBoardMixin(BoardCommonMixin):
    def _crane_board_rows(self, conn: Connection, asof: date) -> list[_Crane]:
        cranes: dict[str, _Crane] = {}
        rows = conn.execute(
            "SELECT * FROM lift_plans ORDER BY planned_date, id"
        ).fetchall()
        day = asof.isoformat()
        for plan in rows:
            name = str(plan["crane"])
            crane = cranes.get(name)
            if crane is None:
                crane = _Crane(name)
                cranes[name] = crane
            if plan["planned_date"] > day:
                crane.after += 1
                continue
            if plan["withdrawn"]:
                crane.withdrawn += 1
                continue
            if plan["completed_date"] and plan["completed_date"] <= day:
                crane.completed += 1
                status = "completed"
            elif plan["approved_date"] and plan["approved_date"] <= day:
                crane.approved += 1
                status = "approved"
            else:
                crane.planned += 1
                status = "planned"
            if lift_critical(plan):
                crane.critical += 1
            if lift_ratio(plan) > Decimal(75):
                crane.above += 1
            crane.operators.add(str(plan["operator"]))
            crane.sites.add(int(plan["site_id"]))
            pct = lift_percent(plan)
            if pct > crane.highest_pct:
                crane.highest_pct = pct
                crane.highest_id = str(plan["plan_id"])
                crane.highest_pk = int(plan["id"])
            if status != "completed":
                crane.pending += int(
                    conn.execute(
                        "SELECT COUNT(*) FROM lift_checklist_items "
                        "WHERE plan_pk=? AND withdrawn=0 "
                        "AND status='pending'",
                        (plan["id"],),
                    ).fetchone()[0]
                )
                if plan["planned_date"] < day:
                    crane.past += 1
                    days = (asof - date.fromisoformat(plan["planned_date"])).days
                    if days > crane.oldest_days:
                        crane.oldest_days = days
                        crane.oldest_id = str(plan["plan_id"])
                        crane.oldest_pk = int(plan["id"])
                        crane.oldest_planned = str(plan["planned_date"])
        return list(cranes.values())

    def _crane_board_asof(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Crane board",
            href="/crane-board",
        )

    def crane_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._crane_board_asof(q, csv_export=False)
        if bad is not None:
            return bad
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Crane board</h1>"
            "<p>Crane lift plans per crane as recorded, from "
            "the <a href='/lifts'>crane lift plan register</a>: "
            "live plans by status at the date you enter, the "
            "critical plans by the threshold entered for each "
            "plan, the plans above 75 percent of chart, the "
            "plans past their planned date and not completed, "
            "the pending pre-lift checklist items, the operators "
            "and sites touched, and the completed share. No "
            "threshold, quota, or date is assumed; plan, "
            "approve, check, complete, correct, withdraw, or "
            "restore a plan on the lift screens and the board "
            "moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which "
                "plans are planned, approved, completed, critical, "
                "or past their planned date; no date is assumed.</p>" + form
            )
            return self.html("Crane board", body)
        cranes = self._crane_board_rows(conn, asof)
        live = sum(c.live for c in cranes)
        completed = sum(c.completed for c in cranes)
        summary = (
            f"<div class='card'><b>cranes: {len(cranes)}</b>"
            f" · live plans: {live}"
            f" · planned: {sum(c.planned for c in cranes)}"
            f" · approved: {sum(c.approved for c in cranes)}"
            f" · completed: {completed}"
            f" · critical: {sum(c.critical for c in cranes)}"
            f" · above 75 percent: {sum(c.above for c in cranes)}"
            f" · past planned date: {sum(c.past for c in cranes)}"
            f" · pending checklist items: {sum(c.pending for c in cranes)}"
            f" · withdrawn: {sum(c.withdrawn for c in cranes)}"
            f" · planned after as-of: {sum(c.after for c in cranes)}"
            f" · completed share: {_crane_share(completed, live)}</div>"
        )
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/crane-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._crane_board_table(cranes)
        )
        return self.html("Crane board", body)

    def _crane_board_table(self, cranes: list[_Crane]) -> str:
        rows = ""
        for crane in cranes:
            name = esc(crane.name) if crane.name else "not recorded"
            if not crane.live:
                rows += (
                    f"<tr><td>{name}</td>"
                    "<td>no live plan by then</td><td></td>"
                    "<td>undefined</td>"
                    f"<td>{crane.withdrawn} withdrawn · "
                    f"{crane.after} planned after as-of</td></tr>"
                )
                continue
            oldest = ""
            if crane.oldest_id:
                oldest = (
                    f" · oldest <a href='/lifts/{crane.oldest_pk}'>"
                    f"{esc(crane.oldest_id)}</a> planned "
                    f"{crane.oldest_planned}, past planned date "
                    f"{crane.oldest_days} days"
                )
            rows += (
                f"<tr><td>{name}</td>"
                f"<td>{crane.live} live · planned {crane.planned} · "
                f"approved {crane.approved} · "
                f"completed {crane.completed} · "
                f"critical {crane.critical} · "
                f"above 75 percent {crane.above} · "
                f"pending checklist items {crane.pending} · "
                f"{len(crane.operators)} operators · "
                f"{len(crane.sites)} sites · "
                f"highest <a href='/lifts/{crane.highest_pk}'>"
                f"{esc(crane.highest_id)}</a> "
                f"{percent_text(crane.highest_pct)} of chart</td>"
                f"<td>past planned date {crane.past}{oldest}</td>"
                f"<td>{_crane_share(crane.completed, crane.live)}</td>"
                f"<td>{crane.withdrawn} withdrawn · "
                f"{crane.after} planned after as-of</td></tr>"
            )
        return (
            "<table><tr><th>Crane</th><th>Lift plans</th>"
            "<th>Planned date</th><th>Completed share</th>"
            "<th>Counted apart</th></tr>" + rows + "</table>"
        )

    def crane_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._crane_board_asof(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        cranes = self._crane_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "crane",
                "live_plans",
                "planned",
                "approved",
                "completed",
                "critical",
                "above_75_percent",
                "past_planned_date",
                "pending_checklist_items",
                "operators",
                "sites",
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
        for crane in cranes:
            writer.writerow(
                [
                    _csv_cell(v)
                    for v in [
                        asof.isoformat(),
                        crane.name if crane.name else "not recorded",
                        crane.live,
                        crane.planned,
                        crane.approved,
                        crane.completed,
                        crane.critical,
                        crane.above,
                        crane.past,
                        crane.pending,
                        len(crane.operators),
                        len(crane.sites),
                        _crane_share(crane.completed, crane.live),
                        crane.oldest_id,
                        crane.oldest_planned,
                        crane.oldest_days if crane.oldest_id else "",
                        crane.highest_id,
                        f"{percent_text(crane.highest_pct)}"
                        if crane.highest_id
                        else "",
                        crane.withdrawn,
                        crane.after,
                    ]
                ]
            )
        return self.download("crane-board.csv", out.getvalue())
