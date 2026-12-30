"""Company board: companies at a date the manager enters.

A view over the companies register and the current roster
assignment, not a second register. 29 CFR 1904.31 covers whose
records workers supervised day to day go on
(https://www.osha.gov/laws-regs/regulations/standardnumber/1904/1904.31);
it sets no engagement rule, so the board invents none: a company
is ended only by the ended date entered for it, read at an
as-of date the manager enters, and nothing is preselected.
Assignment is the current roster only — the board says so and
invents no assignment history; a worker counts for their
company when their entered hire date is by the as-of date.
Hired-after, missing-hire-date, and unassigned workers count
apart. An ended company still carrying assigned workers is
named, so the manager can reassign or reopen it on the
companies screen, which moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell


class _Company:
    def __init__(self, name: str, kind: str, ended_date: str) -> None:
        self.name = name
        self.kind = kind
        self.ended_date = ended_date
        self.workers = 0
        self.sites: set[str] = set()
        self.latest_hire = ""


class CompanyBoardMixin(BoardCommonMixin):
    def _company_board_rows(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Company], int, int, int]:
        companies: dict[int, _Company] = {}
        for row in conn.execute(
            "SELECT id, name, kind, ended_date FROM companies ORDER BY name, id"
        ):
            companies[int(row["id"])] = _Company(
                str(row["name"]), str(row["kind"]), str(row["ended_date"] or "")
            )
        unassigned = 0
        after = 0
        missing = 0
        for row in conn.execute(
            "SELECT w.company_id, w.hire_date, s.name AS site_name"
            " FROM workers w LEFT JOIN sites s ON s.id = w.site_id"
        ):
            if row["company_id"] is None:
                unassigned += 1
                continue
            company = companies.get(int(row["company_id"]))
            if company is None:
                unassigned += 1
                continue
            hire = str(row["hire_date"] or "")
            if not hire:
                missing += 1
                continue
            if asof is not None and hire > asof.isoformat():
                after += 1
                continue
            company.workers += 1
            if row["site_name"]:
                company.sites.add(str(row["site_name"]))
            if hire > company.latest_hire:
                company.latest_hire = hire
        rows = sorted(companies.values(), key=lambda c: c.name)
        return rows, unassigned, after, missing

    def _company_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Company board",
            href="/company-board",
        )

    @staticmethod
    def _company_state(company: _Company, asof: date | None) -> str:
        if asof is None:
            return "ended" if company.ended_date else "active"
        if company.ended_date and company.ended_date <= asof.isoformat():
            return "ended"
        return "active"

    def company_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._company_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        rows, unassigned, after, missing = self._company_board_rows(conn, asof)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Company board</h1>"
            "<p>Your company and each subcontractor, from the "
            "<a href='/companies'>companies register</a> and the "
            "current roster assignment: active or engagement ended "
            "by the date you enter, the workers currently assigned "
            "and hired by then, and the sites they cover. "
            "Assignment is today's roster only; no assignment "
            "history is invented. Create, end, reopen, or assign "
            "on the companies screen and the board moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which "
                "engagements had ended then; no date is assumed, "
                "and worker shares are undefined until then.</p>"
                f"<div class='card'><b>companies: {len(rows)}</b></div>"
                + form
                + self._company_board_table(rows, None, 0)
            )
            return self.html("Company board", body)
        assigned = sum(c.workers for c in rows)
        ended = [c for c in rows if self._company_state(c, asof) == "ended"]
        ended_with = sum(1 for c in ended if c.workers)
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>companies: {len(rows)}</b>"
            f" · active: {len(rows) - len(ended)}"
            f" · ended: {len(ended)}"
            f" · own: {sum(1 for c in rows if c.kind == 'own')}"
            f" · subcontractor: {sum(1 for c in rows if c.kind != 'own')}"
            f" · ended with workers: {ended_with}"
            f" · assigned dated workers: {assigned}"
            f" · unassigned: {unassigned}"
            f" · hired after as-of: {after}"
            f" · missing hire date: {missing}</div>"
            + form
            + f"<p><a href='/company-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>"
            + self._company_board_table(rows, asof, assigned)
        )
        return self.html("Company board", body)

    def _company_board_table(
        self, rows: list[_Company], asof: date | None, assigned: int
    ) -> str:
        body_rows = ""
        for company in rows:
            state = self._company_state(company, asof)
            if state == "ended":
                state_text = f"ended {company.ended_date}"
                if asof is not None and company.workers:
                    state_text += f" — {company.workers} worker(s) still assigned"
            elif asof is not None and company.ended_date:
                state_text = f"active (ends {company.ended_date})"
            else:
                state_text = "active"
            share = "undefined" if asof is None else _share(company.workers, assigned)
            sites = ", ".join(sorted(company.sites))
            body_rows += (
                f"<tr><td>{esc(company.name)}</td>"
                f"<td>{esc(company.kind)}</td>"
                f"<td>{esc(state_text)}</td>"
                f"<td>{company.workers} workers · {len(company.sites)} sites"
                f"{' (' + esc(sites) + ')' if sites else ''}</td>"
                f"<td>{share}</td>"
                f"<td>{esc(company.latest_hire)}</td></tr>"
            )
        return (
            "<table><tr><th>Company</th><th>Kind</th><th>State</th>"
            "<th>Assigned workers</th><th>Share</th>"
            "<th>Latest hire</th></tr>" + body_rows + "</table>"
        )

    def company_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._company_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        rows, _unassigned, _after, _missing = self._company_board_rows(conn, asof)
        assigned = sum(c.workers for c in rows)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "company",
                "kind",
                "state",
                "ended_date",
                "workers",
                "sites",
                "share",
                "latest_hire",
            ]
        )
        for company in rows:
            values: list[object] = [
                asof.isoformat(),
                company.name,
                company.kind,
                self._company_state(company, asof),
                company.ended_date,
                company.workers,
                len(company.sites),
                _share(company.workers, assigned),
                company.latest_hire,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("company-board.csv", out.getvalue())
