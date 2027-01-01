"""Shared chemical-inventory helpers (29 CFR 1910.1200)."""

from datetime import date
from decimal import Decimal, InvalidOperation

from ..importing_common import identity_key
from .common import Connection
from .common import written_id_value as site_id_value

COLUMNS = [
    "site",
    "product_identifier",
    "manufacturer",
    "hazard_wording",
    "work_area",
    "quantity",
    "unit",
    "sds_revision_date",
    "sds_accessible_at",
]


def key(product: str) -> str:
    # One identity, one key: a product identifier respelled with an
    # invisible format character, different spacing or case is the
    # same chemical, never a second present registration.
    return identity_key(product)


def valid_date(value: str) -> bool:
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return len(value) == 10


def revision_error(value: str, today: date) -> str | None:
    if value and not valid_date(value):
        return f"SDS revision date {value!r} is not YYYY-MM-DD"
    if value and date.fromisoformat(value) > today:
        return (
            f"SDS revision date {value} is after today ({today}); "
            "the sheet cannot have been revised yet"
        )
    return None


def expiry_error(value: str) -> str | None:
    if value and not valid_date(value):
        return f"container expiry date {value!r} is not YYYY-MM-DD"
    return None


def quantity_error(value: str, unit: str, present: bool = True) -> str | None:
    if value:
        try:
            number = Decimal(value)
        except InvalidOperation:
            return f"quantity {value!r} is not a number"
        if not number.is_finite() or number < 0:
            return f"quantity {value!r} must not be negative"
        if present and number == 0:
            # Zero of it is not present: the register would keep
            # counting it present and chasing its SDS, and block a
            # new container of the same product as already present.
            # A removed row may stand at zero as its history; a
            # blank quantity stays unknown, never assumed zero.
            return (
                f"quantity {value} {unit} is none of it on site, so it "
                "is not registered present; use Remove from site when "
                "the last of it is gone, or write the quantity that "
                "is actually present"
            )
        if not unit:
            return "unit is empty; write the unit the quantity is in"
    elif unit:
        return "unit is written but quantity is empty"
    return None


def chemical_errors(
    conn: Connection,
    site_id: str,
    values: dict[str, str],
    today: date,
    present: bool = True,
) -> list[str]:
    # A removed row is history, not a present registration: the
    # present-only rules (zero quantity, site life, duplicate
    # present identifier) do not bind it, at every door alike, so
    # an exported removed row re-imports as it stands.
    errors = []
    site = None
    number = site_id_value(site_id)
    if number is not None:
        site = conn.execute(
            "SELECT id, name, opened_date, closed_date FROM sites WHERE id=?",
            (number,),
        ).fetchone()
    if site is None:
        errors.append("choose a site that exists")
    elif not present:
        pass
    elif site["closed_date"] and today.isoformat() > site["closed_date"]:
        errors.append(
            f"{site['name']} is closed ({site['closed_date']}); "
            "a chemical is not registered present there after closure"
        )
    elif site["opened_date"] and today.isoformat() < site["opened_date"]:
        errors.append(
            f"{site['name']} opened {site['opened_date']}; "
            "a chemical is not registered present there before opening"
        )
    if not values["product_identifier"]:
        errors.append("product identifier is empty; copy it from the SDS")
    if not values["work_area"]:
        errors.append("work area / storage place is empty")
    qerr = quantity_error(values["quantity"], values["unit"], present=present)
    if qerr:
        errors.append(qerr)
    rerr = revision_error(values["sds_revision_date"], today)
    if rerr:
        errors.append(rerr)
    if present and site is not None and values["product_identifier"]:
        for row in conn.execute(
            "SELECT product_identifier FROM chemicals"
            " WHERE site_id=? AND status='present'",
            (site["id"],),
        ):
            if key(row[0]) == key(values["product_identifier"]):
                errors.append(
                    f"{row[0]} is already present at {site['name']}; "
                    "the same product identifier is not registered twice"
                )
    return errors
