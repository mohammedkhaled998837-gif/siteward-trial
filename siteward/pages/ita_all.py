"""ITA CSV downloads covering all establishments."""

from collections.abc import Callable, Iterable, Mapping
from typing import cast

from .. import forms as formlib
from .. import store
from .common import (
    Connection,
    Fields,
    Files,
    PageMixin,
    Response,
    Row,
    esc,
)

# Typed views of helpers not annotated in their own modules yet;
# each signature is the one the helper implements.
validate_establishment = cast(
    Callable[[Row, str, Row | None], list[str]], formlib.validate_establishment
)
summary_totals = cast(Callable[[Iterable[Row]], dict[str, int]], formlib.summary_totals)
ita_300a_csv = cast(
    Callable[[Row, str, int, Row | None, Mapping[str, int]], str],
    formlib.ita_300a_csv,
)
validate_cases_for_ita = cast(
    Callable[[Iterable[Row]], list[str]], formlib.validate_cases_for_ita
)
ita_cases_csv = cast(Callable[[Row, int, Iterable[Row]], str], formlib.ita_cases_csv)


class ItaAllMixin(PageMixin):
    # YearEndMixin and YearFormsMixin provide these earlier in the
    # SitewardApp MRO.
    def _bad_year(self, q: Fields) -> Response | None:
        raise NotImplementedError

    def _summary_row(self, conn: Connection, site_id: int, year: int) -> Row | None:
        raise NotImplementedError

    def _imported_hours(self, conn: Connection, site: Row, year: int) -> object:
        raise NotImplementedError

    def ita_300a_all(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        bad = self._bad_year(q)
        if bad is not None:
            return bad
        year = int(q.get("year") or self.today_fn().year)
        company = store.get_setting(conn, "company_name")
        sites: list[Row] = [
            s
            for s in conn.execute("SELECT * FROM sites ORDER BY name")
            if s["log_arrangement"] != "shared_log"
        ]
        errors: list[str] = []
        for site in sites:
            summary = self._summary_row(conn, site["id"], year)
            for error in validate_establishment(site, company, summary):
                errors.append(f"{site['name']}: {error}")
            totals = summary_totals(
                self.log_cases(conn, f"{year}-01-01", f"{year}-12-31", site)
            )
            for error in formlib.stale_certification_errors(
                summary, totals, self._imported_hours(conn, site, year)
            ):
                errors.append(f"{site['name']}: {error}")
        if errors or not sites:
            return self.html(
                "ITA CSV not ready",
                "<h1>ITA 300A CSV (all establishments) — not ready</h1>"
                "<div class='err'><b>No file was produced.</b> "
                "Fix these:</div><ul>"
                + "".join(f"<li>{esc(e)}</li>" for e in (errors or ["No sites exist."]))
                + "</ul>",
            )
        lines: list[str] = []
        for site in sites:
            summary = self._summary_row(conn, site["id"], year)
            cases = self.log_cases(conn, f"{year}-01-01", f"{year}-12-31", site)
            totals = summary_totals(cases)
            text = ita_300a_csv(site, company, year, summary, totals)
            rows = text.strip().split("\r\n")
            if not lines:
                lines.append(rows[0])
            lines.append(rows[1])
        return self.download(f"ita-300a-all-{year}.csv", "\r\n".join(lines) + "\r\n")

    def ita_cases_all(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        bad = self._bad_year(q)
        if bad is not None:
            return bad
        year = int(q.get("year") or self.today_fn().year)
        sites: list[Row] = [
            s
            for s in conn.execute("SELECT * FROM sites ORDER BY name")
            if s["log_arrangement"] != "shared_log"
        ]
        all_cases: list[Row] = []
        for site in sites:
            all_cases.extend(
                self.log_cases(conn, f"{year}-01-01", f"{year}-12-31", site)
            )
        errors = validate_cases_for_ita(all_cases)
        if errors:
            return self.html(
                "ITA case CSV not ready",
                "<h1>ITA case CSV (all establishments) — not ready</h1>"
                "<div class='err'><b>No file was produced.</b> "
                "Fix these:</div><ul>"
                + "".join(f"<li>{esc(e)}</li>" for e in errors)
                + "</ul>",
            )
        lines: list[str] = []
        for site in sites:
            cases = self.log_cases(conn, f"{year}-01-01", f"{year}-12-31", site)
            if not cases:
                continue
            text = ita_cases_csv(site, year, cases)
            rows = text.strip().split("\r\n")
            if not lines:
                lines.append(rows[0])
            lines.extend(rows[1:])
        if not lines:
            header = ",".join(formlib.ITA_CASE_COLUMNS)
            lines = [header]
            lines = [header]
        return self.download(f"ita-cases-all-{year}.csv", "\r\n".join(lines) + "\r\n")
