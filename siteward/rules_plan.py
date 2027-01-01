"""Inspection plan and training/permit state rules, split from rules.py move-only."""

import sqlite3
from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal
from typing import Any

from .rules_criteria import BLS_RATE as BLS_RATE
from .rules_criteria import CASE_TYPES as CASE_TYPES
from .rules_criteria import DAY_CAP as DAY_CAP
from .rules_criteria import ECFR_1904 as ECFR_1904
from .rules_criteria import FIRST_AID_LIST as FIRST_AID_LIST
from .rules_criteria import FORMS_PACKAGE as FORMS_PACKAGE
from .rules_criteria import ITA_CSV_SPEC as ITA_CSV_SPEC
from .rules_criteria import OSHA_1904_31 as OSHA_1904_31
from .rules_criteria import OSHA_FORMS as OSHA_FORMS
from .rules_criteria import OSHA_ITA as OSHA_ITA
from .rules_criteria import SPECIAL_CRITERIA as SPECIAL_CRITERIA
from .rules_criteria import SUBPART_C as SUBPART_C
from .rules_criteria import SUBPART_D as SUBPART_D
from .rules_criteria import WORK_RELATED_EXCEPTIONS as WORK_RELATED_EXCEPTIONS

Record = sqlite3.Row | Mapping[str, Any]


PLAN_FLOORS = {
    "excavation": ("1926.651(k)(1)", ("daily", "each_shift")),
    "scaffold": ("1926.451(f)(3)", ("each_shift",)),
    "crane": ("1926.1412(d)/(e)", ("each_shift", "monthly", "crane")),
}


PLAN_SOURCES = {
    "excavation": "https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.651",
    "scaffold": "https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.451",
    "crane": "https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1412",
    "general": "https://www.ecfr.gov/current/title-29/section-1926.20",
}


def plan_dates(item: Record, start: date, end: date) -> list[tuple[date, str]]:
    """[(due_date, shift)] for one plan item inside [start, end]."""
    from calendar import monthrange as _monthrange
    from datetime import date as _date
    from datetime import timedelta as _td

    def monthly_due(day: date, anchor: date) -> bool:
        # A monthly anchor on the 31st falls due on the last day
        # of a shorter month, never skipped: monthly means every
        # month, February included. The anchor is the first due
        # date, so no month before it comes due either.
        return day >= anchor and day.day == min(
            anchor.day, _monthrange(day.year, day.month)[1]
        )

    lo = max(start, _date.fromisoformat(item["active_from"]))
    hi = min(end, _date.fromisoformat(item["active_to"]))
    if lo > hi:
        return []
    kind, cal = item["frequency_kind"], item["calendar"]
    shifts = int(item["shifts_per_day"] or 1)
    out: list[tuple[date, str]] = []
    day = lo
    while day <= hi:
        working = day.weekday() < 5
        due = False
        if kind == "weekly":
            due = day.weekday() == int(item["weekday"])
            if cal == "working" and not working:
                due = False
        elif kind in ("daily", "each_shift", "crane"):
            due = working if cal == "working" else True
        elif kind == "every_n":
            anchor = _date.fromisoformat(item["anchor_date"])
            due = (
                day >= anchor and (day - anchor).days % int(item["interval_days"]) == 0
            )
        elif kind == "monthly":
            anchor = _date.fromisoformat(item["anchor_date"])
            due = monthly_due(day, anchor)
        if due:
            if kind in ("each_shift", "crane"):
                out += [(day, str(s + 1)) for s in range(shifts)]
            else:
                out.append((day, ""))
        if kind == "crane":
            # The monthly documented inspection keeps its due
            # date even when it falls on a weekend under the
            # working calendar, as a plain monthly item's does:
            # the shift dues stop at Friday, but that month's
            # monthly inspection must still come due and be
            # chased, never silently dropped until next month.
            anchor = _date.fromisoformat(item["anchor_date"])
            if monthly_due(day, anchor):
                out.append((day, "monthly"))
        day += _td(days=1)
    return out


def plan_summary(rows: Sequence[Record], as_of: str) -> dict[str, int | str]:
    """Counts + identity; late always against original due_date."""
    c = dict(
        planned=len(rows),
        cancelled=0,
        on_time=0,
        late=0,
        missed=0,
        overdue=0,
        not_yet=0,
        event=0,
    )
    for r in rows:
        if r["trigger"]:
            c["event"] += 1
        if r["status"] == "cancelled":
            c["cancelled"] += 1
        elif r["status"] == "completed":
            if r["completed_date"] > r["due_date"]:
                c["late"] += 1
            else:
                c["on_time"] += 1
        elif r["status"] == "missed":
            c["missed"] += 1
        elif r["due_date"] < as_of:
            c["overdue"] += 1
        else:
            c["not_yet"] += 1
    c["denominator"] = c["planned"] - c["cancelled"]
    c["completed"] = c["on_time"] + c["late"]

    def pct(n: int) -> str:
        if not c["denominator"]:
            return "not computed (denominator 0)"
        from decimal import ROUND_HALF_UP

        v = (Decimal(n) * 100 / c["denominator"]).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        return f"{n}/{c['denominator']} = {v:.2f}%"

    return {
        **c,
        "completion": pct(c["completed"]),
        "on_time_pct": pct(c["on_time"]),
    }


NO_PERIOD_STANDARDS = (
    "1926.503",
    "1926.454",
    "1926.1207",
    "1926.1428",
    "1926.405",
    "1926.50",
)


EXPIRY_KINDS = ("osha_calendar", "card_expiry", "owner_review", "trigger")


PERMIT_TYPES = ("hot_work", "confined_space", "electrical", "lifting")


PERMIT_STATES = (
    "draft",
    "issued",
    "open",
    "suspended",
    "closed",
    "cancelled",
    "cancelled_retained",
    "terminated",
)


def training_state(record: Record, asof: date, horizon_days: int | None) -> str:
    """expired > trigger-due > expiring > current, in that precedence.

    horizon_days None means the manager has not chosen one: expiring
    is then unknowable and reported as 'expiring?' by the caller.
    Expiring includes today and the horizon end date.
    """
    expiry = record["expiry_or_review_date"] or ""
    # An owner-review date is the employer's, never an OSHA expiry,
    # but once it has passed the review is overdue: counting the
    # record current again would switch the alert off exactly when
    # it matters. The date itself still reads expiring below.
    if (
        record["expiry_kind"] in ("osha_calendar", "card_expiry", "owner_review")
        and expiry
        and expiry < asof.isoformat()
    ):
        return "expired"
    if record["trigger_date"]:
        return "trigger-due"
    # Day difference, not asof + horizon: a horizon past the
    # last showable date still means every later expiry is
    # expiring, and building that end date would overflow.
    if (
        expiry
        and horizon_days is not None
        and 0 <= (date.fromisoformat(expiry) - asof).days <= horizon_days
    ):
        return "expiring"
    return "current"


def permit_state(permit: Record, asof: date) -> str:
    """Expired-unclosed is derived, never stored by a timer."""
    state: str = permit["state"]
    if (
        state in ("issued", "open", "suspended")
        and permit["ends_at"][:10] < asof.isoformat()
    ):
        return "expired-unclosed"
    return state
