"""Monthly report CSV download."""

import csv
import io
from decimal import ROUND_FLOOR, ROUND_HALF_EVEN, Decimal

from .. import rules
from ..forms_tables import display_hours
from .common import Connection, Fields, Files, Response
from .reports_monthly_rates import (
    ReportsMonthlyRatesMixin,
    _mean_text,
    _median_text,
)


class ReportsMonthlyCsvMixin(ReportsMonthlyRatesMixin):
    @staticmethod
    def _dart_rate_texts(
        dart_cases: int,
        days_away_cases: int,
        restricted_cases: int,
        hours: Decimal,
    ) -> tuple[str, str, str]:
        """(DART, DAFW, restricted) rates as printed, parts summing
        to the total.

        The DART total is rounded exactly as every other rate.
        Rounding DAFW and restricted independently can leave their
        printed sum a cent away from the printed DART rate (30,000
        hours, one case each: 6.67 + 6.67 against a 13.33 total),
        so the parts are allocated in cents by largest remainder,
        a tie going to DAFW, the first printed line. Each part
        stays within 0.01 of its exact rate, and the printed parts
        sum to the printed total. Undefined at zero hours, never 0.
        Callers pass dart_cases = days_away_cases + restricted_cases
        (columns H + I over the same cases), so the exact parts sum
        to the exact total.
        """
        total = rules.incidence_rate(dart_cases, hours)
        if total is None:
            return ("—", "—", "—")
        total_cents = int((total * 100).to_integral_value(rounding=ROUND_HALF_EVEN))
        floors: list[int] = []
        remainders: list[Decimal] = []
        for count in (days_away_cases, restricted_cases):
            part = rules.incidence_rate(count, hours)
            exact_cents = (part if part is not None else Decimal(0)) * 100
            floor = int(exact_cents.to_integral_value(rounding=ROUND_FLOOR))
            floors.append(floor)
            remainders.append(exact_cents - floor)
        cents = list(floors)
        remaining = total_cents - sum(floors)
        order = sorted(range(2), key=lambda i: (-remainders[i], i))
        for i in order[:remaining]:
            cents[i] += 1
        return (
            f"{Decimal(total_cents) / 100:.2f}",
            f"{Decimal(cents[0]) / 100:.2f}",
            f"{Decimal(cents[1]) / 100:.2f}",
        )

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
        figures = self._monthly_figures(conn, start, end, site_id, cases)
        deaths = figures["deaths"]
        days_away_cases = figures["days_away_cases"]
        restricted_cases = figures["restricted_cases"]
        lost_time_cases = figures["lost_time_cases"]
        severity_days = figures["severity_days"]
        near_misses = figures["near_misses"]
        median_days = figures["median_days"]
        mean_days = figures["mean_days"]
        dart_rate_text, dafw_rate_text, restricted_rate_text = self._dart_rate_texts(
            dart, days_away_cases, restricted_cases, hours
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
        entry_total, _, unallocated, outside = self._printed_hours(
            breakdown["entry_hours"],
            hours,
            breakdown["unallocated"],
            breakdown["outside"],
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
                display_hours(hours),
                len(cases),
                deaths,
                dart,
                self._csv_safe(trir_text),
                self._csv_safe(trir_label),
                dart_rate_text,
                days_away_cases,
                dafw_rate_text,
                restricted_cases,
                restricted_rate_text,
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
                display_hours(w_hours),
                w_cases,
                w_dart,
                self._csv_safe(rolling_trir_text),
                self._rate_text(w_dart, w_hours),
                self._csv_safe(breakdown["allocation_label"]),
                len(breakdown["cross_month"]),
                unallocated,
                outside,
                entry_total,
            ]
        )
        return self.download(f"siteward-report-{start}-{end}.csv", buf.getvalue())
