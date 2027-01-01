"""Priority board: safety-walk findings per priority wording.

A view over the management safety walks register, not a second
register. The priority wording is the site's own (README,
Management safety walks; 29 CFR 1926.20(b)(2) requires frequent
and regular inspections by competent persons and sets no
severity scale or closing deadline), so wordings are read
exactly as recorded, a blank one is named not recorded, and no
priority scale or ranking is built in. The safety walk board
reads walks and findings per site; this board reads the same
findings grouped by their priority wording across every site.

The board is read at an as-of date the manager enters and
nothing is assumed or preselected. Per wording it shows live
findings on standing walks walked by then, open and closed at
that date (a closure dated after it still reads open then),
overdue past the due date set on the walk, the closed share in
Decimal and undefined when none live, the sites touched, and
the oldest open finding named with its due date and days
overdue. Withdrawn walks, withdrawn findings on standing
walks, and walks after the entered date count apart and enter
no live count; a wording with no live finding by then is named
none by then. Recording, closing, reopening, correcting,
withdrawing, or restoring a walk or finding on the safety
walks screen moves the board.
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


class _Priority:
    def __init__(self, wording: str) -> None:
        self.wording = wording
        self.live = 0
        self.open = 0
        self.closed = 0
        self.overdue = 0
        self.sites: set[int] = set()
        self.oldest = ""
        self.oldest_due = ""
        self.oldest_days = -1

    @property
    def closed_share(self) -> str:
        return _share(self.closed, self.live)


class PriorityBoardMixin(BoardCommonMixin):
    def _priority_board_rows(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Priority], int, int, int]:
        entries: dict[str, _Priority] = {}
        withdrawn_walks = 0
        withdrawn_findings = 0
        after = 0
        rows = conn.execute(
            "SELECT f.*, w.site_id AS walk_site, w.walk_date, "
            "w.withdrawn AS walk_withdrawn "
            "FROM safety_findings f "
            "JOIN safety_walks w ON w.id = f.walk_id "
            "ORDER BY f.due_date, f.id"
        )
        for row in rows:
            wording = str(row["priority"] or "")
            # One wording respelled with different case or spacing
            # is the same priority row; the first recorded spelling
            # stays its name. A blank wording keys empty and never
            # merges into a recorded one.
            key = identity_key(wording)
            entry = entries.get(key)
            if entry is None:
                entry = _Priority(wording)
                entries[key] = entry
            if int(row["walk_withdrawn"]):
                continue
            if asof is not None and str(row["walk_date"]) > asof.isoformat():
                continue
            if int(row["withdrawn"]):
                withdrawn_findings += 1
                continue
            entry.live += 1
            entry.sites.add(int(row["walk_site"]))
            closed_date = str(row["closed_date"] or "")
            if closed_date and (asof is None or closed_date <= asof.isoformat()):
                entry.closed += 1
                continue
            entry.open += 1
            if asof is not None:
                days = (asof - date.fromisoformat(str(row["due_date"]))).days
                if days > 0:
                    entry.overdue += 1
                if days > entry.oldest_days:
                    entry.oldest_days = days
                    entry.oldest = str(row["description"])
                    entry.oldest_due = str(row["due_date"])
        for walk in conn.execute("SELECT * FROM safety_walks"):
            if int(walk["withdrawn"]):
                withdrawn_walks += 1
            elif asof is not None and str(walk["walk_date"]) > asof.isoformat():
                after += 1
        return list(entries.values()), withdrawn_walks, withdrawn_findings, after

    def _priority_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Priority board",
            href="/priority-board",
        )

    def priority_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._priority_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        entries, withdrawn_walks, withdrawn_findings, after = self._priority_board_rows(
            conn, asof
        )
        live = sum(entry.live for entry in entries)
        open_count = sum(entry.open for entry in entries)
        closed = sum(entry.closed for entry in entries)
        overdue = sum(entry.overdue for entry in entries)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Priority board</h1>"
            "<p>Safety-walk findings per priority wording, from the "
            "<a href='/safety-walk'>safety walks</a>: wordings read "
            "exactly as recorded (your site's own wording; a blank "
            "one is named not recorded), live findings on standing "
            "walks walked by the date you enter, open, closed, and "
            "overdue past the due date set on the walk. No priority "
            "scale or ranking is built in; the as-of date is yours "
            "to enter. Record, close, reopen, correct, withdraw, or "
            "restore a walk or finding on the safety walks screen "
            "and the board moves.</p>"
        )
        share = "undefined" if asof is None else _share(closed, live)
        summary = (
            f"<div class='card'><b>priorities: {len(entries)}</b>"
            f" · live: {live}"
            f" · open: {open_count}"
            f" · closed: {closed}"
            f" · overdue: {overdue}"
            f" · closed share: {share}"
            f" · withdrawn walks: {withdrawn_walks}"
            f" · withdrawn findings: {withdrawn_findings}"
            f" · walks after as-of: {after}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read each wording "
                "then; no date is assumed.</p>"
                + summary
                + form
                + self._priority_board_table(entries, None)
            )
            return self.html("Priority board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/priority-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._priority_board_table(entries, asof)
        )
        return self.html("Priority board", body)

    def _priority_board_table(self, entries: list[_Priority], asof: date | None) -> str:
        rows = ""
        for entry in entries:
            if entry.live == 0:
                state = "none by then"
            elif entry.open:
                state = "open remaining"
            else:
                state = "all closed"
            counts = (
                f"{entry.live} live · {entry.open} open · "
                f"{entry.closed} closed · {entry.overdue} overdue · "
                f"{len(entry.sites)} sites"
            )
            share = "undefined" if asof is None else entry.closed_share
            oldest = ""
            if entry.oldest and asof is not None:
                unit = "day" if entry.oldest_days == 1 else "days"
                oldest = (
                    f"{esc(entry.oldest)} due {esc(entry.oldest_due)}, "
                    f"{entry.oldest_days} {unit} overdue"
                )
            wording = esc(entry.wording) if entry.wording else "not recorded"
            rows += (
                f"<tr><td>{wording}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{oldest}</td></tr>"
            )
        return (
            "<table><tr><th>Priority</th><th>State</th>"
            "<th>Findings</th><th>Closed share</th>"
            "<th>Oldest open</th></tr>" + rows + "</table>"
        )

    def priority_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._priority_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        entries, _ww, _wf, _after = self._priority_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "priority",
                "live",
                "open",
                "closed",
                "overdue",
                "closed_share",
                "sites",
                "oldest_open",
                "oldest_open_due",
                "oldest_open_days_overdue",
            ]
        )
        for entry in entries:
            values: list[object] = [
                asof.isoformat(),
                entry.wording,
                entry.live,
                entry.open,
                entry.closed,
                entry.overdue,
                entry.closed_share,
                len(entry.sites),
                entry.oldest,
                entry.oldest_due,
                entry.oldest_days if entry.oldest else "",
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("priority-board.csv", out.getvalue())
