"""PPE board: live issues per site at an entered date.

A view over the PPE issue register, not a second register.
29 CFR 1926.95(a) requires protective equipment be provided,
used, and maintained in a sanitary and reliable condition
wherever hazards make it necessary, 1926.95(c) requires PPE be
of safe design and selected to properly fit each affected
employee, and 1926.96 sets the standard safety-toe footwear
must meet (https://www.ecfr.gov/current/title-29/section-1926.95
and https://www.ecfr.gov/current/title-29/section-1926.96).
No paragraph sets a replacement interval, so the interval stays
the one the manager entered for each issue and the board is read
at a date the manager enters; nothing is assumed or preselected.
Per site (the worker's recorded site; workers with no site
recorded are named on their own row, never hidden, so the
table has one row more than the site count and the header
prints both) the board counts
live issues overdue, due today, and in date at the
entered date, the not-overdue share in Decimal (undefined when
the site has no live issue), the oldest overdue due date, and
the workers with overdue items by name. Withdrawn, replaced,
and returned issues are counted apart and enter no live count,
and issues issued after the entered date enter no count.
Issuing, replacing, returning, withdrawing, or restoring an
item on the PPE screens moves the board.
"""

import csv
import io
from collections import Counter
from datetime import date
from urllib.parse import quote

from ..importing_common import identity_key
from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell
from .ppe_actions import due_date, issue_status


class _Site:
    def __init__(self, name: str, *, no_site: bool = False) -> None:
        self.name = name
        self.no_site = no_site
        self.live = 0
        self.overdue = 0
        self.due_today = 0
        self.in_date = 0
        self.withdrawn = 0
        self.replaced = 0
        self.returned = 0
        self.oldest_overdue = ""
        self.next_due = ""
        self.overdue_workers: Counter[str] = Counter()
        self.overdue_names: dict[str, str] = {}

    @property
    def share(self) -> str:
        return _share(self.live - self.overdue, self.live)


class PpeBoardMixin(BoardCommonMixin):
    def _ppe_board_sites(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Site], int]:
        sites: dict[int | None, _Site] = {}
        for row in conn.execute("SELECT id, name FROM sites ORDER BY name, id"):
            sites[int(row["id"])] = _Site(str(row["name"]))
        sites[None] = _Site("no site recorded", no_site=True)
        after = 0
        rows = conn.execute(
            "SELECT p.*, w.full_name AS worker_name, w.site_id AS site_id "
            "FROM ppe_issues p "
            "LEFT JOIN workers w ON w.employee_id=p.employee_id "
            "ORDER BY p.issued_date, p.id"
        ).fetchall()
        for row in rows:
            if asof is not None and row["issued_date"] > asof.isoformat():
                after += 1
                continue
            site_id = row["site_id"]
            site = sites.get(int(site_id) if site_id is not None else None)
            if site is None:
                site = sites[None]
            status = issue_status(row)
            if status == "withdrawn":
                site.withdrawn += 1
                continue
            if status == "replaced":
                site.replaced += 1
                continue
            if status == "returned":
                site.returned += 1
                continue
            site.live += 1
            due = due_date(row)
            if not site.next_due or due < site.next_due:
                site.next_due = due
            if asof is None:
                continue
            if due < asof.isoformat():
                site.overdue += 1
                if not site.oldest_overdue or due < site.oldest_overdue:
                    site.oldest_overdue = due
                worker = str(row["worker_name"] or row["employee_id"])
                display = site.overdue_names.setdefault(identity_key(worker), worker)
                site.overdue_workers[display] += 1
            elif due == asof.isoformat():
                site.due_today += 1
            else:
                site.in_date += 1
        ordered = [s for key, s in sites.items() if key is not None]
        ordered.sort(key=lambda s: s.name)
        ordered.append(sites[None])
        return ordered, after

    def _ppe_board_asof(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="PPE board",
            href="/ppe-board",
        )

    def ppe_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._ppe_board_asof(q, csv_export=False)
        if bad is not None:
            return bad
        sites, after = self._ppe_board_sites(conn, asof)
        live = sum(s.live for s in sites)
        withdrawn = sum(s.withdrawn for s in sites)
        replaced = sum(s.replaced for s in sites)
        returned = sum(s.returned for s in sites)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>PPE board</h1>"
            "<p>Live PPE issues per site, from the "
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
                f"<div class='card'><b>sites: {len(sites) - 1}</b>"
                f" · rows: {len(sites)} ({len(sites) - 1} "
                f"{'site' if len(sites) == 2 else 'sites'} + 1 no "
                "site recorded row)"
                f" · live: {live}"
                f" · withdrawn: {withdrawn}"
                f" · replaced: {replaced}"
                f" · returned: {returned}</div>"
                + form
                + self._ppe_board_table(sites, None)
            )
            return self.html("PPE board", body)
        overdue = sum(s.overdue for s in sites)
        due_today = sum(s.due_today for s in sites)
        in_date = sum(s.in_date for s in sites)
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>sites: {len(sites) - 1}</b>"
            f" · rows: {len(sites)} ({len(sites) - 1} "
            f"{'site' if len(sites) == 2 else 'sites'} + 1 no "
            "site recorded row)"
            f" · live: {live}"
            f" · overdue: {overdue}"
            f" · due today: {due_today}"
            f" · in date: {in_date}"
            f" · not-overdue share: {_share(live - overdue, live)}"
            f" · withdrawn: {withdrawn}"
            f" · replaced: {replaced}"
            f" · returned: {returned}"
            f" · issued after as-of: {after}</div>"
            + form
            + f"<p><a href='/ppe-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._ppe_board_table(sites, asof)
        )
        return self.html("PPE board", body)

    def _ppe_board_table(self, sites: list[_Site], asof: date | None) -> str:
        rows = ""
        for site in sites:
            if site.live == 0:
                state = "no live issue"
            elif asof is None:
                state = "live"
            elif site.overdue:
                days = (asof - date.fromisoformat(site.oldest_overdue)).days
                state = f"overdue, oldest {days} days"
            elif site.due_today:
                state = "due today"
            else:
                state = "in date"
            workers = ", ".join(
                f"{esc(name)} ({count} overdue)"
                for name, count in sorted(site.overdue_workers.items())
            )
            if asof is None:
                counts = f"{site.live} live"
                share = "undefined"
            else:
                counts = (
                    f"{site.live} live · {site.overdue} overdue · "
                    f"{site.due_today} due today · {site.in_date} in date"
                )
                share = site.share
            rows += (
                f"<tr><td>{esc(site.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{esc(site.oldest_overdue)}</td>"
                f"<td>{esc(site.next_due)}</td>"
                f"<td>{workers}</td>"
                f"<td>{site.withdrawn} withdrawn · {site.replaced} "
                f"replaced · {site.returned} returned</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>State</th>"
            "<th>Live issues</th><th>Not-overdue share</th>"
            "<th>Oldest overdue due</th><th>Next due</th>"
            "<th>Workers overdue</th><th>Closed</th></tr>" + rows + "</table>"
        )

    def ppe_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._ppe_board_asof(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        sites, _after = self._ppe_board_sites(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "site",
                "live",
                "overdue",
                "due_today",
                "in_date",
                "not_overdue_share",
                "oldest_overdue_due",
                "next_due",
                "workers_overdue",
                "withdrawn",
                "replaced",
                "returned",
                "row_kind",
            ]
        )
        for site in sites:
            workers = "; ".join(
                f"{name} ({count})"
                for name, count in sorted(site.overdue_workers.items())
            )
            values: list[object] = [
                asof.isoformat(),
                site.name,
                site.live,
                site.overdue,
                site.due_today,
                site.in_date,
                site.share,
                site.oldest_overdue,
                site.next_due,
                workers,
                site.withdrawn,
                site.replaced,
                site.returned,
                "no site recorded" if site.no_site else "site",
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("ppe-board.csv", out.getvalue())
