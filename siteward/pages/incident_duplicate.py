"""Duplicate-case guard for incident saving.

Sameness ignores case, zero-width characters, NFC/NFD spelling and
extra spaces, so an invisibly respelled copy of a case is still the
same case and cannot double-count the log and the rates.
"""

from collections.abc import Callable
from typing import cast

from .. import importing
from .common import Connection, PageMixin, Row

# identity_key lives in importing_common, which is not annotated yet;
# this alias states the shape relied on here (a stored spelling or
# None in, the comparison key out).
identity_key = cast("Callable[[str | None], str]", importing.identity_key)


class IncidentDuplicateMixin(PageMixin):
    def _duplicate_case(
        self,
        conn: Connection,
        incident_id: int | None,
        values: dict[str, str | int | None],
        existing: Row | None,
    ) -> Row | None:
        """The already-recorded case this save would duplicate, if any."""

        # Sameness ignores case, zero-width characters, NFC/NFD
        # spelling and extra spaces, so an invisibly respelled copy
        # of a case is still the same case and cannot double-count
        # the log and the rates.
        def description_key(text: str | int | None) -> str:
            return " ".join(identity_key(cast("str | None", text)).split())

        def identity(
            worker_id: str | int | None,
            name: str | int | None,
            date: str | int | None,
            description: str | int | None,
        ) -> tuple[str | int | None, str, str | int | None, str]:
            return (
                worker_id,
                identity_key(cast("str | None", name)),
                date,
                description_key(description),
            )

        # The duplicate guard runs on edit too, excluding the case
        # itself: editing a case onto another (same worker, date and
        # description) double-counts the 300 Log exactly as creating
        # the copy would. An edit that leaves that identity unchanged
        # is not making a new copy, so a pair already confirmed
        # separate stays editable without re-confirming.
        identity_changed = existing is None or identity(
            values["worker_employee_id"],
            values["employee_name"],
            values["incident_date"],
            values["description"],
        ) != identity(
            existing["worker_employee_id"],
            existing["employee_name"],
            existing["incident_date"],
            existing["description"],
        )
        duplicate: Row | None = None
        if identity_changed:
            for row in conn.execute(
                "SELECT id, case_number, description, "
                "worker_employee_id, employee_name FROM incidents "
                "WHERE id<>? AND incident_date=? AND NOT withdrawn "
                "ORDER BY id",
                (incident_id or 0, values["incident_date"]),
            ):
                # The same person may be recorded roster-linked on
                # one case and typed by name only on another, in
                # either order, so a name identity match counts
                # whichever side carries the employee ID. Two
                # different employee IDs are two different roster
                # workers even when they share a name.
                same_id = bool(
                    row["worker_employee_id"]
                    and values["worker_employee_id"]
                    and row["worker_employee_id"] == values["worker_employee_id"]
                )
                different_ids = bool(
                    row["worker_employee_id"]
                    and values["worker_employee_id"]
                    and row["worker_employee_id"] != values["worker_employee_id"]
                )
                name_key = description_key(values["employee_name"])
                same_name = bool(
                    name_key and description_key(row["employee_name"]) == name_key
                )
                same_worker = same_id or (same_name and not different_ids)
                if same_worker and description_key(
                    row["description"]
                ) == description_key(values["description"]):
                    duplicate = row
                    break
        return duplicate
