"""Shared chemical-inventory helpers (29 CFR 1910.1200)."""

from datetime import date
from decimal import Decimal, InvalidOperation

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
    return " ".join(product.split()).casefold()


def valid_date(value: str) -> bool:
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return len(value) == 10


def quantity_error(value: str, unit: str) -> str | None:
    if value:
        try:
            number = Decimal(value)
        except InvalidOperation:
            return f"quantity {value!r} is not a number"
        if not number.is_finite() or number < 0:
            return f"quantity {value!r} must not be negative"
        if not unit:
            return "unit is empty; write the unit the quantity is in"
    elif unit:
        return "unit is written but quantity is empty"
    return None


def chemical_errors(
    conn: Connection, site_id: str, values: dict[str, str], today: date
) -> list[str]:
    errors = []
    site = None
    number = site_id_value(site_id)
    if number is not None:
        site = conn.execute(
            "SELECT id, name FROM sites WHERE id=?", (number,)
        ).fetchone()
    if site is None:
        errors.append("choose a site that exists")
    if not values["product_identifier"]:
        errors.append("product identifier is empty; copy it from the SDS")
    if not values["work_area"]:
        errors.append("work area / storage place is empty")
    qerr = quantity_error(values["quantity"], values["unit"])
    if qerr:
        errors.append(qerr)
    rev = values["sds_revision_date"]
    if rev and not valid_date(rev):
        errors.append(f"SDS revision date {rev!r} is not YYYY-MM-DD")
    elif rev and date.fromisoformat(rev) > today:
        errors.append(
            f"SDS revision date {rev} is after today ({today}); "
            "the sheet cannot have been revised yet"
        )
    if site is not None and values["product_identifier"]:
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
