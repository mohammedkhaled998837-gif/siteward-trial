"""Shared weather-stop calculations: threshold verdict and
duration from the entered values, never typed.
"""

import re
from datetime import datetime
from decimal import Decimal

from .common import Row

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


def duration_minutes(row: Row) -> int | None:
    if not row["resumed_at"]:
        return None
    start = when(row["stopped_at"])
    end = when(row["resumed_at"])
    if start is None or end is None:
        return None
    return int((end - start).total_seconds() // 60)
