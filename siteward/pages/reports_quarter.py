"""Quarterly report pages."""

import json
from datetime import date, timedelta

from .. import forms as formlib
from .common import Connection, Fields, Files, Response, esc
from .reports_common import (
    ReportsBaseMixin,
    figures_table,
    reconciliation_table,
    sum_figures,
)


class ReportsQuarterMixin(ReportsBaseMixin):
    def _quarter_bounds(
        self, year: int, quarter: int
    ) -> tuple[str, str, list[tuple[str, str]]]:
        start_month = (quarter - 1) * 3 + 1
        months: list[tuple[str, str]] = []
        for offset in range(3):
            month = start_month + offset
            if month == 12:
                end = date(year, 12, 31)
            else:
                end = date(year, month + 1, 1) - timedelta(days=1)
            months.append((date(year, month, 1).isoformat(), end.isoformat()))
        return months[0][0], months[-1][1], months

    @staticmethod
    def _typed_year_quarter(
        raw_year: str, raw_quarter: str
    ) -> tuple[int, int] | list[str]:
        """Year/quarter as typed, or every refusal naming its value.

        Arabic-Indic digits are read canonically; spellings int()
        silently accepts ("2_026", "+2027") are refused by name, and
        a bad quarter is never blamed on the year.
        """
        errors: list[str] = []
        year_text = formlib.canonical_whole_number(raw_year)
        year = int(year_text) if year_text is not None else 0
        if year_text is None or not 1 <= year <= 9999:
            errors.append(f"year '{raw_year}' is not a calendar year (YYYY, 1-9999).")
        quarter_text = formlib.canonical_whole_number(raw_quarter)
        quarter = int(quarter_text) if quarter_text is not None else 0
        if quarter_text is None or quarter not in (1, 2, 3, 4):
            errors.append(f"quarter '{raw_quarter}' is not a quarter (1-4).")
        if errors:
            return errors
        return year, quarter

    def report_quarter(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        today = self.today_fn()
        # Presence as typed: a present-but-blank year/quarter is
        # refused by name below, never silently replaced by the
        # current year/quarter; only an absent value defaults.
        parsed = self._typed_year_quarter(
            q["year"] if "year" in q else str(today.year),
            q["quarter"] if "quarter" in q else str((today.month - 1) // 3 + 1),
        )
        if isinstance(parsed, list):
            return self.html("Quarterly report", self.errors_block(parsed))
        year, quarter = parsed
        start, end, months = self._quarter_bounds(year, quarter)
        payload = self._period_payload(conn, start, end)
        body = f"""
        <h1>Quarterly report — Q{quarter} {year}</h1>
        <form method='get' class='card noprint'>
        <label>Year</label><input type='number' name='year' value='{year}'>
        <label>Quarter</label><select name='quarter'>
        {
            "".join(
                f"<option"
                f" value='{n}'{' selected' if n == quarter else ''}>Q{n}</option>"
                for n in (1, 2, 3, 4)
            )
        }
        </select><button>Show quarter</button></form>
        <p>{esc(start)} to {esc(end)}. Quarter rates are computed
        from quarter cases and quarter hours, never averaged from
        monthly rates.</p>"""
        body += figures_table(
            "All sites combined — quarter",
            payload["combined"],
            payload["trir_count"],
            payload["trir_label"],
        )
        body += self._site_figures_html(conn, payload, start, end)
        issued = []
        missing = []
        withdrawn = []
        for month_start, month_end in months:
            report, problem = self._issued_state(
                conn, "monthly", month_start, month_end, "monthly report"
            )
            if problem:
                withdrawn.append(problem)
            elif report is None:
                missing.append(f"{month_start} to {month_end}")
            else:
                issued.append(report)
        if missing or withdrawn:
            if missing:
                body += (
                    "<div class='warn'><b>No issued monthly "
                    "report for:</b> "
                    + esc(", ".join(missing))
                    + ". Issue each month from the Month-end "
                    "screen; the quarter reconciliation needs "
                    "the issued monthlies, frozen as "
                    "issued.</div>"
                )
            for problem in withdrawn:
                body += (
                    "<div class='warn'><b>Withdrawn monthly "
                    "report:</b> "
                    + esc(problem)
                    + ", so this quarter cannot be issued "
                    "against the superseded version.</div>"
                )
        else:
            issued_payloads = [json.loads(r["payload"]) for r in issued]
            issued_sum = sum_figures([p["combined"] for p in issued_payloads])
            causes = self._reconciliation_causes(conn, issued, "month")
            body += (
                "<p>Issued monthlies: "
                + "; ".join(
                    f"{r['period_start'][:7]} version {r['version']} by "
                    f"{esc(r['issued_by'])}"
                    for r in issued
                )
                + ".</p>"
            )
            body += reconciliation_table(issued_sum, payload["combined"], causes)
            # Per-site reconciliation: a case/hours move between sites
            # reconciles to zero combined but must be named per site.
            body += self._reconciliation_by_site_html(issued_payloads, payload, causes)
        body += f"""
        <form method='post' action='/reports/quarter/issue'
        class='card noprint'><h2>Issue this quarterly report</h2>
        <input type='hidden' name='year' value='{year}'>
        <input type='hidden' name='quarter' value='{quarter}'>
        <label>Reason (required only when superseding an issued
        quarter)</label><input name='reason'>
        <button>Issue quarterly report</button></form>
        <p class='noprint'><button onclick='window.print()'>Print</button>
        · <a href='/reports'>Month-end</a></p>"""
        return self.html("Quarterly report", body)

    def report_quarter_issue(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method != "POST":
            return self.redirect("/reports/quarter")
        parsed = self._typed_year_quarter(f.get("year", ""), f.get("quarter", ""))
        if isinstance(parsed, list):
            return self.html(
                "Quarterly report",
                self.errors_block([*parsed, "Nothing was issued."]),
            )
        year, quarter = parsed
        start, end, _months = self._quarter_bounds(year, quarter)
        report_id, errors = self._issue_report(
            conn, "quarterly", start, end, f.get("reason", "")
        )
        if errors:
            return self.html("Quarterly report", self.errors_block(errors))
        return self.redirect(f"/reports/issued/{report_id}")
