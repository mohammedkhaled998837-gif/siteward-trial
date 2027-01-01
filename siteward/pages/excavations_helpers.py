"""Excavation validation helpers, split from excavations_actions.py move-only."""

from decimal import Decimal, InvalidOperation
from typing import cast

from ..importing_common import identity_key
from .common import Connection, Row

SYSTEMS = (
    "sloping",
    "benching",
    "shoring",
    "shielding",
    "stable_rock",
    "none_under_5ft",
)


def depth_errors(value: str, system: str) -> list[str]:
    """Depth as entered, and the 1926.652(a)(1) exception
    boundary: no protective system only under 5 feet."""
    if not value:
        return [
            (
                "depth_feet is empty; enter the depth you measured "
                "— it is never filled in for you."
            )
        ]
    try:
        depth = Decimal(value)
    except InvalidOperation:
        return [f"depth_feet '{value}' is not a number of feet."]
    if not depth.is_finite() or depth <= 0 or len(value.replace(".", "")) > 18:
        return [f"depth_feet '{value}' is not a positive depth in feet."]
    if system == "none_under_5ft" and depth >= 5:
        return [
            (
                f"depth_feet {value} with no protective system: "
                "29 CFR 1926.652(a)(1) requires an adequate "
                "protective system, and the exception in "
                "1926.652(a)(1)(ii) covers only excavations less "
                "than 5 feet deep where a competent person finds "
                "no indication of a potential cave-in. Enter the "
                "protective system in place."
            )
        ]
    return []


def system_errors(value: str) -> list[str]:
    if not value:
        return [
            (
                "protective_system is empty; choose the system in "
                "place — none is preselected."
            )
        ]
    if value not in SYSTEMS:
        return [
            (
                f"protective_system '{value}' is not a protective "
                "system; choose sloping, benching, shoring, "
                "shielding, stable_rock or none_under_5ft."
            )
        ]
    return []


def duplicate_live_excavation(
    conn: Connection,
    *,
    site_id: int,
    location: str,
    depth_feet: str,
    protective_system: str,
    system_detail: str,
    opened_date: str,
    notes: str,
    exclude_pk: int | None = None,
) -> Row | None:
    """The identical live excavation already standing, if any.

    The same excavation entered twice under a new ID would
    double the live and never-inspected counts. Text compares
    by identity, depth by value; a withdrawn excavation does
    not block re-recording.
    """
    try:
        depth = Decimal(depth_feet)
    except InvalidOperation:
        return None
    for other in conn.execute(
        "SELECT * FROM excavations WHERE site_id=? AND opened_date=? "
        "AND withdrawn=0 ORDER BY id",
        (site_id, opened_date),
    ):
        if exclude_pk is not None and int(other["id"]) == exclude_pk:
            continue
        try:
            other_depth = Decimal(str(other["depth_feet"]))
        except InvalidOperation:
            continue
        if (
            other_depth == depth
            and str(other["protective_system"]) == protective_system
            and identity_key(str(other["location"] or "")) == identity_key(location)
            and identity_key(str(other["system_detail"] or ""))
            == identity_key(system_detail)
            and identity_key(str(other["notes"] or "")) == identity_key(notes)
        ):
            return cast(Row, other)
    return None


def duplicate_excavation_error(other: Row) -> str:
    return (
        f"This excavation is already recorded as "
        f"{other['excavation_id']} with the same site, location, "
        f"depth, protective system, detail, opened date and "
        f"notes; the same excavation is never recorded twice. "
        f"Nothing was saved."
    )


def standing_inspections(rows: list[Row]) -> list[Row]:
    return [r for r in rows if not r["withdrawn"]]


def last_inspection(rows: list[Row]) -> Row | None:
    standing = standing_inspections(rows)
    if not standing:
        return None
    return max(standing, key=lambda r: (r["inspected_date"], r["id"]))


def excavation_flags(
    excavation: Row, inspections: list[Row], today: str
) -> dict[str, object]:
    """Live/withdrawn, inspected today, do-not-enter and
    never-inspected for one excavation, from its standing
    inspections only. A hazard finding stands until a later
    safe inspection (1926.651(k)(2))."""
    live = not excavation["withdrawn"]
    last = last_inspection(inspections)
    opened = str(excavation["opened_date"])
    inspected_today = bool(
        live and last is not None and last["inspected_date"] == today
    )
    return {
        "live": live,
        "last": last,
        "inspected_today": inspected_today,
        "not_today": bool(live and opened <= today and not inspected_today),
        "do_not_enter": bool(
            live and last is not None and last["result"] == "hazard_found"
        ),
        "never": bool(live and last is None),
    }
