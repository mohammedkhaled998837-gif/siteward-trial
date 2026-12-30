"""Monthly report CSV download."""

import csv
import io

from .. import rules
from .common import Connection, Fields, Files, Response
from .reports_monthly_rates import (
    ReportsMonthlyRatesMixin,
    _mean_text,
    _median_text,
    mean_dart_days,
    median_dart_days,
)


class ReportsMonthlyCsvMixin(ReportsMonthlyRatesMixin):
    def reports_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        errors = list(self._address_errors) + self._report_errors(conn, q)
        if errors:
            return self.html(
                "Month-end report",
                "<h1>Month-end rates and report</h1>"
                + self.errors_block(errors)
                + "<p>No CSV was produced.</p>",
                "400 Bad Request",
            )
        (start, end, _site_param, site_id, cases, hours, dart, breakdown) = (
            self._report_data(conn, q)
        )
        site_name = "All sites"
        if site_id:
            row = conn.execute(
                "SELECT name FROM sites WHERE id=?", (site_id,)
            ).fetchone()
            site_name = row["name"] if row else "?"
        trir_count, trir_label = self._trir_count(conn, cases)
        deaths = sum(1 for c in cases if c["outcome"] == "G")
        days_away_cases = sum(1 for c in cases if c["outcome"] == "H")
        restricted_cases = sum(1 for c in cases if c["outcome"] == "I")
        lost_time_cases = deaths + days_away_cases
        severity_days = sum(
            k + l_days
            for k, l_days in (
                rules.case_day_counts(
                    c["outcome"], c["days_away"], c["restriction_days"]
                )
                for c in cases
            )
        )
        near_misses = self._near_miss_count(conn, start, end, site_id)
        median_days = median_dart_days(
            [
                sum(
                    rules.case_day_counts(
                        c["outcome"], c["days_away"], c["restriction_days"]
                    )
                )
                for c in cases
                if c["outcome"] in ("H", "I")
            ]
        )
        mean_days = mean_dart_days(
            [
                sum(
                    rules.case_day_counts(
                        c["outcome"], c["days_away"], c["restriction_days"]
                    )
                )
                for c in cases
                if c["outcome"] in ("H", "I")
            ]
        )
        trir_text = (
            self._rate_text(trir_count, hours)
            if trir_count is not None
            else "not chosen - see report"
        )
        trifr_text = (
            self._trifr_text(trir_count, hours)
            if trir_count is not None
            else "not chosen - see report"
        )
        (w_start, w_end, w_hours, w_cases, w_dart, w_trir, _w_deaths) = self._rolling12(
            conn, end, site_id
        )
        rolling_trir_text = (
            self._rate_text(w_trir, w_hours)
            if w_trir is not None
            else "not chosen - see report"
        )
        # Real CSV quoting (a site name carrying a quote, comma or
        # newline must stay one field) and the same formula
        # neutralisation as the owner CSV.
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        writer.writerow(
            [
                "site",
                "period_start",
                "period_end",
                "hours_worked",
                "recordable_cases",
                "deaths",
                "dart_cases",
                "trir",
                "trir_numerator",
                "dart_rate",
                "days_away_cases",
                "dafw_rate",
                "restricted_cases",
                "restricted_rate",
                "lost_time_cases",
                "ltifr",
                "trifr",
                "severity_days",
                "severity_rate",
                "median_dart_days",
                "mean_dart_days",
                "near_misses",
                "near_miss_rate",
                "rolling12_start",
                "rolling12_end",
                "rolling12_hours",
                "rolling12_recordable_cases",
                "rolling12_dart_cases",
                "rolling12_trir",
                "rolling12_dart_rate",
                "hours_allocation",
                "cross_month_periods",
                "unallocated_hours",
                "outside_period_hours",
                "hours_in_entries_overlapping_period",
            ]
        )
        writer.writerow(
            [
                self._csv_safe(site_name),
                start,
                end,
                hours,
                len(cases),
                deaths,
                dart,
                self._csv_safe(trir_text),
                self._csv_safe(trir_label),
                self._rate_text(dart, hours),
                days_away_cases,
                self._rate_text(days_away_cases, hours),
                restricted_cases,
                self._rate_text(restricted_cases, hours),
                lost_time_cases,
                self._ltifr_text(lost_time_cases, hours),
                self._csv_safe(trifr_text),
                severity_days,
                self._rate_text(severity_days, hours),
                _median_text(median_days),
                _mean_text(mean_days),
                near_misses,
                self._rate_text(near_misses, hours),
                w_start,
                w_end,
                w_hours,
                w_cases,
                w_dart,
                self._csv_safe(rolling_trir_text),
                self._rate_text(w_dart, w_hours),
                self._csv_safe(breakdown["allocation_label"]),
                len(breakdown["cross_month"]),
                breakdown["unallocated"],
                breakdown["outside"],
                breakdown["entry_hours"],
            ]
        )
        return self.download(f"siteward-report-{start}-{end}.csv", buf.getvalue())
