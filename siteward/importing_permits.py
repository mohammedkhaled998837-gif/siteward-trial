"""Permit CSV import parsing and validation."""

from collections.abc import Callable, Sequence
from datetime import date, datetime, timedelta

PERMIT_REQUIRED = [
    "permit_id",
    "type",
    "site",
    "location",
    "company_id",
    "issued_by",
    "starts_at",
    "ends_at",
    "state",
    "workers",
    "controls",
    "closed_at",
    "close_note",
]


def _permit_datetime(
    value: str | None, field: str, err: Callable[[str], None]
) -> datetime | None:
    """Parse a permit date-time, or None with a named error.

    Permit times are site-local wall times. A timezone offset is
    refused by name rather than guessed at or compared against a
    naive time (which used to error): the user re-enters
    the site-local time without the offset.
    """
    value = (value or "").strip()
    if not value:
        err(f"{field} is empty — enter the actual date-time, nothing is assumed.")
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        err(f"{field} '{value}' is not an ISO date-time.")
        return None
    if parsed.tzinfo is not None:
        err(
            f"{field} '{value}' carries a timezone offset — "
            "permit times are site-local; re-enter it without "
            "the offset, nothing was guessed."
        )
        return None
    return parsed


def crane_certificate_error(
    intervals: Sequence[tuple[str, str]], start_day: str, end_day: str
) -> str | None:
    """Refusal when no chain of the worker's crane-operator
    certificate intervals covers every day of a lifting permit
    window, or None when the whole window is covered.

    Coverage is day by day from the start to the end date: a
    permit starting under a current certificate but ending after
    it expires would authorize the operator on the uncovered
    days, and a renewal interval covering the later days joins
    the chain. Ending on the expiry day itself is covered.
    """
    ordered = sorted(intervals)
    cursor = date.fromisoformat(start_day)
    last = date.fromisoformat(end_day)
    covering_expiry = ""
    while cursor <= last:
        hit = next(
            (
                expiry
                for trained, expiry in ordered
                if trained <= cursor.isoformat() <= expiry
            ),
            None,
        )
        if hit is None:
            break
        covering_expiry = hit
        cursor = date.fromisoformat(hit) + timedelta(days=1)
    else:
        return None
    if covering_expiry:
        return (
            "operator crane certificate expired "
            f"{covering_expiry} before the permit ends {end_day}; "
            "the certificate must cover every day of the lifting "
            "permit, so shorten the permit to end by "
            f"{covering_expiry} or record the renewal first. "
            "Nothing was saved."
        )
    if all(expiry < start_day for _trained, expiry in ordered):
        return (
            "operator crane certificate expired "
            f"{max(expiry for _t, expiry in ordered)} "
            f"before the lift date {start_day}."
        )
    named = "; ".join(f"trained {trained} to {expiry}" for trained, expiry in ordered)
    return (
        "operator crane certificate does not cover "
        f"the lift date {start_day}; recorded "
        f"certificate(s): {named}."
    )


from .importing_permits_parse import parse_permits as parse_permits  # noqa: E402
