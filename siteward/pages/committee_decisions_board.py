"""Committee decisions board: decisions owed per owner at a date.

A view over the existing committee decisions, not a second
register. Each decision carries an owner and a due date and
converts into exactly one corrective action (README, Safety
committee meetings); OSHA's worker-participation guidance
sets no cadence or closure quota, so none is assumed and the
board is read at a date the manager enters, nothing
preselected. Per owner it shows the decisions from live
meetings held by then, converted and never converted, closed
(the linked action closed by then), open, and overdue (open
past its due date), the closed share in Decimal and undefined
when the owner has no counted decision, and the oldest open
decision named with its due date. Decisions of withdrawn
meetings and of meetings after the entered date are counted
apart and enter no owner's count. Converting or closing a
decision's action on the committee and action screens moves
the board.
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
        self.decisions = 0
        self.converted = 0
        self.never = 0
        self.closed = 0
        self.open = 0
        self.overdue = 0
        self.oldest_text = ""
        self.oldest_due = ""

    @property
    def closed_share(self) -> str:
        return _share(self.closed, self.decisions)


class CommitteeDecisionsBoardMixin(BoardCommonMixin):
    def _committee_decisions_owners(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Owner], int, int]:
        owners: dict[str, _Owner] = {}
        withdrawn = 0
        after = 0
        for row in conn.execute(
            "SELECT d.decision, d.owner, d.due_date, d.action_id, "
            "m.meeting_date, m.withdrawn, a.status AS action_status, "
            "a.closed_date FROM committee_decisions d "
            "JOIN committee_meetings m ON m.id=d.meeting_id "
            "LEFT JOIN actions a ON a.id=d.action_id "
            "ORDER BY d.due_date, d.id"
        ):
            if asof is not None and row["meeting_date"] > asof.isoformat():
                after += 1
                continue
            if row["withdrawn"]:
                withdrawn += 1
                continue
            # One owner however the name is respelled: key by
            # identity, display as first recorded, so her owed
            # decisions are never split across two rows.
            owner = owners.setdefault(
                identity_key(str(row["owner"])), _Owner(str(row["owner"]))
            )
            owner.decisions += 1
            if row["action_id"] is None:
                owner.never += 1
            else:
                owner.converted += 1
            closed_date = str(row["closed_date"] or "")
            closed = row["action_status"] == "closed" and (
                asof is None or not closed_date or closed_date <= asof.isoformat()
            )
            if closed:
                owner.closed += 1
                continue
            owner.open += 1
            if asof is not None and row["due_date"] < asof.isoformat():
                owner.overdue += 1
            if not owner.oldest_due:
                owner.oldest_due = str(row["due_date"])
                owner.oldest_text = str(row["decision"])
        return (
            sorted(owners.values(), key=lambda o: o.name),
            withdrawn,
            after,
        )

    def _committee_decisions_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Committee decisions board",
            href="/committee-decisions-board",
        )

    def committee_decisions_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._committee_decisions_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        owners, withdrawn, after = self._committee_decisions_owners(conn, asof)
        decisions = sum(o.decisions for o in owners)
        converted = sum(o.converted for o in owners)
        never = sum(o.never for o in owners)
        closed = sum(o.closed for o in owners)
        open_count = sum(o.open for o in owners)
        overdue = sum(o.overdue for o in owners)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Committee decisions board</h1>"
            "<p>Decisions owed per owner, from the "
            "<a href='/committee'>safety committee meetings</a>: "
            "decisions of live meetings held by the date you "
            "enter, converted into a corrective action or never "
            "converted, closed, open, and overdue past their due "
            "date. No closure quota is built in; the as-of date "
            "is yours to enter. Convert a decision or close its "
            "action and the board moves.</p>"
        )
        share = "undefined" if asof is None else _share(closed, decisions)
        summary = (
            f"<div class='card'><b>owners: {len(owners)}</b>"
            f" · decisions: {decisions}"
            f" · converted: {converted}"
            f" · never converted: {never}"
            f" · closed: {closed}"
            f" · open: {open_count}"
            f" · overdue: {overdue}"
            f" · closed share: {share}"
            f" · withdrawn-meeting decisions: {withdrawn}"
            f" · after as-of: {after}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which decisions "
                "stood by then; no date is assumed.</p>"
                + summary
                + form
                + self._committee_decisions_table(owners, None)
            )
            return self.html("Committee decisions board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/committee-decisions-board.csv"
            f"?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._committee_decisions_table(owners, asof)
        )
        return self.html("Committee decisions board", body)

    def _committee_decisions_table(
        self, owners: list[_Owner], asof: date | None
    ) -> str:
        rows = ""
        for owner in owners:
            if owner.open == 0:
                state = "all closed"
            elif owner.overdue:
                state = "overdue"
            else:
                state = "open"
            counts = (
                f"{owner.decisions} decisions · "
                f"{owner.converted} converted · "
                f"{owner.never} never converted · "
                f"{owner.closed} closed · {owner.open} open · "
                f"{owner.overdue} overdue"
            )
            share = "undefined" if asof is None else owner.closed_share
            oldest = ""
            if owner.oldest_due and asof is not None:
                days = (asof - date.fromisoformat(owner.oldest_due)).days
                when = (
                    f"{days} days past due"
                    if days > 0
                    else f"due {esc(owner.oldest_due)}"
                )
                oldest = f"{esc(owner.oldest_text)}, {when}"
            rows += (
                f"<tr><td>{esc(owner.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{oldest}</td></tr>"
            )
        return (
            "<table><tr><th>Owner</th><th>State</th>"
            "<th>Decisions</th><th>Closed share</th>"
            "<th>Oldest open decision</th></tr>" + rows + "</table>"
        )

    def committee_decisions_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._committee_decisions_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        owners, _withdrawn, _after = self._committee_decisions_owners(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "owner",
                "decisions",
                "converted",
                "never_converted",
                "closed",
                "open",
                "overdue",
                "closed_share",
                "oldest_open_due",
                "oldest_open_decision",
            ]
        )
        for owner in owners:
            values: list[object] = [
                asof.isoformat(),
                owner.name,
                owner.decisions,
                owner.converted,
                owner.never,
                owner.closed,
                owner.open,
                owner.overdue,
                owner.closed_share,
                owner.oldest_due,
                owner.oldest_text,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("committee-decisions-board.csv", out.getvalue())
