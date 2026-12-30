"""Year-end overview and confidential privacy case list pages."""

import unicodedata

from .. import forms as formlib
from .. import rules
from .common import (
    Connection,
    Fields,
    Files,
    PageMixin,
    Response,
    Row,
    esc,
)


class YearEndMixin(PageMixin):
    @staticmethod
    def _address_control_code(raw: str) -> str | None:
        # Read as typed: strip() would hide a whitespace control
        # character (VT/FF/NEL) around the value and silently show
        # the clean year/site. Tab is ordinary whitespace.
        bad = next(
            (ch for ch in raw if ch != "\t" and unicodedata.category(ch) == "Cc"),
            None,
        )
        return f"U+{ord(bad):04X}" if bad is not None else None

    def _bad_year(self, q: Fields) -> Response | None:
        # Presence as typed: only an absent year opens the current
        # year. A present-but-blank year is refused by name, never
        # silently replaced, and a control character (tab aside)
        # is refused with its code instead of being trimmed away
        # into the clean year.
        if "year" not in q:
            return None
        raw = q["year"]
        bad = next(
            (ch for ch in raw if ch != "\t" and unicodedata.category(ch) == "Cc"),
            None,
        )
        if bad is not None:
            return self.html(
                "Year",
                self.errors_block(
                    [
                        (
                            "Year contains a control character "
                            f"(U+{ord(bad):04X}); remove it. "
                            "Nothing was produced."
                        )
                    ]
                ),
            )
        if not raw.strip(" \t"):
            return self.html(
                "Year",
                self.errors_block(
                    [
                        (
                            "Year '' is blank — type a calendar year "
                            "(e.g. 2027), or leave the year out of "
                            "the address to open the current year. "
                            "Nothing was produced."
                        )
                    ]
                ),
            )
        canonical = formlib.canonical_whole_number(raw)
        digits = (canonical or "").lstrip("0")
        if (
            canonical is None
            or len(digits) > 4
            or not 1900 <= int(digits or "0") <= 2100
        ):
            return self.html(
                "Year",
                self.errors_block(
                    [
                        (
                            f"Year '{raw}' is not a calendar year "
                            "(a whole year, e.g. 2027). Nothing was produced."
                        )
                    ]
                ),
            )
        return None

    def _bad_site(self, conn: Connection, q: Fields) -> Response | None:
        """Named 404 for a site parameter that is not an existing
        establishment: falling back to the first site
        showed its privacy names and wrote/cleared its 300A
        certification under a ghost URL. No site parameter at all
        still means the first establishment; a present-but-blank
        or control-padded one is refused by name instead of
        silently showing that first establishment."""
        if "site" not in q:
            return None
        raw = q["site"]
        code = self._address_control_code(raw)
        if code is not None or not raw.strip(" \t"):
            reason = (
                f"site contains a control character ({code})"
                if code is not None
                else "site is blank"
            )
            return self.html(
                "Site not found",
                f"<h1>{esc(reason)}</h1>"
                "<div class='err'><b>Nothing was produced or saved.</b> "
                f"{esc(reason)}; name an establishment in the address "
                "or leave it out for the first establishment, instead "
                "of showing another site's records.</div>"
                "<p><a href='/year'>Year-end forms</a></p>",
                status="404 Not Found",
            )
        # One whole-number guard: a superscript digit passes
        # isdigit() but int() raises on it, and Arabic-Indic digits
        # are read in their canonical spelling. A number too large
        # for a stored id does not exist and is never handed to
        # int() or the database.
        canonical = formlib.canonical_whole_number(raw)
        digits = (canonical or "").lstrip("0") or "0"
        if (
            canonical is not None
            and len(digits) <= 19
            and int(digits) <= 9223372036854775807
            and conn.execute(
                "SELECT 1 FROM sites WHERE id=?", (int(digits),)
            ).fetchone()
            is not None
        ):
            return None
        return self.html(
            "Site not found",
            f"<h1>Site '{esc(raw)}' does not exist</h1>"
            "<div class='err'><b>Nothing was produced or saved.</b> "
            f"Site '{esc(raw)}' does not exist; choose an "
            "establishment from the year-end screen instead of "
            "showing another site's records.</div>"
            "<p><a href='/year'>Year-end forms</a></p>",
            status="404 Not Found",
        )

    def _year_site(self, conn: Connection, q: Fields) -> tuple[int, Row | None]:
        try:
            year = int(q.get("year") or self.today_fn().year)
        except ValueError:
            year = self.today_fn().year
        site_id = q.get("site")
        site: Row | None = None
        # Canonical spelling only; a bad site is refused by name in
        # _bad_site before anything is produced or saved, so the
        # fallback below never serves a ghost URL.
        canonical = formlib.canonical_whole_number(site_id)
        digits = (canonical or "").lstrip("0") or "0"
        if (
            canonical is not None
            and len(digits) <= 19
            and int(digits) <= 9223372036854775807
        ):
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (int(digits),)
            ).fetchone()
        if site is None:
            site = conn.execute("SELECT * FROM sites ORDER BY name LIMIT 1").fetchone()
        return year, site

    def year_page(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        bad = self._bad_year(q) or self._bad_site(conn, q)
        year, site = self._year_site(conn, q)
        if bad is not None:
            return bad
        body = f"""
        <h1>Year-end forms</h1>
        <form method='get' class='card'>
        <label>Establishment</label><select name='site'>
        {self.site_options(conn, site["id"] if site else "")}</select>
        <label>Calendar year</label>
        <input type='number' name='year' value='{year}'>
        <button>Show</button></form>"""
        if site is None:
            body += "<p>Create a site first (<a href='/sites'>Sites</a>).</p>"
            return self.html("Year-end", body)
        cases = self.log_cases(conn, f"{year}-01-01", f"{year}-12-31", site)
        case_links = (
            "".join(
                f"<li>{esc(c['case_number'])} — "
                f"{esc('Privacy Case' if c['privacy_case'] else c['employee_name'])}, "
                f"{esc(c['incident_date'])}: "
                f"<a href='/incidents/{c['id']}/301'>301 report</a></li>"
                for c in cases
            )
            or "<li>No recordable cases this year.</li>"
        )
        if site["log_arrangement"] == "shared_log":
            body += (
                f"<div class='warn'><b>Shared log:</b> "
                f"{esc(site['name'])} is short-term and its "
                f"records are kept with {esc(site['shared_log_with'])}"
                "'s 300 Log (1904.30); no separate log, summary, "
                "or ITA file is produced for it.</div>"
            )
        else:
            _main, shared = self.log_site_ids(conn, site)
            if shared:
                body += (
                    "<div class='warn'><b>Shared log:</b> this "
                    "establishment's log also holds records for "
                    + esc(", ".join(s["name"] for s in shared))
                    + " (1904.30).</div>"
                )
        body += f"""
        <div class='card'><h2>{esc(site["name"])} — {year}</h2>
        <p><a href='/forms/300?site={site["id"]}&amp;year={year}'>
        OSHA 300 Log (printable)</a></p>
        <p><a href='/forms/300a?site={site["id"]}&amp;year={year}'>
        OSHA 300A Summary — totals, certification, posting</a></p>
        <p><a href='/forms/privacy-list?site={site["id"]}&amp;year={year}'>
        Confidential privacy case list — case numbers and names, kept
        separate from the 300 Log (1904.29(b)(7)–(9))</a></p>
        <p>301 incident reports:</p><ul>{case_links}</ul>
        <p><a href='/ita/300a.csv?site={site["id"]}&amp;year={year}'>
        ITA 300A summary CSV (this establishment)</a> ·
        <a href='/ita/cases.csv?site={site["id"]}&amp;year={year}'>
        ITA 300/301 case-detail CSV (this establishment)</a> ·
        <a href='/ita/300a-all.csv?year={year}'>
        ITA 300A CSV (all establishments, one row each)</a> ·
        <a href='/ita/cases-all.csv?year={year}'>
        ITA case-detail CSV (all establishments)</a> ·
        <a href='/ita/check'>Check a received ITA file</a></p>
        <p>Coverage inputs for {esc(site["name"])}: size category
        {esc(site["size_code"]) or "(not chosen)"} (1 = under 20, 21 = 20–99,
        22 = 100–249, 3 = 250+ peak employees), NAICS
        {esc(site["naics_code"]) or "(not entered)"}, establishment type
        {esc(site["establishment_type"]) or "(not chosen)"}. Confirm
        against the bands below whether this establishment must submit;
        Siteward does not decide coverage for you.</p>
        <p>Keep the 300 Log, privacy case list, 300A Summary, and 301
        reports for 5 years following the year they cover (1904.33).
        Employee access follows 1904.35; copies for an authorized
        government representative are due within 4 business hours
        (1904.40).</p>
        <p class='small'>Electronic submission through OSHA's Injury
        Tracking Application is due March 2 of the following year for
        establishments covered by 1904.41 (for example 20–249 employees in
        a listed industry, 250+ employees required to keep records, and
        100+ in listed high-hazard industries for case data). Whether this
        establishment must submit is your determination to confirm against
        <a href='{rules.SUBPART_D}'>1904.41</a> and the
        <a href='{rules.OSHA_ITA}'>ITA page</a>; Siteward prepares the file
        either way. CSV format:
        <a href='{rules.ITA_CSV_SPEC}'>OSHA ITA CSV specifications</a>.</p>
        </div>"""
        return self.html("Year-end", body)

    def privacy_list(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        bad = self._bad_year(q) or self._bad_site(conn, q)
        year, site = self._year_site(conn, q)
        if bad is not None:
            return bad
        if site is not None and site["log_arrangement"] == "shared_log":
            return self.shared_log_refusal(
                conn, site, year, "Confidential privacy case list"
            )
        if site is None:
            return self.html("Privacy case list", "<p>Create a site first.</p>")
        cases = [
            c
            for c in self.log_cases(conn, f"{year}-01-01", f"{year}-12-31", site)
            if c["privacy_case"]
        ]
        rows = "".join(
            f"<tr><td>{esc(c['case_number'])}</td>"
            f"<td>{esc(c['employee_name'])}</td>"
            f"<td>{esc(c['incident_date'])}</td></tr>"
            for c in cases
        )
        body = f"""
        <h1>Confidential privacy case list — {esc(site["name"])}, {year}</h1>
        <div class='warn'><b>Confidential — keep this list separate from
        the OSHA 300 Log.</b> Privacy-concern cases are entered on the
        log as "Privacy Case" without the employee's name, and the
        employer keeps a separate confidential list of case numbers and
        employee names (1904.29(b)(7)–(9),
        <a href='{rules.SUBPART_D}'>1904.29</a>). Keep it with the
        records for 5 years following the year it covers (1904.33);
        employee access follows 1904.35.</div>
        <div class='card'><table><tr><th>Case number</th>
        <th>Employee name</th><th>Date of injury/illness</th></tr>
        {rows or "<tr><td colspan='3'>No privacy cases this year.</td></tr>"}
        </table></div>
        <p class='noprint'><button onclick='window.print()'>Print</button></p>"""
        return self.html("Privacy case list", body)
