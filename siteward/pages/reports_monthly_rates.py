"""Rate figures shared by the monthly report page and its CSV."""

from datetime import date, timedelta
from decimal import Decimal
from typing import TypedDict

from .. import rules
from .common import Connection, Row
from .reports_common import ReportsBaseMixin, hours_total, recordable_cases


def median_dart_days(day_counts: list[int]) -> Decimal | None:
    """Median days (K + L) per DART case, or None with no case.

    BLS summarises how long cases last by the median days away
    from work and median days of job transfer or restriction
    (https://www.bls.gov/iif/nonfatal-injuries-and-illnesses-tables/
    soii-case-and-demographic-characteristics-historical-data/
    days-of-job-transfer-or-restriction.htm), so one long case
    does not move the figure the way a mean would. An even
    count averages the two middle values; no DART case is
    undefined, never 0, and no band is imposed.
    """
    if not day_counts:
        return None
    ordered = sorted(day_counts)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return Decimal(ordered[middle])
    return (Decimal(ordered[middle - 1]) + Decimal(ordered[middle])) / 2


def mean_dart_days(day_counts: list[int]) -> Decimal | None:
    """Mean days (K + L) per DART case, or None with no case.

    BLS publishes mean days of job transfer or restriction
    beside the median (same table as median_dart_days), so the
    average case length is read next to the typical one and a
    few long cases are not hidden. No DART case is undefined,
    never 0, and no band is imposed.
    """
    if not day_counts:
        return None
    return (Decimal(sum(day_counts)) / len(day_counts)).quantize(Decimal("0.01"))


def _mean_text(value: Decimal | None) -> str:
    if value is None:
        return "—"
    return format(value, "f")


def _median_text(value: Decimal | None) -> str:
    if value is None:
        return "—"
    return format(value.normalize(), "f")


def rolling12_window(end: str) -> tuple[str, str]:
    """The 12 months ending at ``end``: 2027-04-30 gives
    2026-05-01..2027-04-30, so the month 13 back drops out."""
    last = date.fromisoformat(end)
    try:
        year_ago = last.replace(year=last.year - 1)
    except ValueError:  # 29 February -> 28 February a year back
        year_ago = last.replace(year=last.year - 1, day=28)
    return (year_ago + timedelta(days=1)).isoformat(), end


class MonthlyFigures(TypedDict):
    """The monthly counts page and CSV both print, computed once."""

    deaths: int
    days_away_cases: int
    restricted_cases: int
    lost_time_cases: int
    severity_days: int
    near_misses: int
    median_days: Decimal | None
    mean_days: Decimal | None


class ReportsMonthlyRatesMixin(ReportsBaseMixin):
    """Counts the monthly page and its CSV both print."""

    @staticmethod
    def _near_miss_count(
        conn: Connection, start: str, end: str, site_id: int | None
    ) -> int:
        """Live near misses reported in the period (hazard reports
        and withdrawn reports excluded); never a recordable case."""
        sql = (
            "SELECT COUNT(*) FROM hazard_reports WHERE kind='near_miss' "
            "AND withdrawn=0 AND reported_date>=? AND reported_date<=?"
        )
        params: tuple[str, str] | tuple[str, str, int] = (start, end)
        if site_id:
            sql += " AND site_id=?"
            params = (start, end, site_id)
        return int(conn.execute(sql, params).fetchone()[0])

    def _monthly_figures(
        self,
        conn: Connection,
        start: str,
        end: str,
        site_id: int | None,
        cases: list[Row],
    ) -> MonthlyFigures:
        """Aggregate the recordable cases once for page and CSV.

        Deaths (G), days-away (H) and restriction-only (I) counts,
        lost-time (G + H), severity days (K + L over every case),
        live near misses, and the median/mean day figures over the
        H + I cases. Undefined medians stay None, never 0.
        """
        deaths = sum(1 for c in cases if c["outcome"] == "G")
        days_away_cases = sum(1 for c in cases if c["outcome"] == "H")
        day_counts = [
            (
                c["outcome"],
                rules.case_day_counts(
                    c["outcome"], c["days_away"], c["restriction_days"]
                ),
            )
            for c in cases
        ]
        dart_totals = [
            sum(days) for outcome, days in day_counts if outcome in ("H", "I")
        ]
        return MonthlyFigures(
            deaths=deaths,
            days_away_cases=days_away_cases,
            restricted_cases=sum(1 for c in cases if c["outcome"] == "I"),
            lost_time_cases=deaths + days_away_cases,
            severity_days=sum(k + l_days for _outcome, (k, l_days) in day_counts),
            near_misses=self._near_miss_count(conn, start, end, site_id),
            median_days=median_dart_days(dart_totals),
            mean_days=mean_dart_days(dart_totals),
        )

    def _rolling12(
        self, conn: Connection, end: str, site_id: int | None
    ) -> tuple[str, str, Decimal, int, int, int | None, int]:
        """(window start, window end, hours, recordable, DART,
        TRIR numerator count or None when unchosen with deaths,
        deaths)."""
        w_start, w_end = rolling12_window(end)
        w_cases = recordable_cases(conn, w_start, w_end, site_id)
        w_hours = hours_total(conn, w_start, w_end, site_id)
        w_dart = sum(1 for c in w_cases if c["outcome"] in ("H", "I"))
        w_trir, _label = self._trir_count(conn, w_cases)
        w_deaths = sum(1 for c in w_cases if c["outcome"] == "G")
        return w_start, w_end, w_hours, len(w_cases), w_dart, w_trir, w_deaths
