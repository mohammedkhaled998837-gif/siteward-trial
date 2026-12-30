"""Shared near-miss and hazard report helpers."""

from .common import Row
from .drills_csv import csv_cell as _csv_cell

__all__ = ["IMPORT_COLUMNS", "KINDS", "_csv_cell", "_status"]

KINDS = {"near_miss": "Near miss", "hazard": "Hazard"}
IMPORT_COLUMNS = [
    "report_id",
    "kind",
    "site",
    "reported_date",
    "reporter",
    "location",
    "description",
    "immediate_action",
]


def _status(row: Row) -> str:
    if row["withdrawn"]:
        return "withdrawn"
    if row["action_id"]:
        return "converted"
    return "open"
