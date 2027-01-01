"""Lift director board: crane lift plans per lift director.

A view over the crane lift plan register, not a second register.
29 CFR 1926.1417(c)(1) requires the rated capacities (load
charts) be readily available in the cab; 1926.1417(o)(1) forbids
operating in excess of the rated capacity; 1926.1417(o)(3)
requires the load weight be verified from a recognised source
or calculation, or by trial hoist where it exceeds 75 percent
of the maximum rated capacity at the longest radius
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1417)
(README, Crane lift plans). No paragraph sets a critical-lift
threshold or a lift director quota, so critical follows the
threshold percent the manager entered for each plan, exactly as
on the register, the lift director is read as recorded in
approved_by, and the board is read at a date the manager
enters; nothing is assumed or preselected. Per lift director
the board names the live approved plans at that date split
approved and completed from the approved and completed dates
(so a completion after the date enters no completed count
then), the critical and above-75-percent plans, the plans
past their planned date and not completed by then with the
oldest named, the pending pre-lift checklist items as they
stand now on plans not completed by then (the completion
gate), the cranes, sites and operators touched, the highest
percent of chart, and the completed share in Decimal
(undefined when the director has no live approved plan then).
Withdrawn plans and plans approved after the entered date are
counted apart and enter no live count; a director with no live
approved plan by then is named, and an unapproved plan belongs
to no director. Planning, approving, checking, completing,
correcting, withdrawing, or restoring a plan on the lift
screens moves the board.
"""

import csv
import io
from datetime import date
from decimal import Decimal
from urllib.parse import quote

from ..importing_common import identity_key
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


class _Director:
    def __init__(self, name: str) -> None:
        self.name = name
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
        self.operators: set[str] = set()
        self.oldest_id = ""
        self.oldest_pk = 0
        self.oldest_planned = ""
        self.oldest_days = 0
        self.highest_id = ""
        self.highest_pk = 0
        self.highest_pct = Decimal(0)

    @property
    def live(self) -> int:
        return self.approved + self.completed


class LiftDirectorBoardMixin(BoardCommonMixin):
    def _lift_director_board_rows(
        self, conn: Connection, asof: date
    ) -> list[_Director]:
        directors: dict[str, _Director] = {}
        rows = conn.execute(
            "SELECT * FROM lift_plans WHERE approved_by<>'' ORDER BY approved_date, id"
        ).fetchall()
        day = asof.isoformat()
        for plan in rows:
            name = str(plan["approved_by"])
            # One director respelled (case/spacing) is one board
            # row, named as first recorded; never two splitting
            # the counts.
            director = directors.get(identity_key(name))
            if director is None:
                director = _Director(name)
                directors[identity_key(name)] = director
            if plan["approved_date"] > day:
                director.after += 1
                continue
            if plan["withdrawn"]:
                director.withdrawn += 1
                continue
            if plan["completed_date"] and plan["completed_date"] <= day:
                director.completed += 1
                status = "completed"
            else:
                director.approved += 1
                status = "approved"
            if lift_critical(plan):
                director.critical += 1
            if lift_ratio(plan) > Decimal(75):
                director.above += 1
            director.cranes.add(identity_key(str(plan["crane"])))
            director.sites.add(int(plan["site_id"]))
            director.operators.add(identity_key(str(plan["operator"])))
            pct = lift_percent(plan)
            if pct > director.highest_pct:
                director.highest_pct = pct
                director.highest_id = str(plan["plan_id"])
                director.highest_pk = int(plan["id"])
            if status != "completed":
                director.pending += int(
                    conn.execute(
                        "SELECT COUNT(*) FROM lift_checklist_items "
                        "WHERE plan_pk=? AND withdrawn=0 "
                        "AND status='pending'",
                        (plan["id"],),
                    ).fetchone()[0]
                )
                if plan["planned_date"] < day:
                    director.past += 1
                    days = (asof - date.fromisoformat(plan["planned_date"])).days
                    if days > director.oldest_days:
                        director.oldest_days = days
                        director.oldest_id = str(plan["plan_id"])
                        director.oldest_pk = int(plan["id"])
                        director.oldest_planned = str(plan["planned_date"])
        return list(directors.values())

    def _lift_director_board_asof(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Lift director board",
            href="/lift-director-board",
        )

    def lift_director_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._lift_director_board_asof(q, csv_export=False)
        if bad is not None:
            return bad
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Lift director board</h1>"
            "<p>Crane lift plans per lift director as recorded, "
            "from the <a href='/lifts'>crane lift plan register</a>: "
            "live approved plans by status at the date you enter, "
            "the critical plans by the threshold entered for each "
            "plan, the plans above 75 percent of chart, the "
            "plans past their planned date and not completed, "
            "the pending pre-lift checklist items, the cranes, "
            "sites and operators touched, and the completed "
            "share. No threshold, quota, or date is assumed; "
            "plan, approve, check, complete, correct, withdraw, "
            "or restore a plan on the lift screens and the board "
            "moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which "
                "approved plans are approved, completed, critical, "
                "or past their planned date; no date is assumed.</p>" + form
            )
            return self.html("Lift director board", body)
        directors = self._lift_director_board_rows(conn, asof)
        live = sum(d.live for d in directors)
        completed = sum(d.completed for d in directors)
        summary = (
            f"<div class='card'><b>lift directors: {len(directors)}</b>"
            f" · live plans: {live}"
            f" · approved: {sum(d.approved for d in directors)}"
            f" · completed: {completed}"
            f" · critical: {sum(d.critical for d in directors)}"
            f" · above 75 percent: {sum(d.above for d in directors)}"
            f" · past planned date: {sum(d.past for d in directors)}"
            f" · pending checklist items: {sum(d.pending for d in directors)}"
            f" · withdrawn: {sum(d.withdrawn for d in directors)}"
            f" · approved after as-of: {sum(d.after for d in directors)}"
            f" · completed share: {_share(completed, live)}</div>"
        )
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/lift-director-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._lift_director_board_table(directors)
        )
        return self.html("Lift director board", body)

    def _lift_director_board_table(self, directors: list[_Director]) -> str:
        rows = ""
        for director in directors:
            name = esc(director.name)
            if not director.live:
                rows += (
                    f"<tr><td>{name}</td>"
                    "<td>no live approved plan by then</td><td></td>"
                    "<td>undefined</td>"
                    f"<td>{director.withdrawn} withdrawn · "
                    f"{director.after} approved after as-of</td></tr>"
                )
                continue
            oldest = ""
            if director.oldest_id:
                oldest = (
                    f" · oldest <a href='/lifts/{director.oldest_pk}'>"
                    f"{esc(director.oldest_id)}</a> planned "
                    f"{director.oldest_planned}, past planned date "
                    f"{director.oldest_days} days"
                )
            rows += (
                f"<tr><td>{name}</td>"
                f"<td>{director.live} live · approved {director.approved} · "
                f"completed {director.completed} · "
                f"critical {director.critical} · "
                f"above 75 percent {director.above} · "
                f"pending checklist items {director.pending} · "
                f"{len(director.cranes)} cranes · "
                f"{len(director.sites)} sites · "
                f"{len(director.operators)} operators · "
                f"highest <a href='/lifts/{director.highest_pk}'>"
                f"{esc(director.highest_id)}</a> "
                f"{percent_text(director.highest_pct)} of chart</td>"
                f"<td>past planned date {director.past}{oldest}</td>"
                f"<td>{_share(director.completed, director.live)}</td>"
                f"<td>{director.withdrawn} withdrawn · "
                f"{director.after} approved after as-of</td></tr>"
            )
        return (
            "<table><tr><th>Lift director</th><th>Lift plans</th>"
            "<th>Planned date</th><th>Completed share</th>"
            "<th>Counted apart</th></tr>" + rows + "</table>"
        )

    def lift_director_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._lift_director_board_asof(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        directors = self._lift_director_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "lift_director",
                "live_plans",
                "approved",
                "completed",
                "critical",
                "above_75_percent",
                "past_planned_date",
                "pending_checklist_items",
                "cranes",
                "sites",
                "operators",
                "completed_share",
                "oldest_past_plan",
                "oldest_planned_date",
                "oldest_past_days",
                "highest_plan",
                "highest_percent_of_chart",
                "withdrawn",
                "approved_after_asof",
            ]
        )
        for director in directors:
            writer.writerow(
                [
                    _csv_cell(v)
                    for v in [
                        asof.isoformat(),
                        director.name,
                        director.live,
                        director.approved,
                        director.completed,
                        director.critical,
                        director.above,
                        director.past,
                        director.pending,
                        len(director.cranes),
                        len(director.sites),
                        len(director.operators),
                        _share(director.completed, director.live),
                        director.oldest_id,
                        director.oldest_planned,
                        director.oldest_days if director.oldest_id else "",
                        director.highest_id,
                        f"{percent_text(director.highest_pct)}"
                        if director.highest_id
                        else "",
                        director.withdrawn,
                        director.after,
                    ]
                ]
            )
        return self.download("lift-director-board.csv", out.getvalue())
