"""Worker board: roster per site at an entered date.

A view over the workers roster, not a second register. The
annual summary must state the average number of employees
(29 CFR 1904.32,
https://www.osha.gov/laws-regs/regulations/standardnumber/1904/1904.32);
that text sets no roster board and no headcount rule here, so
the board reads the manager's own roster at a date the manager
enters and nothing is assumed or preselected. Per site it
counts workers assigned there and hired on or before the
entered date, how many carry a company, employee and
subcontractor counts, the company share in Decimal (undefined
when the site has no dated worker by then), and the latest
hire by then. Workers hired after the entered date and workers
with no hire date recorded are counted apart and enter no dated
count; workers assigned to no site are named apart. Importing
the roster or correcting a worker on the worker screens moves
the board.
"""

import csv
import io
from datetime import date
from typing import cast
from urllib.parse import quote

from .boards_common import BoardCommonMixin
from .boards_common import share as company_percent
from .common import Connection, Fields, Files, Response, Row, esc
from .drills_actions import csv_cell


class _Site:
    def __init__(self, name: str) -> None:
        self.name = name
        self.roster = 0
        self.dated = 0
        self.with_company = 0
        self.employee = 0
        self.subcontractor = 0
        self.after = 0
        self.missing_hire = 0
        self.latest: Row | None = None

    @property
    def share(self) -> str:
        return company_percent(self.with_company, self.dated)


class WorkerBoardMixin(BoardCommonMixin):
    def _worker_board_sites(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Site], int]:
        sites: dict[int, _Site] = {}
        for row in conn.execute("SELECT id, name FROM sites ORDER BY name, id"):
            sites[int(row["id"])] = _Site(str(row["name"]))
        unassigned = 0
        rows = conn.execute("SELECT * FROM workers ORDER BY hire_date, id").fetchall()
        for row in rows:
            site = sites.get(int(row["site_id"])) if row["site_id"] else None
            if site is None:
                unassigned += 1
                continue
            site.roster += 1
            if asof is None:
                continue
            hire = str(row["hire_date"] or "")
            if not hire:
                site.missing_hire += 1
                continue
            if hire > asof.isoformat():
                site.after += 1
                continue
            site.dated += 1
            if row["company_id"]:
                site.with_company += 1
            if row["employment_type"] == "employee":
                site.employee += 1
            elif row["employment_type"] == "subcontractor":
                site.subcontractor += 1
            site.latest = cast(Row, row)
        ordered = sorted(sites.values(), key=lambda s: s.name)
        return ordered, unassigned

    def _worker_board_asof(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Worker board",
            href="/worker-board",
        )

    def worker_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._worker_board_asof(q, csv_export=False)
        if bad is not None:
            return bad
        sites, unassigned = self._worker_board_sites(conn, asof)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Worker board</h1>"
            "<p>Workers per site, from the "
            "<a href='/workers'>workers roster</a>: hired on or "
            "before the date you enter, with a company or none, "
            "employee or subcontractor as recorded. The annual "
            "summary states the average number of employees "
            "(1904.32); no headcount rule is assumed here. "
            "Import the roster or correct a worker on the "
            "worker screens and the board moves.</p>"
        )
        if asof is None:
            roster = sum(s.roster for s in sites)
            body = (
                intro + "<p>Enter the as-of date to read the "
                "roster standing then; no date is assumed.</p>"
                f"<div class='card'><b>sites: {len(sites)}</b>"
                f" · roster: {roster}"
                f" · company share: undefined"
                f" · unassigned: {unassigned}</div>"
                + form
                + self._worker_board_table(sites, dated=False)
            )
            return self.html("Worker board", body)
        dated = sum(s.dated for s in sites)
        with_company = sum(s.with_company for s in sites)
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · dated: {dated}"
            f" · with company: {with_company}"
            f" · company share: {company_percent(with_company, dated)}"
            f" · employee: {sum(s.employee for s in sites)}"
            f" · subcontractor: {sum(s.subcontractor for s in sites)}"
            f" · after as-of: {sum(s.after for s in sites)}"
            f" · missing hire date: {sum(s.missing_hire for s in sites)}"
            f" · unassigned: {unassigned}</div>"
            + form
            + f"<p><a href='/worker-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._worker_board_table(sites, dated=True)
        )
        return self.html("Worker board", body)

    def _worker_board_table(self, sites: list[_Site], *, dated: bool) -> str:
        rows = ""
        for site in sites:
            if dated and site.dated == 0:
                state = "no dated worker"
            elif not dated and site.roster == 0:
                state = "no worker"
            else:
                state = "live"
            if dated:
                counts = (
                    f"{site.dated} dated · {site.with_company} with company · "
                    f"{site.employee} employee · "
                    f"{site.subcontractor} subcontractor"
                )
                share = site.share
            else:
                counts = f"{site.roster} roster"
                share = "undefined"
            latest = site.latest
            if dated and latest is not None:
                latest_text = f"{esc(latest['hire_date'])} {esc(latest['full_name'])}"
            else:
                latest_text = ""
            rows += (
                f"<tr><td>{esc(site.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest_text}</td>"
                f"<td>{site.after} after · "
                f"{site.missing_hire} missing hire date</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>State</th>"
            "<th>Dated workers</th><th>Company share</th>"
            "<th>Latest hire</th><th>Apart</th></tr>" + rows + "</table>"
        )

    def worker_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._worker_board_asof(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        sites, _unassigned = self._worker_board_sites(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "site",
                "dated",
                "with_company",
                "company_share",
                "employee",
                "subcontractor",
                "latest_hire_date",
                "latest_worker",
                "after_asof",
                "missing_hire_date",
            ]
        )
        for site in sites:
            latest = site.latest
            values: list[object] = [
                asof.isoformat(),
                site.name,
                site.dated,
                site.with_company,
                site.share,
                site.employee,
                site.subcontractor,
                latest["hire_date"] if latest is not None else "",
                latest["full_name"] if latest is not None else "",
                site.after,
                site.missing_hire,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("worker-board.csv", out.getvalue())
