"""Year board: Form 300A summaries per site at an entered year.

A view over the annual summaries the 300A screens record, not a
second register. The annual summary is certified by a company
executive under 29 CFR 1904.32
(https://www.osha.gov/laws-regs/regulations/standardnumber/1904/1904.32);
the board invents no deadline or figure, and the year is entered
by the manager, never assumed. Per site it shows whether that
year's summary is present, certified (certifier and date named),
a draft with figures entered but not certified, or missing, and
the certified share of the sites that owe a separate summary in
Decimal (undefined when none does). A short-term site whose
records are kept on another establishment's log, a site opened
after the entered year, and a site closed before it owe no
separate summary for that year and count apart, never as
missing. Summaries for other years count apart and never
stand in for the entered year. Saving or clearing a
certification on the 300A screen moves the board.
"""

import csv
import io
import re
from urllib.parse import quote

from .boards_common import share as _share
from .common import Connection, Fields, Files, PageMixin, Response, esc
from .drills_actions import csv_cell


class _Site:
    def __init__(self, name: str) -> None:
        self.name = name
        self.state = "missing"
        self.detail = ""
        self.certified_by = ""
        self.certified_date = ""
        self.employees = ""
        self.hours = ""


class YearBoardMixin(PageMixin):
    def _year_board_sites(
        self, conn: Connection, year: int | None
    ) -> tuple[list[_Site], int]:
        sites: dict[int, _Site] = {}
        for row in conn.execute("SELECT * FROM sites ORDER BY name, id"):
            site = _Site(str(row["name"]))
            if year is not None:
                if str(row["opened_date"]) > f"{year}-12-31" or (
                    row["closed_date"] and str(row["closed_date"]) < f"{year}-01-01"
                ):
                    site.state = "not operating in year"
                    site.detail = (
                        f"opened {row['opened_date']}"
                        if str(row["opened_date"]) > f"{year}-12-31"
                        else f"closed {row['closed_date']}"
                    )
                elif row["log_arrangement"] == "shared_log":
                    site.state = "shared log"
                    site.detail = f"shared log with {row['shared_log_with']}"
            sites[int(row["id"])] = site
        other_years = 0
        if year is not None:
            for row in conn.execute(
                "SELECT * FROM annual_summaries ORDER BY year, site_id"
            ):
                if int(row["year"]) != year:
                    other_years += 1
                    continue
                found = sites.get(int(row["site_id"]))
                if found is None or found.state != "missing":
                    continue
                found.employees = str(row["annual_average_employees"] or "")
                found.hours = str(row["total_hours_worked"] or "")
                if row["certified_by"] and row["certified_date"]:
                    found.state = "certified"
                    found.certified_by = str(row["certified_by"])
                    found.certified_date = str(row["certified_date"])
                else:
                    found.state = "draft"
        return sorted(sites.values(), key=lambda s: s.name), other_years

    def _year_board_inputs(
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
                    + "<p><a href='/year-board'>Year board</a></p>"
                )
                return None, self.html("Year board", body)
            return None, None
        if not re.fullmatch(r"\d{4}", text):
            body = (
                self.errors_block(
                    [
                        (
                            f"year '{text}' is not a four-digit year; "
                            "enter the year to read the board for. "
                            "No counts are shown for it."
                        )
                    ]
                )
                + "<p><a href='/year-board'>Year board</a></p>"
            )
            return None, self.html("Year board", body)
        return int(text), None

    def year_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        year, bad = self._year_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        sites, other_years = self._year_board_sites(conn, year)
        form = (
            "<form method='get' class='card'><h2>Read the board for</h2>"
            "<label>Year (YYYY)</label>"
            f"<input name='year' value='{esc(q.get('year', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Year board</h1>"
            "<p>Form 300A annual summaries per site, from the "
            "<a href='/year'>year-end screens</a>: certified, draft "
            "with figures entered but not certified, or missing for "
            "the year you enter. No year is assumed. Save or clear "
            "a certification on the 300A screen and the board "
            "moves.</p>"
        )
        if year is None:
            body = (
                intro + "<p>Enter the year to read which sites have "
                "certified that year's summary; no year is assumed.</p>"
                f"<div class='card'><b>sites: {len(sites)}</b>"
                " · certified share: undefined</div>"
                + form
                + self._year_board_table(sites, None)
            )
            return self.html("Year board", body)
        present = sum(1 for s in sites if s.state in ("certified", "draft"))
        certified = sum(1 for s in sites if s.state == "certified")
        draft = sum(1 for s in sites if s.state == "draft")
        missing = sum(1 for s in sites if s.state == "missing")
        no_separate = len(sites) - present - missing
        body = (
            intro + f"<p>Year {year}.</p>"
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · summaries present: {present}"
            f" · certified: {certified}"
            f" · draft: {draft}"
            f" · missing: {missing}"
            f" · no separate summary: {no_separate}"
            f" · certified share: {_share(certified, present + missing)}"
            f" · other-year summaries: {other_years}</div>"
            + form
            + f"<p><a href='/year-board.csv?year={quote(str(year))}'>"
            "Download board CSV</a></p>" + self._year_board_table(sites, year)
        )
        return self.html("Year board", body)

    def _year_board_table(self, sites: list[_Site], year: int | None) -> str:
        rows = ""
        for site in sites:
            if year is None:
                state = "enter a year"
                detail = ""
            elif site.state == "certified":
                state = "certified"
                detail = (
                    f"{esc(site.certified_by)} on "
                    f"{esc(site.certified_date)} · average employees "
                    f"{esc(site.employees)} · hours {esc(site.hours)}"
                )
            elif site.state == "draft":
                state = "draft, not certified"
                detail = (
                    f"average employees {esc(site.employees)} · hours {esc(site.hours)}"
                )
            elif site.state == "missing":
                state = f"no {year} summary"
                detail = ""
            elif site.state == "not operating in year":
                state = f"not operating in {year}"
                detail = esc(site.detail)
            else:
                state = site.state
                detail = esc(site.detail)
            rows += (
                f"<tr><td>{esc(site.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{detail}</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>300A summary</th>"
            "<th>Certification</th></tr>" + rows + "</table>"
        )

    def year_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        year, bad = self._year_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert year is not None
        sites, _other = self._year_board_sites(conn, year)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "year",
                "site",
                "state",
                "certified_by",
                "certified_date",
                "annual_average_employees",
                "total_hours_worked",
            ]
        )
        for site in sites:
            values: list[object] = [
                year,
                site.name,
                site.state,
                site.certified_by,
                site.certified_date,
                site.employees,
                site.hours,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("year-board.csv", out.getvalue())
