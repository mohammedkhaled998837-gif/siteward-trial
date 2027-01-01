"""PPE item board: PPE issues per item as recorded.

A view over the PPE issue register, not a second register.
29 CFR 1926.95(a) requires protective equipment be provided,
used, and maintained in a sanitary and reliable condition
wherever hazards make it necessary, 1926.95(c) requires PPE
be of safe design and selected to properly fit each affected
employee, and 1926.96 sets the standard safety-toe footwear
must meet (README, PPE issues). No paragraph sets a
replacement interval, so the interval stays the one the
manager entered for each issue and no item quota or share
target is assumed. The board is read at an as-of date the
manager enters and nothing is preselected. Per item as
recorded it shows live issues by then (issued on or before
it, not withdrawn, replaced, or returned) split overdue,
due today, and in date by the entered interval, the
not-overdue share in Decimal and undefined when there is no
live issue, workers, sites, issuers, and specifications
touched, the latest live issue named, and the oldest
overdue due date. Issues after the entered date and
withdrawn, replaced, and returned issues are counted apart
in that precedence and enter no live count; an item with no
live issue by then is named. Issuing, replacing, returning,
withdrawing, or restoring an item on the PPE screens moves
the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from ..importing_common import identity_key
from .boards_common import BoardCommonMixin
from .boards_common import share as _ppe_item_share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell
from .ppe_actions import due_date, issue_status


class _Item:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.overdue = 0
        self.due_today = 0
        self.in_date = 0
        self.withdrawn = 0
        self.replaced = 0
        self.returned = 0
        self.after = 0
        self.workers: set[str] = set()
        self.sites: set[str] = set()
        self.issuers: set[str] = set()
        self.specs: set[str] = set()
        self.latest_id = ""
        self.latest_state = ""
        self.latest_date = ""
        self.oldest_overdue = ""
        self.next_due = ""

    @property
    def share(self) -> str:
        return _ppe_item_share(self.live - self.overdue, self.live)


class PpeItemBoardMixin(BoardCommonMixin):
    def _ppe_item_board_items(self, conn: Connection, asof: date | None) -> list[_Item]:
        items: dict[str, _Item] = {}
        rows = conn.execute(
            "SELECT p.*, w.full_name AS worker_name, s.name AS site_name "
            "FROM ppe_issues p "
            "LEFT JOIN workers w ON w.employee_id=p.employee_id "
            "LEFT JOIN sites s ON s.id=w.site_id "
            "ORDER BY p.issued_date, p.id"
        ).fetchall()
        for row in rows:
            item = items.setdefault(
                identity_key(str(row["item"])), _Item(str(row["item"]))
            )
            if asof is not None and row["issued_date"] > asof.isoformat():
                item.after += 1
                continue
            status = issue_status(row)
            if status == "withdrawn":
                item.withdrawn += 1
                continue
            if status == "replaced":
                item.replaced += 1
                continue
            if status == "returned":
                item.returned += 1
                continue
            item.live += 1
            item.workers.add(
                identity_key(str(row["worker_name"] or row["employee_id"]))
            )
            item.sites.add(identity_key(str(row["site_name"] or "no site recorded")))
            item.issuers.add(identity_key(str(row["issued_by"])))
            if row["specification"]:
                item.specs.add(identity_key(str(row["specification"])))
            due = due_date(row)
            if not item.next_due or due < item.next_due:
                item.next_due = due
            state = "live"
            if asof is not None:
                if due < asof.isoformat():
                    item.overdue += 1
                    state = "overdue"
                    if not item.oldest_overdue or due < item.oldest_overdue:
                        item.oldest_overdue = due
                elif due == asof.isoformat():
                    item.due_today += 1
                    state = "due today"
                else:
                    item.in_date += 1
                    state = "in date"
            item.latest_id = str(row["issue_id"])
            item.latest_state = state
            item.latest_date = str(row["issued_date"])
        return [items[name] for name in sorted(items)]

    def _ppe_item_board_asof(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="PPE item board",
            href="/ppe-item-board",
        )

    def ppe_item_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._ppe_item_board_asof(q, csv_export=False)
        if bad is not None:
            return bad
        items = self._ppe_item_board_items(conn, asof)
        live = sum(i.live for i in items)
        withdrawn = sum(i.withdrawn for i in items)
        replaced = sum(i.replaced for i in items)
        returned = sum(i.returned for i in items)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>PPE item board</h1>"
            "<p>Live PPE issues per item as recorded, from the "
            "<a href='/ppe'>PPE issue register</a>: replacement due "
            "is the issued date plus the interval in days entered "
            "for that issue, and the not-overdue share is live "
            "issues not past due over live issues. No replacement "
            "interval is assumed; issue, replace, return, "
            "withdraw, or restore an item on the PPE screens and "
            "the board moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which "
                "replacements are overdue, due today, or in date "
                "then; no date is assumed.</p>"
                f"<div class='card'><b>items: {len(items)}</b>"
                f" · live issues: {live}"
                f" · not-overdue share: undefined"
                f" · withdrawn: {withdrawn}"
                f" · replaced: {replaced}"
                f" · returned: {returned}</div>"
                + form
                + self._ppe_item_board_table(items, None)
            )
            return self.html("PPE item board", body)
        overdue = sum(i.overdue for i in items)
        due_today = sum(i.due_today for i in items)
        in_date = sum(i.in_date for i in items)
        after = sum(i.after for i in items)
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>items: {len(items)}</b>"
            f" · live issues: {live}"
            f" · overdue: {overdue}"
            f" · due today: {due_today}"
            f" · in date: {in_date}"
            f" · not-overdue share: {_ppe_item_share(live - overdue, live)}"
            f" · withdrawn: {withdrawn}"
            f" · replaced: {replaced}"
            f" · returned: {returned}"
            f" · issued after as-of: {after}</div>"
            + form
            + f"<p><a href='/ppe-item-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._ppe_item_board_table(items, asof)
        )
        return self.html("PPE item board", body)

    def _ppe_item_board_table(self, items: list[_Item], asof: date | None) -> str:
        rows = ""
        for item in items:
            if item.live == 0:
                state = "no live issue by then"
                latest = ""
            else:
                state = item.latest_state
                latest = f"{esc(item.latest_id)} {esc(item.latest_state)}"
                if asof is not None:
                    days = (asof - date.fromisoformat(item.latest_date)).days
                    latest += f" {days} days before"
            if asof is None:
                counts = f"{item.live} live"
                share = "undefined"
            else:
                counts = (
                    f"{item.live} live · {item.overdue} overdue · "
                    f"{item.due_today} due today · {item.in_date} in date"
                )
                share = item.share
            rows += (
                f"<tr><td>{esc(item.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{len(item.workers)} workers · {len(item.sites)} sites · "
                f"{len(item.issuers)} issuers · "
                f"{len(item.specs)} specifications</td>"
                f"<td>{latest}</td>"
                f"<td>{esc(item.oldest_overdue)}</td>"
                f"<td>{esc(item.next_due)}</td>"
                f"<td>{item.withdrawn} withdrawn · {item.replaced} "
                f"replaced · {item.returned} returned · "
                f"{item.after} after as-of</td></tr>"
            )
        return (
            "<table><tr><th>Item</th><th>State</th>"
            "<th>Live issues</th><th>Not-overdue share</th>"
            "<th>Touched</th><th>Latest live issue</th>"
            "<th>Oldest overdue due</th><th>Next due</th>"
            "<th>Closed</th></tr>" + rows + "</table>"
        )

    def ppe_item_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._ppe_item_board_asof(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        items = self._ppe_item_board_items(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "item",
                "live",
                "overdue",
                "due_today",
                "in_date",
                "not_overdue_share",
                "workers",
                "sites",
                "issuers",
                "specifications",
                "latest_live_issue",
                "latest_state",
                "oldest_overdue_due",
                "next_due",
                "withdrawn",
                "replaced",
                "returned",
                "after_asof",
            ]
        )
        for item in items:
            values: list[object] = [
                asof.isoformat(),
                item.name,
                item.live,
                item.overdue,
                item.due_today,
                item.in_date,
                item.share,
                len(item.workers),
                len(item.sites),
                len(item.issuers),
                len(item.specs),
                item.latest_id,
                item.latest_state,
                item.oldest_overdue,
                item.next_due,
                item.withdrawn,
                item.replaced,
                item.returned,
                item.after,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("ppe-item-board.csv", out.getvalue())
