"""Operator board: crane lift plans per operator at a date.

A view over the crane lift plan register, not a second register.
29 CFR 1926.1417(c)(1) requires the rated capacities (load
charts) be readily available in the cab; 1926.1417(o)(1) forbids
operating in excess of the rated capacity; 1926.1417(o)(3)
requires the load weight be verified from a recognised source
or calculation, or by trial hoist where it exceeds 75 percent
of the maximum rated capacity at the longest radius
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1417)
(README, Crane lift plans). No paragraph sets a critical-lift
threshold or an operator quota, so critical follows the
threshold percent the manager entered for each plan, exactly as
on the register, the operator is read as recorded, and the
board is read at a date the manager enters; nothing is assumed
or preselected. Per operator the board names the live plans by
status at that date (planned, approved, completed, from the
planned, approved and completed dates, so an approval or
completion after the date enters no count then), the critical
and above-75-percent plans, the plans past their planned date
and not completed by then with the oldest named, the pending
pre-lift checklist items as they stand now on plans not
completed by then (the completion gate), the cranes and sites
touched, the highest percent of chart, and the completed share
in Decimal (undefined when the operator has no live plan then).
Withdrawn plans and plans planned after the entered date are
counted apart and enter no live count; an operator with no live
plan by then is named. Planning, approving, checking,
completing, correcting, withdrawing, or restoring a plan on the
lift screens moves the board.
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


class _Operator:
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
        self.cranes: set[str] = set()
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


class OperatorBoardMixin(BoardCommonMixin):
    def _operator_board_rows(self, conn: Connection, asof: date) -> list[_Operator]:
        operators: dict[str, _Operator] = {}
        rows = conn.execute(
            "SELECT * FROM lift_plans ORDER BY planned_date, id"
        ).fetchall()
        day = asof.isoformat()
        for plan in rows:
            name = str(plan["operator"])
            operator = operators.get(name)
            if operator is None:
                operator = _Operator(name)
                operators[name] = operator
            if plan["planned_date"] > day:
                operator.after += 1
                continue
            if plan["withdrawn"]:
                operator.withdrawn += 1
                continue
            if plan["completed_date"] and plan["completed_date"] <= day:
                operator.completed += 1
                status = "completed"
            elif plan["approved_date"] and plan["approved_date"] <= day:
                operator.approved += 1
                status = "approved"
            else:
                operator.planned += 1
                status = "planned"
            if lift_critical(plan):
                operator.critical += 1
            if lift_ratio(plan) > Decimal(75):
                operator.above += 1
            operator.cranes.add(str(plan["crane"]))
            operator.sites.add(int(plan["site_id"]))
            pct = lift_percent(plan)
            if pct > operator.highest_pct:
                operator.highest_pct = pct
                operator.highest_id = str(plan["plan_id"])
                operator.highest_pk = int(plan["id"])
            if status != "completed":
                operator.pending += int(
                    conn.execute(
                        "SELECT COUNT(*) FROM lift_checklist_items "
                        "WHERE plan_pk=? AND withdrawn=0 "
                        "AND status='pending'",
                        (plan["id"],),
                    ).fetchone()[0]
                )
                if plan["planned_date"] < day:
                    operator.past += 1
                    days = (asof - date.fromisoformat(plan["planned_date"])).days
                    if days > operator.oldest_days:
                        operator.oldest_days = days
                        operator.oldest_id = str(plan["plan_id"])
                        operator.oldest_pk = int(plan["id"])
                        operator.oldest_planned = str(plan["planned_date"])
        return list(operators.values())

    def _operator_board_asof(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Operator board",
            href="/operator-board",
        )

    def operator_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._operator_board_asof(q, csv_export=False)
        if bad is not None:
            return bad
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Operator board</h1>"
            "<p>Crane lift plans per operator as recorded, from "
            "the <a href='/lifts'>crane lift plan register</a>: "
            "live plans by status at the date you enter, the "
            "critical plans by the threshold entered for each "
            "plan, the plans above 75 percent of chart, the "
            "plans past their planned date and not completed, "
            "the pending pre-lift checklist items, the cranes "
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
            return self.html("Operator board", body)
        operators = self._operator_board_rows(conn, asof)
        live = sum(o.live for o in operators)
        completed = sum(o.completed for o in operators)
        summary = (
            f"<div class='card'><b>operators: {len(operators)}</b>"
            f" · live plans: {live}"
            f" · planned: {sum(o.planned for o in operators)}"
            f" · approved: {sum(o.approved for o in operators)}"
            f" · completed: {completed}"
            f" · critical: {sum(o.critical for o in operators)}"
            f" · above 75 percent: {sum(o.above for o in operators)}"
            f" · past planned date: {sum(o.past for o in operators)}"
            f" · pending checklist items: {sum(o.pending for o in operators)}"
            f" · withdrawn: {sum(o.withdrawn for o in operators)}"
            f" · planned after as-of: {sum(o.after for o in operators)}"
            f" · completed share: {_share(completed, live)}</div>"
        )
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/operator-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._operator_board_table(operators)
        )
        return self.html("Operator board", body)

    def _operator_board_table(self, operators: list[_Operator]) -> str:
        rows = ""
        for operator in operators:
            name = esc(operator.name) if operator.name else "not recorded"
            if not operator.live:
                rows += (
                    f"<tr><td>{name}</td>"
                    "<td>no live plan by then</td><td></td>"
                    "<td>undefined</td>"
                    f"<td>{operator.withdrawn} withdrawn · "
                    f"{operator.after} planned after as-of</td></tr>"
                )
                continue
            oldest = ""
            if operator.oldest_id:
                oldest = (
                    f" · oldest <a href='/lifts/{operator.oldest_pk}'>"
                    f"{esc(operator.oldest_id)}</a> planned "
                    f"{operator.oldest_planned}, past planned date "
                    f"{operator.oldest_days} days"
                )
            rows += (
                f"<tr><td>{name}</td>"
                f"<td>{operator.live} live · planned {operator.planned} · "
                f"approved {operator.approved} · "
                f"completed {operator.completed} · "
                f"critical {operator.critical} · "
                f"above 75 percent {operator.above} · "
                f"pending checklist items {operator.pending} · "
                f"{len(operator.cranes)} cranes · "
                f"{len(operator.sites)} sites · "
                f"highest <a href='/lifts/{operator.highest_pk}'>"
                f"{esc(operator.highest_id)}</a> "
                f"{percent_text(operator.highest_pct)} of chart</td>"
                f"<td>past planned date {operator.past}{oldest}</td>"
                f"<td>{_share(operator.completed, operator.live)}</td>"
                f"<td>{operator.withdrawn} withdrawn · "
                f"{operator.after} planned after as-of</td></tr>"
            )
        return (
            "<table><tr><th>Operator</th><th>Lift plans</th>"
            "<th>Planned date</th><th>Completed share</th>"
            "<th>Counted apart</th></tr>" + rows + "</table>"
        )

    def operator_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._operator_board_asof(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        operators = self._operator_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "operator",
                "live_plans",
                "planned",
                "approved",
                "completed",
                "critical",
                "above_75_percent",
                "past_planned_date",
                "pending_checklist_items",
                "cranes",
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
        for operator in operators:
            writer.writerow(
                [
                    _csv_cell(v)
                    for v in [
                        asof.isoformat(),
                        operator.name if operator.name else "not recorded",
                        operator.live,
                        operator.planned,
                        operator.approved,
                        operator.completed,
                        operator.critical,
                        operator.above,
                        operator.past,
                        operator.pending,
                        len(operator.cranes),
                        len(operator.sites),
                        _share(operator.completed, operator.live),
                        operator.oldest_id,
                        operator.oldest_planned,
                        operator.oldest_days if operator.oldest_id else "",
                        operator.highest_id,
                        f"{percent_text(operator.highest_pct)}"
                        if operator.highest_id
                        else "",
                        operator.withdrawn,
                        operator.after,
                    ]
                ]
            )
        return self.download("operator-board.csv", out.getvalue())
