"""ITA CSV download and received-file check pages for one establishment."""

from collections.abc import Callable, Iterable, Mapping
from typing import cast

from .. import forms as formlib
from .. import ita_templates, store
from ..ita_check import ItaCheckResult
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


check_ita_file = cast(
    Callable[[bytes, str, str], ItaCheckResult], ita_templates.check_ita_file
)


class YearItaMixin(PageMixin):
    # YearEndMixin provides these earlier in the SitewardApp MRO.
    def _bad_year(self, q: Fields) -> Response | None:
        raise NotImplementedError

    def _bad_site(self, conn: Connection, q: Fields) -> Response | None:
        raise NotImplementedError

    def _year_site(self, conn: Connection, q: Fields) -> tuple[int, Row | None]:
        raise NotImplementedError

    # YearFormsMixin provides these earlier in the SitewardApp MRO.
    def _summary_row(self, conn: Connection, site_id: int, year: int) -> Row | None:
        raise NotImplementedError

    def _imported_hours(self, conn: Connection, site: Row, year: int) -> object:
        raise NotImplementedError

    def ita_check(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        form = """
        <h1>Check an ITA file</h1>
        <p>Read back an ITA CSV you received or kept — from another
        system, a prior year, or a returned file — before uploading it.
        Checking writes nothing to your records; there is nothing to
        undo. Every error is listed at once with its file line (the header is line 1) 
        and column,
        and any error means 0 accepted.</p>
        <form method='post' action='/ita/check'
        enctype='multipart/form-data' class='card'>
        <label>File kind</label>
        <select name='kind' required>
          <option value=''>— choose —</option>
          <option value='300a'>300A summary</option>
          <option value='cases'>300/301 cases</option>
        </select>
        <label>File encoding (Excel on Windows often saves Arabic as
        Windows-1256)</label>
        <select name='encoding' required>
          <option value=''>— choose —</option>
          <option value='utf-8'>UTF-8</option>
          <option value='windows-1256'>Windows-1256</option>
        </select>
        <input type='file' name='file' accept='.csv' required>
        <button>Check file</button></form>
        <p class='small'>Rules: OSHA ITA CSV specifications (December
        2026) and the official template headers; the 300A template's
        column 2 is <code>ein</code> where the specification says
        <code>ein_number</code> — that difference is named, never
        silently accepted. Privacy-concern names must stay out of the
        case file (1904.29(b)(7)–(9)); Siteward does not detect names.</p>
        """
        if method != "POST":
            return self.html("Check an ITA file", form)
        if "file" not in files:
            return self.html(
                "Check an ITA file",
                form + self.errors_block(["Choose a file. 0 accepted."]),
            )
        filename, _ctype, data = files["file"]
        result = check_ita_file(data, f.get("kind", ""), f.get("encoding", ""))
        delimiter_name = "semicolon (;)" if result["delimiter"] == ";" else "comma (,)"
        body = (
            form
            + f"""
        <div class='card'><h2>{esc(filename)}</h2>
        <p>Kind: {esc(result["kind"] or "(not chosen)")} · Encoding:
        {esc(result["encoding"] or "(not chosen)")} · Delimiter:
        {delimiter_name} · {result["bytes"]} bytes · SHA-256
        <code>{result["sha256"]}</code></p>
        <p>Rows read: {result["rows"]} · Columns: {result["columns"]} ·
        Excluded/malformed rows: {result.get("excluded_rows", 0)} ·
        <b>Accepted rows: {result["accepted_rows"]}</b>
        {"(0 accepted — fix every error below)" if result["errors"] else ""}
        </p>
        <p>Establishments read back:
        {esc(", ".join(result["names"])) or "(none)"}</p></div>
        """
        )
        if result["errors"]:
            body += (
                "<div class='err'><b>0 accepted.</b> "
                f"{len(result['errors'])} error(s):</div><ul>"
                + "".join(f"<li>{esc(e)}</li>" for e in result["errors"])
                + "</ul>"
            )
        if result["warnings"]:
            body += (
                "<div class='warn'><b>Warnings</b> (separate from "
                "errors):</div><ul>"
                + "".join(f"<li>{esc(w)}</li>" for w in result["warnings"])
                + "</ul>"
            )
        if result["column_counts"]:
            rows = "".join(
                f"<tr><td>{esc(c)}</td><td>{nonempty}</td><td>{empty}</td></tr>"
                for c, nonempty, empty in result["column_counts"]
            )
            counted = (
                result["column_counts"][0][1] + result["column_counts"][0][2]
                if result["column_counts"]
                else 0
            )
            body += (
                "<div class='card'><h2>Every column accounted</h2>"
                f"<p>Column counts cover {counted} row(s); "
                f"excluded/malformed rows: "
                f"{result.get('excluded_rows', 0)}; "
                f"{counted} + {result.get('excluded_rows', 0)} = "
                f"{result['rows']} rows read.</p>"
                "<table><tr><th>Column</th><th>Non-empty</th>"
                f"<th>Empty</th></tr>{rows}</table></div>"
            )
        return self.html("Check an ITA file", body)

    def ita_300a(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        year, site = self._year_site(conn, q)
        bad = self._bad_year(q) or self._bad_site(conn, q)
        if bad is not None:
            return bad
        if site is None:
            return self.html("ITA CSV", "<p>Create a site first.</p>")
        if site["log_arrangement"] == "shared_log":
            return self.shared_log_refusal(conn, site, year, "ITA 300A CSV")
        summary = self._summary_row(conn, site["id"], year)
        company = store.get_setting(conn, "company_name")
        errors = validate_establishment(site, company, summary)
        if errors:
            return self.html(
                "ITA CSV not ready",
                "<h1>ITA 300A CSV — not ready</h1>"
                "<div class='err'><b>No file was produced.</b> Fix these:</div><ul>"
                + "".join(f"<li>{esc(e)}</li>" for e in errors)
                + "</ul>"
                f"<p><a href='/sites/{site['id']}'>Site details</a> · "
                f"<a href='/forms/300a?site={site['id']}&amp;year={year}'>"
                "300A summary</a> · <a href='/settings'>Settings</a></p>",
            )
        cases = self.log_cases(conn, f"{year}-01-01", f"{year}-12-31", site)
        totals = summary_totals(cases)
        stale = formlib.stale_certification_errors(
            summary, totals, self._imported_hours(conn, site, year)
        )
        if stale:
            return self.html(
                "ITA CSV not ready",
                "<h1>ITA 300A CSV — not ready</h1>"
                "<div class='err'><b>No file was produced.</b> Fix these:</div><ul>"
                + "".join(f"<li>{esc(e)}</li>" for e in stale)
                + "</ul>"
                f"<p><a href='/forms/300a?site={site['id']}&amp;year={year}'>"
                "300A summary</a></p>",
            )
        text = ita_300a_csv(site, company, year, summary, totals)
        return self.download(f"ita-300a-{site['name']}-{year}.csv", text)

    def ita_cases(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        year, site = self._year_site(conn, q)
        bad = self._bad_year(q) or self._bad_site(conn, q)
        if bad is not None:
            return bad
        if site is None:
            return self.html("ITA CSV", "<p>Create a site first.</p>")
        if site["log_arrangement"] == "shared_log":
            return self.shared_log_refusal(conn, site, year, "ITA 300/301 case CSV")
        cases = self.log_cases(conn, f"{year}-01-01", f"{year}-12-31", site)
        errors = validate_cases_for_ita(cases)
        if errors:
            return self.html(
                "ITA case CSV not ready",
                "<h1>ITA 300/301 case CSV — not ready</h1>"
                "<div class='err'><b>No file was produced.</b> Fix these:</div><ul>"
                + "".join(f"<li>{esc(e)}</li>" for e in errors)
                + "</ul>",
            )
        text = ita_cases_csv(site, year, cases)
        return self.download(f"ita-cases-{site['name']}-{year}.csv", text)
