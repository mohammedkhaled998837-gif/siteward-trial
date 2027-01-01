"""Hours CSV import checks split from importing_hours."""

import re
from collections.abc import Sequence
from datetime import date
from decimal import Decimal

# One worker's hours in one period: (start, end, hours).
WorkerPeriod = tuple[date, date, Decimal]

HOURS_WORKER_REQUIRED = [
    "employee_id",
    "site",
    "period_start",
    "period_end",
    "hours_worked",
]
HOURS_SITE_REQUIRED = ["site", "period_start", "period_end", "hours_worked"]


_PLAIN_HOURS = re.compile(r"\d+(\.\d*)?|\.\d+")


def parse_plain_hours(raw: str | None) -> Decimal | None:
    """Hours as one plain number, or None.

    The one format the hours import and the hours edit both read:
    digits with an optional decimal point. Arabic-Indic digits are
    digits; str(Decimal(...)) stores them canonical. Exponent
    ('1e2'), underscore ('1_0'), sign ('+40'), 'NaN'/'Infinity' and
    superscript forms are not plain: Decimal reads some of them as
    numbers that do not look like the hours they store, so both
    paths refuse them by name instead of guessing.
    """
    text = (raw or "").strip()
    if not _PLAIN_HOURS.fullmatch(text):
        return None
    return Decimal(text)


def site_hours_max(start: date, end: date) -> Decimal:
    """Most hours one site could work in a period: 24 hours a day
    for 1,000,000 workers. A site total above this is a typing or
    exponent mistake (1e400 once poisoned every rate to 0.00), not
    a real total; it is refused by name, never stored."""
    return Decimal(((end - start).days + 1) * 24 * 1_000_000)


def worker_hours_violation(
    periods: Sequence[WorkerPeriod],
) -> tuple[date, date, Decimal, Decimal] | None:
    """First impossible window in one worker's periods, or None.

    periods: [(start, end, hours)] across every site. Split work is
    real (40 hours at each of two sites in one period), but one
    worker cannot work more than 24 hours a day in total: 600 + 600
    in a 28-day period (672 hours) inflated the rate denominator and
    understated every rate. For each candidate window
    the hours that must fall inside it (a row's hours minus what
    could fall outside the window) may not exceed the window's
    hours. Returns (window_start, window_end, required, capacity)
    for the worst window.
    """
    if len(periods) == 1:
        start, end, hours = periods[0]
        capacity = Decimal(((end - start).days + 1) * 24)
        if hours > capacity:
            return start, end, hours, capacity
        return None
    worst: tuple[date, date, Decimal, Decimal] | None = None
    for a in sorted({s for s, _e, _h in periods}):
        for b in sorted({e for _s, e, _h in periods}):
            if b < a:
                continue
            required = Decimal(0)
            for s, e, h in periods:
                inside = (min(e, b) - max(s, a)).days + 1
                outside = (e - s).days + 1 - max(inside, 0)
                required += max(Decimal(0), h - 24 * outside)
            capacity = Decimal(((b - a).days + 1) * 24)
            if required > capacity and (
                worst is None or required - capacity > worst[2] - worst[3]
            ):
                worst = (a, b, required, capacity)
    return worst


def connected_periods(
    periods: Sequence[WorkerPeriod], focus: WorkerPeriod
) -> list[WorkerPeriod]:
    """Periods chained to focus by overlapping periods (the only
    ones that can share an impossible window with it)."""
    chosen = [focus]
    rest = list(periods)
    changed = True
    while changed:
        changed = False
        for period in list(rest):
            if any(period[0] <= c[1] and c[0] <= period[1] for c in chosen):
                chosen.append(period)
                rest.remove(period)
                changed = True
    return chosen
