"""Recordability decision and incidence rates.

Rules: United States — OSHA 29 CFR Part 1904.
- Recording criteria: 1904.4 (work-related + new case + a criterion).
- Work-relatedness: 1904.5. New case: 1904.6.
- General recording criteria: 1904.7. Special criteria: 1904.8-1904.11.
- Incidence rate formula: cases x 200,000 / hours worked (BLS).
"""

import sqlite3
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any, TypedDict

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

# A stored record as callers hand it over: a database row, or a plain
# mapping with the same keys (tests and JSON payloads).
Record = sqlite3.Row | Mapping[str, Any]


@dataclass
class Decision:
    recordable: bool
    reasons: list[str] = field(default_factory=list)
    outcome: str = ""  # G death, H days away, I transfer/restriction, J other


def decide(
    *,
    new_case: bool,
    work_related: bool,
    work_related_exception: str = "",
    death: bool = False,
    days_away: int = 0,
    restricted: bool = False,
    restriction_days: int = 0,
    medical_beyond_first_aid: bool = False,
    loss_of_consciousness: bool = False,
    significant_diagnosed: bool = False,
    special_criterion: str = "",
) -> Decision:
    """Walk 1904.6 -> 1904.5 -> 1904.7 / 1904.8-1904.11 and say why."""
    if not new_case:
        return Decision(
            False,
            [
                (
                    "Not recordable — not a new case: a recurrence of a case already "
                    "recorded, with no new event or exposure (29 CFR 1904.6)."
                )
            ],
        )
    if not work_related:
        why = WORK_RELATED_EXCEPTIONS.get(
            work_related_exception,
            "no event or exposure in the work environment caused, contributed to, or "
            "significantly aggravated it",
        )
        return Decision(
            False, [f"Not recordable — not work-related: {why} (29 CFR 1904.5)."]
        )

    met = []
    if death:
        met.append("death (1904.7(b)(2))")
    if days_away and int(days_away) > 0:
        met.append("days away from work (1904.7(b)(3))")
    if restricted:
        met.append("restricted work or job transfer (1904.7(b)(4))")
    if medical_beyond_first_aid:
        met.append(
            "medical treatment beyond first aid — treatment "
            "not on the first-aid list (1904.7(b)(5); the "
            "first-aid list at 1904.7(b)(5)(ii) covers wound "
            "coverings, butterfly bandages and Steri-Strips "
            "only at 1904.7(b)(5)(ii)(D) — sutures and staples "
            "are medical treatment, not first aid)"
        )
    if loss_of_consciousness:
        met.append("loss of consciousness (1904.7(b)(6))")
    if significant_diagnosed:
        met.append(
            "significant injury or illness diagnosed by a physician or other licensed "
            "health care professional (1904.7(b)(7))"
        )
    if special_criterion in SPECIAL_CRITERIA:
        label, section = SPECIAL_CRITERIA[special_criterion]
        met.append(f"{label} ({section})")

    if not met:
        return Decision(
            False,
            [
                (
                    "Not recordable — work-related and new, but no recording criterion "
                    "is met: no death, days away, restriction/transfer, medical "
                    "treatment beyond first aid, loss of consciousness, significant "
                    "diagnosed condition, or special criterion (29 CFR "
                    "1904.7-1904.11). "
                    "Treatment on the first-aid list alone does not make a case "
                    "recordable (1904.7(b)(5)(ii))."
                )
            ],
        )

    if death:
        outcome = "G"
    elif days_away and int(days_away) > 0:
        outcome = "H"
    elif restricted:
        outcome = "I"
    else:
        outcome = "J"
    return Decision(
        True,
        [
            "Recordable — "
            + "; ".join(met)
            + ". Enter on the OSHA 300 Log and complete a 301 report within "
            "7 calendar days of receiving the information (1904.29(b)(3))."
        ],
        outcome,
    )


def counted_days(days: int | None) -> int:
    """Day count entered on the log: counting may stop at 180 (1904.7)."""
    return min(int(days or 0), DAY_CAP)


def counted_day_pair(
    days_away: int | None, restriction_days: int | None
) -> tuple[int, int]:
    """(K, L) counts; the 180-day cap applies to the combination."""
    k = counted_days(days_away)
    l_days = min(int(restriction_days or 0), DAY_CAP - k)
    return k, max(l_days, 0)


def case_day_counts(
    outcome: str, days_away: int | None, restriction_days: int | None
) -> tuple[int, int]:
    """(K, L) printed for one case, by its most serious outcome.

    Column (K) counts days away only for (H) cases and column (L)
    counts restricted days only for (H)/(I) cases, matching the
    ITA case file's dafw_num_away/djtr_num_tr. A (G) death or (J)
    case may carry stored day counts, but they never enter the
    K/L totals, so case lines sum to the printed totals.
    """
    if outcome == "H":
        return counted_day_pair(days_away, restriction_days)
    if outcome == "I":
        return 0, counted_days(restriction_days)
    return 0, 0


def incidence_rate(
    cases: int, hours: Decimal | int, base: int = 200000
) -> Decimal | None:
    """cases x base / hours worked. None when hours are missing/zero.

    The default base is the OSHA/BLS 200,000 hours; the lost-time
    injury frequency rate (LTIFR) passes base=1,000,000, the ILO
    16th ICLS (1998) frequency-rate base per million hours worked.
    """
    hours = Decimal(str(hours))
    if hours <= 0:
        return None
    return (Decimal(int(cases)) * Decimal(base)) / hours


FIGURE_KEYS = ("G", "H", "I", "J", "K", "L", "M1", "M2", "M3", "M4", "M5", "M6")


class CaseFigure(TypedDict):
    outcome: str
    K: int
    L: int
    type: str
    case_number: str
    incident_date: str
    description: str


def case_figure(case: Record) -> CaseFigure:
    """One recordable case as reconciliation figures."""
    k, l_days = case_day_counts(
        case["outcome"], case["days_away"], case["restriction_days"]
    )
    return {
        "outcome": case["outcome"],
        "K": k,
        "L": l_days,
        "type": CASE_TYPES.get(case["case_type"], CASE_TYPES["injury"])[2],
        "case_number": case["case_number"] or "",
        "incident_date": case["incident_date"],
        "description": case["description"],
    }


def period_figures(
    cases: Iterable[Record], hours: Decimal | int
) -> dict[str, int | str]:
    """G/H/I/J/K/L/M totals, DART cases, and hours for one period."""
    figures = {key: 0 for key in FIGURE_KEYS}
    for case in cases:
        one = case_figure(case)
        if one["outcome"] in figures:
            figures[one["outcome"]] += 1
        figures["K"] += one["K"]
        figures["L"] += one["L"]
        figures[one["type"]] += 1
    return {
        **figures,
        "total_cases": figures["G"] + figures["H"] + figures["I"] + figures["J"],
        "dart_cases": figures["H"] + figures["I"],
        "hours": str(Decimal(str(hours))),
    }


def sum_figures(
    figures_list: Iterable[Mapping[str, Any]],
) -> dict[str, int | str]:
    total = {key: 0 for key in FIGURE_KEYS}
    total["total_cases"] = 0
    total["dart_cases"] = 0
    hours = Decimal(0)
    for figures in figures_list:
        for key in (*FIGURE_KEYS, "total_cases", "dart_cases"):
            total[key] += int(figures.get(key, 0))
        hours += Decimal(str(figures.get("hours", "0")))
    return {**total, "hours": str(hours)}


def reconciliation_lines(
    issued_sum: Mapping[str, Any], current: Mapping[str, Any]
) -> list[tuple[str, int | Decimal, int | Decimal, int | Decimal]]:
    """(label, issued, current, difference) for every figure line.

    Hours difference is a Decimal; case/day differences are ints.
    Zero lines are kept: reconciling to zero is stated, not omitted.
    """
    labels = [
        ("Hours", "hours"),
        ("G deaths", "G"),
        ("H days-away cases", "H"),
        ("I restriction cases", "I"),
        ("J other cases", "J"),
        ("K days away", "K"),
        ("L restricted days", "L"),
    ]
    labels += [(f"{key} cases", key) for key in ("M1", "M2", "M3", "M4", "M5", "M6")]
    labels += [("Total cases", "total_cases"), ("DART cases (H+I)", "dart_cases")]
    lines: list[tuple[str, int | Decimal, int | Decimal, int | Decimal]] = []
    for label, key in labels:
        issued: int | Decimal
        now: int | Decimal
        if key == "hours":
            issued = Decimal(str(issued_sum.get(key, "0")))
            now = Decimal(str(current.get(key, "0")))
        else:
            issued = int(issued_sum.get(key, 0))
            now = int(current.get(key, 0))
        lines.append((label, issued, now, now - issued))
    return lines


# Inspection plan: cited floors by item type, not basis label.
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
        # month, February included.
        return day.day == min(anchor.day, _monthrange(day.year, day.month)[1])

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
        from decimal import ROUND_HALF_UP, Decimal

        v = (Decimal(n) * 100 / c["denominator"]).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        return f"{n}/{c['denominator']} = {v:.2f}%"

    return {
        **c,
        "completion": pct(c["completed"]),
        "on_time_pct": pct(c["on_time"]),
    }


# Training + hazardous permits (docs/training-permits-
# subcontractors.md; sources beside each rule there and in README).
# Standards with NO calendar period in the cited section: an
# osha_calendar expiry claimed for these is refused, never relabelled
# silently. Fall 1926.503, scaffold 1926.454, confined 1926.1207,
# signal 1926.1428 are trigger-retraining duties.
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
    if (
        record["expiry_kind"] in ("osha_calendar", "card_expiry")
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
