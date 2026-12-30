"""Printable OSHA 300 Log page."""

from collections.abc import Callable, Iterable
from typing import cast

from .. import forms as formlib
from .. import rules, store
from .common import Connection, Fields, Files, PageMixin, Response, Row, esc

# Typed views of helpers not annotated in their own modules yet;
# each signature is the one the helper implements.
summary_totals = cast(Callable[[Iterable[Row]], dict[str, int]], formlib.summary_totals)
case_day_counts = cast(
    Callable[[str, object, object], tuple[int, int]], rules.case_day_counts
)


class YearForm300Mixin(PageMixin):
    # YearEndMixin provides these earlier in the SitewardApp MRO.
    def _bad_year(self, q: Fields) -> Response | None:
        raise NotImplementedError

    def _bad_site(self, conn: Connection, q: Fields) -> Response | None:
        raise NotImplementedError

    def _year_site(self, conn: Connection, q: Fields) -> tuple[int, Row | None]:
        raise NotImplementedError

    def form_300(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        year, site = self._year_site(conn, q)
        bad = self._bad_year(q) or self._bad_site(conn, q)
        if bad is not None:
            return bad
        if site is None:
            return self.html("Form 300", "<p>Create a site first.</p>")
        if site["log_arrangement"] == "shared_log":
            return self.shared_log_refusal(conn, site, year, "OSHA Form 300")
        cases = self.log_cases(conn, f"{year}-01-01", f"{year}-12-31", site)
        totals = summary_totals(cases)
        company = store.get_setting(conn, "company_name")
        rows = ""
        for c in cases:
            checks = {k: ("✓" if c["outcome"] == k else "") for k in "GHIJ"}
            month_day = (
                f"{int(c['incident_date'][5:7])}/{int(c['incident_date'][8:10])}"
            )
            description_f = c["description"]
            if c["body_part"]:
                description_f += f" — {c['body_part']}"
            if c["object_substance"]:
                description_f += f" — {c['object_substance']}"
            name = "Privacy Case" if c["privacy_case"] else c["employee_name"]
            counted = case_day_counts(
                c["outcome"], c["days_away"], c["restriction_days"]
            )
            rows += (
                f"<tr><td>{esc(c['case_number'])}</td>"
                f"<td>{esc(name)}</td>"
                f"<td>{esc(c['job_title'])}</td><td>{month_day}</td>"
                f"<td>{esc(c['location'])}</td>"
                f"<td>{esc(description_f)}</td>"
                f"<td>{checks['G']}</td><td>{checks['H']}</td>"
                f"<td>{checks['I']}</td><td>{checks['J']}</td>"
                f"<td>{counted[0]}</td>"
                f"<td>{counted[1]}</td>"
                f"<td>{esc(rules.CASE_TYPES.get(c['case_type'], ('',))[0])}</td></tr>"
            )
        body = f"""
        <h1>OSHA Form 300 — Log of Work-Related Injuries and Illnesses</h1>
        <p>{esc(company)} · Establishment: {esc(site["name"])},
        {esc(site["street_address"])}, {esc(site["city"])}, {esc(site["state"])}
        {esc(site["zip"])} · Year: {year} · NAICS {esc(site["naics_code"])}</p>
        <table><tr><th>(A) Case no.</th><th>(B) Employee name</th>
        <th>(C) Job title</th><th>(D) Date</th><th>(E) Where event occurred</th>
        <th>(F) Describe injury/illness, body part, object/substance</th>
        <th>(G) Death</th><th>(H) Days away</th>
        <th>(I) Job transfer / restriction</th><th>(J) Other recordable</th>
        <th>(K) Days away</th><th>(L) Days restricted/transferred</th>
        <th>(M) Injury/illness type</th></tr>{rows}
        <tr><th colspan='6'>Totals</th><th>{totals["G"]}</th><th>{totals["H"]}</th>
        <th>{totals["I"]}</th><th>{totals["J"]}</th><th>{totals["K"]}</th>
        <th>{totals["L"]}</th><th>(M1) {totals["M1"]} (M2) {totals["M2"]}
        (M3) {totals["M3"]} (M4) {totals["M4"]} (M5) {totals["M5"]}
        (M6) {totals["M6"]} — {totals["total_cases"]} case(s)</th></tr></table>
        <p class='small'>Each case is classified by its most serious outcome
        (one of G–J); day counts stop at 180. Sources:
        <a href='{rules.OSHA_FORMS}'>OSHA forms</a>,
        <a href='{rules.SUBPART_D}'>1904.29</a>. Keep the log 5 years and
        update it if a case changes (1904.33).</p>
        <p class='noprint'><button onclick='window.print()'>Print</button></p>"""
        return self.html("Form 300", body)
