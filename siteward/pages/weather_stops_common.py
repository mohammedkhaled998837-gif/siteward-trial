"""Shared weather-stop calculations: threshold verdict and
duration from the entered values, never typed.
"""

import re
from datetime import datetime
from decimal import Decimal

from ..importing_common import identity_key
from .common import Connection, Row

COMPARISONS = ("at_or_above", "at_or_below")
NUMBER = re.compile(r"-?\d{1,9}(\.\d{1,6})?$")
WHEN = "%Y-%m-%d %H:%M"


def when(value: str) -> datetime | None:
    try:
        return datetime.strptime(value, WHEN)
    except ValueError:
        return None


def threshold_met(row: Row) -> bool:
    measured = Decimal(row["measured_value"])
    threshold = Decimal(row["threshold_value"])
    if row["comparison"] == "at_or_above":
        return measured >= threshold
    return measured <= threshold


def identical_live_weather_stop(
    conn: Connection,
    site_id: int,
    stopped_at: str,
    condition: str,
    work_stopped: str,
    exclude_id: int | None = None,
) -> str | None:
    """Stop ID of the identical live stop, or None.

    The same stop for the same work at the same site and
    moment, recorded or restored beside its twin, would
    double its minutes and worker-minutes; a withdrawn stop
    does not block.
    """
    for other in conn.execute(
        "SELECT id, stop_id, condition, work_stopped "
        "FROM weather_stops WHERE site_id=? AND stopped_at=? "
        "AND withdrawn=0 ORDER BY id",
        (site_id, stopped_at),
    ):
        if other["id"] == exclude_id:
            continue
        if identity_key(other["condition"]) == identity_key(condition) and identity_key(
            other["work_stopped"]
        ) == identity_key(work_stopped):
            return str(other["stop_id"])
    return None


def duration_minutes(row: Row) -> int | None:
    if not row["resumed_at"]:
        return None
    start = when(row["stopped_at"])
    end = when(row["resumed_at"])
    if start is None or end is None:
        return None
    return int((end - start).total_seconds() // 60)
