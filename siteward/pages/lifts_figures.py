"""Crane lift figures and entry validation.

Split from lifts_actions.py by job; lifts_actions re-exports
these helpers.
"""

from collections.abc import Callable
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext
from typing import cast

from .. import importing
from .common import Connection, Row

identity_key = cast(Callable[[object], str], importing.identity_key)


def lift_ratio(plan: Row) -> Decimal:
    """Exact percent of chart; flags follow this, not the
    rounded percent shown (75.004% is above 75)."""
    load = Decimal(plan["load_weight"])
    capacity = Decimal(plan["chart_capacity"])
    with localcontext() as ctx:
        ctx.prec = 50
        return load * 100 / capacity


def lift_percent(plan: Row) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 50
        return lift_ratio(plan).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def percent_text(pct: Decimal) -> str:
    """Percent for display, rounded half-up like every board
    share (0.625% prints 0.63%, never half-even 0.62%)."""
    return f"{pct.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)}%"


def lift_status(plan: Row) -> str:
    if plan["withdrawn"]:
        return "withdrawn"
    if plan["completed_date"]:
        return "completed"
    if plan["approved_by"]:
        return "approved"
    return "planned"


def lift_critical(plan: Row) -> bool:
    return lift_ratio(plan) >= Decimal(plan["critical_threshold_percent"])


def threshold_text(plan: Row) -> str:
    """Entered threshold at two places when that is exact
    (75 -> 75.00); a threshold entered with more places
    (75.555) prints as entered, never rounded into a
    different threshold. A stored value that cannot be
    quantized at two places (a huge exponent such as 1E+30,
    reachable only by editing the database directly) also
    prints as entered instead of raising."""
    entered = str(plan["critical_threshold_percent"])
    try:
        value = Decimal(entered)
        quantized = value.quantize(Decimal("0.01"))
    except InvalidOperation:
        return entered
    return str(quantized) if quantized == value else entered


def parse_positive(field: str, value: str) -> tuple[Decimal | None, str]:
    """A positive Decimal as entered, or a named refusal."""
    if not value:
        return None, f"{field} is empty; enter it — it is never filled in for you."
    try:
        number = Decimal(value)
    except InvalidOperation:
        return None, f"{field} '{value}' is not a number; enter it as measured."
    digits = len(value.replace(".", "").replace("-", "").lstrip("0"))
    if not number.is_finite() or number <= 0 or digits > 18:
        return None, (
            f"{field} '{value}' is not a positive number that can be "
            "shown; enter it as measured."
        )
    return number, ""


def threshold_errors(value: str) -> tuple[Decimal | None, list[str]]:
    """Entered critical threshold, or named refusals.

    Recording and correcting share this door: the threshold is
    the manager's own percent, positive and at most 100.
    """
    threshold, err = parse_positive("critical_threshold_percent", value)
    errors = [err] if err else []
    if threshold is not None and threshold > 100:
        errors.append(
            "critical_threshold_percent "
            f"'{value}' is above 100; "
            "enter the percent of chart at which your site "
            "treats a lift as critical."
        )
    return threshold, errors


def chart_error(load: Decimal, capacity: Decimal, unit: str) -> str:
    if load <= capacity:
        return ""
    return (
        f"load_weight {load} {unit} exceeds the chart_capacity "
        f"{capacity} {unit} at the entered radius; 29 CFR "
        "1926.1417(o)(1) does not allow operating in excess of "
        "the rated capacity, so this plan is not recorded."
    )


def identical_lift_error(
    conn: Connection,
    candidate: dict[str, str],
    numbers: dict[str, Decimal],
    exclude_id: int | None,
    exclude_plan_id: str = "",
) -> str:
    """Refusal naming a standing plan identical to the candidate.

    The identical live plan is the same lift entered twice,
    whether it arrives by recording, correction or restore. A
    withdrawn plan does not block re-recording.
    """
    text_fields = (
        "crane",
        "load_description",
        "weight_unit",
        "weight_source",
        "radius_unit",
        "operator",
        "notes",
    )
    for other in conn.execute(
        "SELECT * FROM lift_plans WHERE site_id=? "
        "AND planned_date=? AND withdrawn=0 ORDER BY id",
        (candidate["site_id"], candidate["planned_date"]),
    ):
        if exclude_id is not None and int(other["id"]) == exclude_id:
            continue
        if str(other["plan_id"]).lower() == exclude_plan_id.lower() and exclude_plan_id:
            continue
        if all(
            identity_key(str(other[k] or "")) == identity_key(candidate[k])
            for k in text_fields
        ) and all(Decimal(str(other[k])) == v for k, v in numbers.items()):
            return (
                f"This lift is already recorded as "
                f"{other['plan_id']} with the same site, "
                f"crane, load, radius, chart capacity, "
                f"threshold, operator, planned date and "
                f"notes; the same lift is never recorded "
                f"twice. Nothing was saved."
            )
    return ""


def lift_candidate(plan: Row, **over: str) -> dict[str, str]:
    candidate = {
        k: str(plan[k] or "")
        for k in (
            "site_id",
            "crane",
            "load_description",
            "weight_unit",
            "weight_source",
            "radius_unit",
            "operator",
            "planned_date",
            "notes",
        )
    }
    candidate.update(over)
    return candidate


def lift_numbers(plan: Row, **over: Decimal) -> dict[str, Decimal]:
    numbers = {
        k: Decimal(str(plan[k]))
        for k in (
            "load_weight",
            "radius",
            "chart_capacity",
            "critical_threshold_percent",
        )
    }
    numbers.update(over)
    return numbers
