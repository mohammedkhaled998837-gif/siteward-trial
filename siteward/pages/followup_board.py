"""Follow-up board: incident follow-ups per site at a date.

A view over the incident follow-up register, not a second
register. OSHA incident-investigation guidance is at
https://www.osha.gov/incident-investigation ; it sets no federal
follow-up deadline, so each item carries the due date the manager
entered and the board is read at an as-of date the manager
enters; nothing is assumed or preselected. Per site the board
shows live items on incidents dated on or before then, open
overdue / due today / upcoming against the entered due dates,
done with evidence by then (an item done after the entered date
reads open then), the done share in Decimal (undefined when the
site has no live item), and the oldest overdue item by id.
Withdrawn items count apart and enter no live count; items on
incidents dated after the entered date enter no count. A privacy
case is never named: no worker or case number appears.
Recording, completing, reopening, withdrawing, or restoring an
item on the follow-up screens moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell


class _Site:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.open = 0
        self.overdue = 0
        self.due_today = 0
        self.upcoming = 0
        self.done = 0
        self.withdrawn = 0
        self.oldest_id = ""
        self.oldest_due = ""

    @property
    def share(self) -> str:
        return _share(self.done, self.live)


class FollowupBoardMixin(BoardCommonMixin):
    def _followup_board_sites(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Site], int]:
        sites: dict[int, _Site] = {}
        for row in conn.execute("SELECT id, name FROM sites ORDER BY name, id"):
            sites[int(row["id"])] = _Site(str(row["name"]))
        after = 0
        rows = conn.execute(
            "SELECT f.*, i.site_id, i.incident_date FROM incident_followups f "
            "JOIN incidents i ON i.id=f.incident_id ORDER BY f.due_date, f.id"
        )
        for row in rows:
            if asof is not None and row["incident_date"] > asof.isoformat():
                after += 1
                continue
            site = sites.get(int(row["site_id"]))
            if site is None:
                continue
            if row["withdrawn"]:
                site.withdrawn += 1
                continue
            site.live += 1
            if asof is None:
                continue
            done = (
                row["status"] == "done"
                and row["done_date"]
                and row["done_date"] <= asof.isoformat()
            )
            if done:
                site.done += 1
                continue
            site.open += 1
            due = date.fromisoformat(row["due_date"])
            if due < asof:
                site.overdue += 1
                if not site.oldest_due or row["due_date"] < site.oldest_due:
                    site.oldest_due = str(row["due_date"])
                    site.oldest_id = str(row["followup_id"])
            elif due == asof:
                site.due_today += 1
            else:
                site.upcoming += 1
        return sorted(sites.values(), key=lambda s: s.name), after

    def _followup_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Follow-up board",
            href="/followup-board",
        )

    def followup_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._followup_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        sites, after = self._followup_board_sites(conn, asof)
        live = sum(s.live for s in sites)
        withdrawn = sum(s.withdrawn for s in sites)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Follow-up board</h1>"
            "<p>Incident follow-ups per site, from the "
            "<a href='/incident-followups'>incident follow-up register</a>: "
            "open items overdue, due today, or upcoming against the due "
            "dates entered on them, and items done with evidence by the "
            "date you enter. No deadline is built in; the as-of date is "
            "yours to enter. Record, complete, reopen, withdraw, or "
            "restore an item on the follow-up screens and the board "
            "moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which follow-ups "
                "were overdue then; no date is assumed.</p>"
                f"<div class='card'><b>sites: {len(sites)}</b>"
                f" · live: {live}"
                f" · withdrawn: {withdrawn}</div>"
                + form
                + self._followup_board_table(sites, None)
            )
            return self.html("Follow-up board", body)
        with_live = sum(1 for s in sites if s.live)
        open_count = sum(s.open for s in sites)
        overdue = sum(s.overdue for s in sites)
        due_today = sum(s.due_today for s in sites)
        upcoming = sum(s.upcoming for s in sites)
        done = sum(s.done for s in sites)
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · with live follow-ups: {with_live}"
            f" · without live follow-ups: {len(sites) - with_live}"
            f" · live: {live}"
            f" · open: {open_count}"
            f" · overdue: {overdue}"
            f" · due today: {due_today}"
            f" · upcoming: {upcoming}"
            f" · done: {done}"
            f" · done share: {_share(done, live)}"
            f" · withdrawn: {withdrawn}"
            f" · incident after as-of: {after}</div>"
            + form
            + f"<p><a href='/followup-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._followup_board_table(sites, asof)
        )
        return self.html("Follow-up board", body)

    def _followup_board_table(self, sites: list[_Site], asof: date | None) -> str:
        rows = ""
        for site in sites:
            if site.live == 0:
                state = "no live follow-ups"
            elif asof is None:
                state = "live"
            elif site.overdue:
                state = "overdue follow-ups"
            elif site.due_today:
                state = "due today"
            elif site.open:
                state = "open"
            else:
                state = "all done"
            if asof is None:
                counts = f"{site.live} live"
                share = "undefined"
                oldest = ""
            else:
                counts = (
                    f"{site.live} live · {site.open} open · "
                    f"{site.overdue} overdue · {site.due_today} due today · "
                    f"{site.upcoming} upcoming · {site.done} done"
                )
                share = site.share
                if site.oldest_id and site.oldest_due:
                    age = (asof - date.fromisoformat(site.oldest_due)).days
                    oldest = (
                        f"{esc(site.oldest_id)} ({esc(site.oldest_due)}, "
                        f"{age} days overdue)"
                    )
                else:
                    oldest = ""
            rows += (
                f"<tr><td>{esc(site.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{oldest}</td>"
                f"<td>{site.withdrawn} withdrawn</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>State</th>"
            "<th>Live follow-ups</th><th>Done share</th>"
            "<th>Oldest overdue</th><th>Closed</th></tr>" + rows + "</table>"
        )

    def followup_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._followup_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        sites, _after = self._followup_board_sites(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "site",
                "live",
                "open",
                "overdue",
                "due_today",
                "upcoming",
                "done",
                "done_share",
                "oldest_overdue_id",
                "oldest_overdue_due",
                "days_overdue",
                "withdrawn",
            ]
        )
        for site in sites:
            age: object = (
                (asof - date.fromisoformat(site.oldest_due)).days
                if site.oldest_due
                else ""
            )
            values: list[object] = [
                asof.isoformat(),
                site.name,
                site.live,
                site.open,
                site.overdue,
                site.due_today,
                site.upcoming,
                site.done,
                site.share,
                site.oldest_id,
                site.oldest_due,
                age,
                site.withdrawn,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("followup-board.csv", out.getvalue())
