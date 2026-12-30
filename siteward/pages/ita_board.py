"""ITA board: ITA file readiness per site at an entered year.

A view over the sites register, the annual summaries, and the
recordable cases, not a second register. Establishments that
must submit do so electronically under 29 CFR 1904.41
(https://www.osha.gov/laws-regs/regulations/standardnumber/1904/1904.41);
whether an establishment must submit is the manager's
determination, so the board only reads whether the ITA files
could be made for a year the manager enters, nothing assumed
or preselected. It reuses the year-end screen's own checks --
validate_establishment for the establishment and its summary,
validate_cases_for_ita for that year's recordable cases -- so
the board can never disagree with the file screens: a site is
ready exactly when both checks pass. Per site the board counts
the summary state (present, certified, or missing), the
recordable cases, the establishment problems, and the case
problems, and names the first problem; case problems name the
case number only, never an employee. The ready share is
Decimal, undefined when there are no sites. Editing a site,
entering its summary, or completing a case on their screens
moves the board.
"""

import csv
import io
from typing import TypedDict
from urllib.parse import quote

from .. import forms as formlib
from .. import store
from .boards_common import share as _share
from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell


class _Row(TypedDict):
    site: Row
    ready: bool
    summary: str
    cases: int
    establishment: int
    case_problems: int
    first: str


class ItaBoardMixin(PageMixin):
    def _ita_board_year(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[int | None, Response | None]:
        text = q.get("year", "").strip()
        if not text:
            if csv_export:
                body = (
                    self.errors_block(
                        [
                            (
                                "year is empty; enter the year "
                                "(YYYY) the board CSV is read for — it "
                                "is named in every row."
                            )
                        ]
                    )
                    + "<p><a href='/ita-board'>ITA board</a></p>"
                )
                return None, self.html("ITA board", body)
            return None, None
        if len(text) != 4 or not text.isdigit() or int(text) < 1900:
            body = (
                self.errors_block(
                    [
                        (
                            f"year '{text}' is not a valid year; "
                            "enter the four-digit year to read the "
                            "board for. No counts are shown for it."
                        )
                    ]
                )
                + "<p><a href='/ita-board'>ITA board</a></p>"
            )
            return None, self.html("ITA board", body)
        return int(text), None

    def _ita_board_rows(self, conn: Connection, year: int) -> list[_Row]:
        company = store.get_setting(conn, "company_name")
        rows: list[_Row] = []
        sites = conn.execute("SELECT * FROM sites ORDER BY name, id").fetchall()
        for site in sites:
            summary: Row | None = conn.execute(
                "SELECT * FROM annual_summaries WHERE site_id=? AND year=?",
                (site["id"], year),
            ).fetchone()
            cases = store.recordable_cases(
                conn, f"{year}-01-01", f"{year}-12-31", int(site["id"])
            )
            establishment = formlib.validate_establishment(site, company, summary)
            case_problems = formlib.validate_cases_for_ita(cases)
            problems = establishment + case_problems
            rows.append(
                {
                    "site": site,
                    "ready": not problems,
                    "summary": (
                        "missing"
                        if summary is None
                        else "certified"
                        if str(summary["certified_by"]).strip()
                        else "present"
                    ),
                    "cases": len(cases),
                    "establishment": len(establishment),
                    "case_problems": len(case_problems),
                    "first": problems[0] if problems else "",
                }
            )
        return rows

    def ita_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        year, bad = self._ita_board_year(q, csv_export=False)
        if bad is not None:
            return bad
        form = (
            "<form method='get' class='card'><h2>Read the board for</h2>"
            "<label>Year (YYYY)</label>"
            f"<input name='year' value='{esc(q.get('year', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>ITA board</h1>"
            "<p>Every establishment from the "
            "<a href='/sites'>Sites register</a> for the year you "
            "enter: ready when its ITA files could be made under "
            "the year-end screen's own establishment and case "
            "checks, with the first problem named. Whether an "
            "establishment must submit is your determination; "
            "the board reads file readiness only. Edit a site, "
            "enter its summary, or complete a case on their "
            "screens and the board moves.</p>"
        )
        if year is None:
            recorded = conn.execute(
                "SELECT name FROM sites ORDER BY name, id"
            ).fetchall()
            stub_rows = "".join(
                f"<tr><td>{esc(name)}</td></tr>" for (name,) in recorded
            )
            body = (
                intro + "<p>Enter the year to read each "
                "establishment's ITA readiness; no year is "
                "assumed. One row per site recorded:</p>"
                f"<div class='card'><b>sites: {len(recorded)}</b>"
                " · ready share: undefined</div>"
                + form
                + "<table><tr><th>Site</th></tr>"
                + stub_rows
                + "</table>"
            )
            return self.html("ITA board", body)
        rows = self._ita_board_rows(conn, year)
        ready = [r for r in rows if r["ready"]]
        present = [r for r in rows if r["summary"] != "missing"]
        certified = [r for r in rows if r["summary"] == "certified"]
        body = (
            intro + f"<p>Year {year}.</p>"
            f"<div class='card'><b>sites: {len(rows)}</b>"
            f" · ready: {len(ready)}"
            f" · not ready: {len(rows) - len(ready)}"
            f" · ready share: {_share(len(ready), len(rows))}"
            f" · summaries present: {len(present)}"
            f" · certified: {len(certified)}"
            f" · recordable cases: {sum(int(r['cases']) for r in rows)}"
            " · establishment problems: "
            f"{sum(int(r['establishment']) for r in rows)}"
            f" · case problems: {sum(int(r['case_problems']) for r in rows)}"
            "</div>" + form + f"<p><a href='/ita-board.csv?year={quote(str(year))}'>"
            "Download board CSV</a></p>" + self._ita_board_table(rows)
        )
        return self.html("ITA board", body)

    def _ita_board_table(self, rows: list[_Row]) -> str:
        body = ""
        for row in rows:
            site = row["site"]
            body += (
                f"<tr><td>{esc(site['name'])}</td>"
                f"<td>{'ready' if row['ready'] else 'not ready'}</td>"
                f"<td>{esc(row['summary'])}</td>"
                f"<td>{row['cases']}</td>"
                f"<td>{row['establishment']}</td>"
                f"<td>{row['case_problems']}</td>"
                f"<td>{esc(row['first'])}</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>ITA readiness</th>"
            "<th>Summary</th><th>Recordable cases</th>"
            "<th>Establishment problems</th><th>Case problems</th>"
            "<th>First problem</th></tr>" + body + "</table>"
        )

    def ita_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        year, bad = self._ita_board_year(q, csv_export=True)
        if bad is not None:
            return bad
        assert year is not None
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "year",
                "site",
                "readiness",
                "summary",
                "recordable_cases",
                "establishment_problems",
                "case_problems",
                "first_problem",
            ]
        )
        for row in self._ita_board_rows(conn, year):
            site = row["site"]
            values: list[object] = [
                year,
                site["name"],
                "ready" if row["ready"] else "not ready",
                row["summary"],
                row["cases"],
                row["establishment"],
                row["case_problems"],
                row["first"],
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("ita-board.csv", out.getvalue())
