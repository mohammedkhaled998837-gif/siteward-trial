"""GFCI test kinds, due dates and item flags.

Split from gfci_actions.py by job (direction-2340); moved
verbatim, gfci_actions re-exports these names.
"""

import calendar
from datetime import date

from .common import Row

TEST_KINDS = ("gfci_trip", "continuity", "correct_attachment")
TRIGGERS = ("first_use", "after_repair", "after_incident", "periodic")


def standing_tests(tests: list[Row]) -> list[Row]:
    return [t for t in tests if not t["withdrawn"]]


def last_test(tests: list[Row]) -> Row | None:
    standing = standing_tests(tests)
    if not standing:
        return None
    return max(standing, key=lambda t: (t["tested_date"], t["id"]))


def failed_tests(tests: list[Row]) -> list[Row]:
    """Standing tests whose kind's latest standing test failed.

    A pass clears only fails of its own kind: an assured-
    grounding cord set that failed continuity stays do-not-use
    when its correct-attachment test passes, because
    1926.404(b)(1)(iii) requires both tests and (F) bars use of
    equipment that has not met the paragraph. One entry per
    failed kind, oldest first.
    """
    latest: dict[str, Row] = {}
    for test in standing_tests(tests):
        kind = str(test["test_kind"])
        current = latest.get(kind)
        if current is None or (test["tested_date"], test["id"]) > (
            current["tested_date"],
            current["id"],
        ):
            latest[kind] = test
    return sorted(
        (t for t in latest.values() if t["result"] == "fail"),
        key=lambda t: (t["tested_date"], t["id"]),
    )


def add_months(start: date, months: int) -> date:
    total = start.year * 12 + (start.month - 1) + months
    year, month = divmod(total, 12)
    month += 1
    if year > 9999:
        raise OverflowError
    day = min(start.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


REQUIRED_KINDS = {
    "assured_grounding": ("continuity", "correct_attachment"),
    "gfci": ("gfci_trip",),
}


def next_due(item: Row, tests: list[Row]) -> str:
    """Earliest due date over the kinds the declared route requires.

    Assured grounding requires both continuity and
    correct-attachment tests at the entered interval
    (1926.404(b)(1)(iii)(E)), so a later test of one kind never
    pushes the other kind's due date out; a required kind never
    recorded comes due from the in-service date. A GFCI item
    requires its trip test the same way.
    """
    kinds = REQUIRED_KINDS.get(str(item["protection_kind"]), TEST_KINDS)
    standing = standing_tests(tests)
    dues: list[date] = []
    for kind in kinds:
        own = [t for t in standing if str(t["test_kind"]) == kind]
        base = (
            max(own, key=lambda t: (t["tested_date"], t["id"]))["tested_date"]
            if own
            else item["in_service_date"]
        )
        try:
            dues.append(
                add_months(date.fromisoformat(base), int(item["test_interval_months"]))
            )
        except OverflowError:
            return "after 9999-12-31"
    return min(dues).isoformat()


def cap_flag(item: Row) -> str:
    """Assured-grounding interval over the (E)(4) cap, named.

    GFCI items carry no federal test interval in (b)(1)(ii),
    so their entered interval is not flagged here.
    """
    if item["protection_kind"] != "assured_grounding":
        return ""
    cap = 6 if item["fixed_not_exposed"] else 3
    if int(item["test_interval_months"]) <= cap:
        return ""
    return (
        f"longer than the {cap}-month interval cap in 29 CFR 1926.404(b)(1)(iii)(E)(4)"
    )


def item_flags(item: Row, tests: list[Row], today: str) -> dict[str, object]:
    """Live/withdrawn, overdue, do-not-use and never-tested
    for one item, from its standing tests only."""
    live = not item["withdrawn"]
    last = last_test(tests)
    failed = failed_tests(tests)
    # Assured-grounding tests are due before first use
    # (1926.404(b)(1)(iii)(E)), so a required kind with no
    # standing test is missing from the in-service date, not
    # only when in-service plus the entered interval passes.
    # A GFCI item carries no federal interval, so its entered
    # interval alone governs and no kind is missing early.
    standing_kinds = {str(t["test_kind"]) for t in standing_tests(tests)}
    missing_kinds = (
        tuple(
            kind
            for kind in REQUIRED_KINDS["assured_grounding"]
            if kind not in standing_kinds
        )
        if live and item["protection_kind"] == "assured_grounding"
        else ()
    )
    due = next_due(item, tests)
    overdue_days = 0
    if live and due < today:
        overdue_days = (date.fromisoformat(today) - date.fromisoformat(due)).days
    return {
        "live": live,
        "last": last,
        "failed": failed,
        "due": due,
        "overdue_days": overdue_days,
        "do_not_use": bool(live and failed),
        "never": bool(live and last is None),
        "missing_kinds": missing_kinds,
    }
