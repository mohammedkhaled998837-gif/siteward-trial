"""Page, aggregation and table shared by the operator and crane boards.

Both boards read the same crane lift plan register at an
entered date and differ only in the grouping column (operator
or crane) and the peer column counted beside it (cranes per
operator, operators per crane). The counting itself — status
at the date, critical and above-75-percent plans, pending
checklist items, oldest past-planned plan, highest percent of
chart, withdrawn and planned-after counted apart — is one
implementation here, so the two boards cannot drift apart.
An operator or crane typed respelled (case or spacing) is
the same one and counts once under the first recorded
spelling, on both boards and in the peer counts.
"""

import csv
import io
from datetime import date
from decimal import Decimal
from urllib.parse import quote

from ..importing_common import identity_key
from .boards_common import BoardCommonMixin, share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell as _csv_cell
from .lifts_actions import lift_critical, lift_percent, lift_ratio, percent_text


class LiftBoardGroup:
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
        self.peers: set[str] = set()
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


def lift_board_rows(
    conn: Connection, asof: date, *, group_column: str, peer_column: str
) -> list[LiftBoardGroup]:
    groups: dict[str, LiftBoardGroup] = {}
    rows = conn.execute("SELECT * FROM lift_plans ORDER BY planned_date, id").fetchall()
    day = asof.isoformat()
    for plan in rows:
        name = str(plan[group_column])
        group = groups.get(identity_key(name))
        if group is None:
            group = LiftBoardGroup(name)
            groups[identity_key(name)] = group
        if plan["planned_date"] > day:
            group.after += 1
            continue
        if plan["withdrawn"]:
            group.withdrawn += 1
            continue
        if plan["completed_date"] and plan["completed_date"] <= day:
            group.completed += 1
            status = "completed"
        elif plan["approved_date"] and plan["approved_date"] <= day:
            group.approved += 1
            status = "approved"
        else:
            group.planned += 1
            status = "planned"
        if lift_critical(plan):
            group.critical += 1
        if lift_ratio(plan) > Decimal(75):
            group.above += 1
        group.peers.add(identity_key(str(plan[peer_column])))
        group.sites.add(int(plan["site_id"]))
        pct = lift_percent(plan)
        if pct > group.highest_pct:
            group.highest_pct = pct
            group.highest_id = str(plan["plan_id"])
            group.highest_pk = int(plan["id"])
        if status != "completed":
            group.pending += int(
                conn.execute(
                    "SELECT COUNT(*) FROM lift_checklist_items "
                    "WHERE plan_pk=? AND withdrawn=0 "
                    "AND status='pending'",
                    (plan["id"],),
                ).fetchone()[0]
            )
            if plan["planned_date"] < day:
                group.past += 1
                days = (asof - date.fromisoformat(plan["planned_date"])).days
                if days > group.oldest_days:
                    group.oldest_days = days
                    group.oldest_id = str(plan["plan_id"])
                    group.oldest_pk = int(plan["id"])
                    group.oldest_planned = str(plan["planned_date"])
    return list(groups.values())


def lift_board_table(
    groups: list[LiftBoardGroup], *, group_heading: str, peer_label: str
) -> str:
    rows = ""
    for group in groups:
        name = esc(group.name) if group.name else "not recorded"
        if not group.live:
            rows += (
                f"<tr><td>{name}</td>"
                "<td>no live plan by then</td><td></td>"
                "<td>undefined</td>"
                f"<td>{group.withdrawn} withdrawn · "
                f"{group.after} planned after as-of</td></tr>"
            )
            continue
        oldest = ""
        if group.oldest_id:
            oldest = (
                f" · oldest <a href='/lifts/{group.oldest_pk}'>"
                f"{esc(group.oldest_id)}</a> planned "
                f"{group.oldest_planned}, past planned date "
                f"{group.oldest_days} days"
            )
        rows += (
            f"<tr><td>{name}</td>"
            f"<td>{group.live} live · planned {group.planned} · "
            f"approved {group.approved} · "
            f"completed {group.completed} · "
            f"critical {group.critical} · "
            f"above 75 percent {group.above} · "
            f"pending checklist items {group.pending} · "
            f"{len(group.peers)} {peer_label} · "
            f"{len(group.sites)} sites · "
            f"highest <a href='/lifts/{group.highest_pk}'>"
            f"{esc(group.highest_id)}</a> "
            f"{percent_text(group.highest_pct)} of chart</td>"
            f"<td>past planned date {group.past}{oldest}</td>"
            f"<td>{share(group.completed, group.live)}</td>"
            f"<td>{group.withdrawn} withdrawn · "
            f"{group.after} planned after as-of</td></tr>"
        )
    return (
        f"<table><tr><th>{group_heading}</th><th>Lift plans</th>"
        "<th>Planned date</th><th>Completed share</th>"
        "<th>Counted apart</th></tr>" + rows + "</table>"
    )


class LiftBoardMixin(BoardCommonMixin):
    """One lift board page and CSV; subclasses name the grouping.

    The operator and crane boards differ only in the title, the
    grouping and peer columns, and the labels those columns carry
    on the page and in the CSV header, so each subclass passes those
    explicitly (both mixins live on one app class, where class
    attributes would collide) and keeps its own route methods
    as one shared call.
    """

    def _lift_board_rows(
        self,
        conn: Connection,
        asof: date,
        *,
        group_column: str,
        peer_column: str,
    ) -> list[LiftBoardGroup]:
        return lift_board_rows(
            conn,
            asof,
            group_column=group_column,
            peer_column=peer_column,
        )

    def _lift_board(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        *,
        title: str,
        href: str,
        group_column: str,
        peer_column: str,
        groups_label: str,
        peer_label: str,
    ) -> Response:
        asof, bad = self._entered_board_asof(
            q, csv_export=False, title=title, href=href
        )
        if bad is not None:
            return bad
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            f"<h1>{title}</h1>"
            f"<p>Crane lift plans per {group_column} as recorded, from "
            "the <a href='/lifts'>crane lift plan register</a>: "
            "live plans by status at the date you enter, the "
            "critical plans by the threshold entered for each "
            "plan, the plans above 75 percent of chart, the "
            "plans past their planned date and not completed, "
            f"the pending pre-lift checklist items, the {peer_label} "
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
            return self.html(title, body)
        groups = self._lift_board_rows(
            conn, asof, group_column=group_column, peer_column=peer_column
        )
        live = sum(g.live for g in groups)
        completed = sum(g.completed for g in groups)
        summary = (
            f"<div class='card'><b>{groups_label}: {len(groups)}</b>"
            f" · live plans: {live}"
            f" · planned: {sum(g.planned for g in groups)}"
            f" · approved: {sum(g.approved for g in groups)}"
            f" · completed: {completed}"
            f" · critical: {sum(g.critical for g in groups)}"
            f" · above 75 percent: {sum(g.above for g in groups)}"
            f" · past planned date: {sum(g.past for g in groups)}"
            f" · pending checklist items: {sum(g.pending for g in groups)}"
            f" · withdrawn: {sum(g.withdrawn for g in groups)}"
            f" · planned after as-of: {sum(g.after for g in groups)}"
            f" · completed share: {share(completed, live)}</div>"
        )
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='{href}.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>"
            + lift_board_table(
                groups,
                group_heading=group_column.capitalize(),
                peer_label=peer_label,
            )
        )
        return self.html(title, body)

    def _lift_board_csv(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        *,
        title: str,
        href: str,
        group_column: str,
        peer_column: str,
        peer_label: str,
    ) -> Response:
        asof, bad = self._entered_board_asof(q, csv_export=True, title=title, href=href)
        if bad is not None:
            return bad
        assert asof is not None
        groups = self._lift_board_rows(
            conn, asof, group_column=group_column, peer_column=peer_column
        )
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                group_column,
                "live_plans",
                "planned",
                "approved",
                "completed",
                "critical",
                "above_75_percent",
                "past_planned_date",
                "pending_checklist_items",
                peer_label,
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
        for group in groups:
            writer.writerow(
                [
                    _csv_cell(v)
                    for v in [
                        asof.isoformat(),
                        group.name if group.name else "not recorded",
                        group.live,
                        group.planned,
                        group.approved,
                        group.completed,
                        group.critical,
                        group.above,
                        group.past,
                        group.pending,
                        len(group.peers),
                        len(group.sites),
                        share(group.completed, group.live),
                        group.oldest_id,
                        group.oldest_planned,
                        group.oldest_days if group.oldest_id else "",
                        group.highest_id,
                        f"{percent_text(group.highest_pct)}"
                        if group.highest_id
                        else "",
                        group.withdrawn,
                        group.after,
                    ]
                ]
            )
        return self.download(f"{href[1:]}.csv", out.getvalue())
