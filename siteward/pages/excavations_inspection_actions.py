"""Excavation inspection withdraw/correct and CSV, split move-only."""

import csv
import io
from typing import TYPE_CHECKING, cast

from .common import Connection, Fields, Files, PageMixin, Response, Row
from .drills_actions import csv_cell
from .excavations_helpers import SYSTEMS as SYSTEMS
from .excavations_helpers import depth_errors as depth_errors
from .excavations_helpers import (
    duplicate_excavation_error as duplicate_excavation_error,
)
from .excavations_helpers import duplicate_live_excavation as duplicate_live_excavation
from .excavations_helpers import excavation_flags as excavation_flags
from .excavations_helpers import last_inspection as last_inspection
from .excavations_helpers import standing_inspections as standing_inspections
from .excavations_helpers import system_errors as system_errors


class ExcavationsInspectionActionsMixin(PageMixin):
    if TYPE_CHECKING:

        def _excavation_refusal(
            self, excavation: Row, errors: list[str], back: str = ""
        ) -> Response: ...
        def _excavation_rows(self, conn: Connection) -> list[Row]: ...
        def _identical_standing_inspection_error(
            self,
            conn: Connection,
            excavation: Row,
            values: dict[str, str],
            exclude_id: int = 0,
        ) -> str | None: ...
        def _inspections_by_excavation(
            self, conn: Connection
        ) -> dict[int, list[Row]]: ...

    def _inspection_withdraw(
        self, conn: Connection, excavation: Row, f: Fields, form: str
    ) -> Response:
        reason, actor, event_date, errors = self._withdraw_fields(f)
        inspection_id = f.get("inspection_id", "").strip()
        if not inspection_id:
            errors.insert(
                0,
                "inspection_id is empty; enter it — it is never filled in for you.",
            )
        inspection = None
        if (
            inspection_id.isascii()
            and inspection_id.isdigit()
            and len(inspection_id) <= 18
        ):
            inspection = cast(
                Row | None,
                conn.execute(
                    "SELECT * FROM excavation_inspections "
                    "WHERE id=? AND excavation_pk=?",
                    (int(inspection_id), excavation["id"]),
                ).fetchone(),
            )
        if inspection_id and inspection is None:
            errors.append(
                f"inspection_id '{inspection_id}' is not an "
                "inspection of this excavation."
            )
        if form == "restore_inspection" and excavation["withdrawn"]:
            # An inspection restored onto a withdrawn excavation
            # would stand live on it and revive as the latest
            # standing inspection the moment the excavation is
            # restored, without anyone restoring it on a live
            # excavation. Withdrawing an inspection on a
            # withdrawn excavation stays allowed as cleanup.
            errors.append(
                f"Excavation {excavation['excavation_id']} is "
                "withdrawn; restore the excavation before "
                "restoring an inspection on it. The inspection "
                "stays withdrawn."
            )
        if inspection is not None:
            if form == "withdraw_inspection" and inspection["withdrawn"]:
                errors.append("That inspection is already withdrawn.")
            if form == "restore_inspection" and not inspection["withdrawn"]:
                errors.append("That inspection is standing, not withdrawn.")
            if form == "restore_inspection" and inspection["withdrawn"]:
                duplicate = self._identical_standing_inspection_error(
                    conn,
                    excavation,
                    {
                        k: str(inspection[k] or "")
                        for k in (
                            "inspected_date",
                            "competent_person",
                            "result",
                            "findings",
                            "precautions",
                            "notes",
                        )
                    },
                    int(inspection["id"]),
                )
                if duplicate:
                    errors.append(duplicate)
                site = conn.execute(
                    "SELECT * FROM sites WHERE id=?", (excavation["site_id"],)
                ).fetchone()
                problem = self.lifecycle_error(
                    site, inspection["inspected_date"], "excavation inspection"
                )
                if problem:
                    errors.append(problem)
        if errors or inspection is None:
            return self._excavation_refusal(excavation, errors)
        verb = "withdrawn" if form == "withdraw_inspection" else "restored"
        event = f"{verb}: {reason} (by {actor} on {event_date})"
        note = (
            f"{inspection['correction_note']}; {event}"
            if inspection["correction_note"]
            else event
        )
        if form == "withdraw_inspection":
            conn.execute(
                "UPDATE excavation_inspections SET withdrawn=1, "
                "withdraw_reason=?, correction_note=? WHERE id=?",
                (f"{reason} (by {actor} on {event_date})", note, inspection["id"]),
            )
        else:
            conn.execute(
                "UPDATE excavation_inspections SET withdrawn=0, "
                "withdraw_reason='', correction_note=? WHERE id=?",
                (note, inspection["id"]),
            )
        return self.redirect(f"/excavations/{excavation['id']}")

    def _inspection_correct_competent(
        self, conn: Connection, excavation: Row, f: Fields
    ) -> Response:
        name = f.get("competent_person", "").strip()
        reason = f.get("reason", "").strip()
        inspection_id = f.get("inspection_id", "").strip()
        errors = []
        if not inspection_id:
            errors.append(
                "inspection_id is empty; enter it — it is never filled in for you."
            )
        if not name:
            errors.append(
                "competent_person is empty; enter it — it is never filled in for you."
            )
        if not reason:
            errors.append("reason is empty; enter it — it is never filled in for you.")
        inspection = None
        if (
            inspection_id.isascii()
            and inspection_id.isdigit()
            and len(inspection_id) <= 18
        ):
            inspection = cast(
                Row | None,
                conn.execute(
                    "SELECT * FROM excavation_inspections "
                    "WHERE id=? AND excavation_pk=?",
                    (int(inspection_id), excavation["id"]),
                ).fetchone(),
            )
        if inspection_id and inspection is None:
            errors.append(
                f"inspection_id '{inspection_id}' is not an "
                "inspection of this excavation."
            )
        if inspection is not None:
            if inspection["withdrawn"]:
                errors.append(
                    "That inspection is withdrawn; restore it before correcting it."
                )
            elif name and name == inspection["competent_person"]:
                errors.append(
                    f"competent_person is already '{name}'; nothing was changed."
                )
            elif name:
                duplicate = self._identical_standing_inspection_error(
                    conn,
                    excavation,
                    {
                        "inspected_date": str(inspection["inspected_date"]),
                        "competent_person": name,
                        "result": str(inspection["result"] or ""),
                        "findings": str(inspection["findings"] or ""),
                        "precautions": str(inspection["precautions"] or ""),
                        "notes": str(inspection["notes"] or ""),
                    },
                    int(inspection["id"]),
                )
                if duplicate:
                    errors.append(duplicate)
        if errors or inspection is None:
            return self._excavation_refusal(excavation, errors)
        note = f"competent_person {inspection['competent_person']} -> {name}: {reason}"
        if inspection["correction_note"]:
            note = f"{inspection['correction_note']}; {note}"
        conn.execute(
            "UPDATE excavation_inspections SET competent_person=?, "
            "correction_note=? WHERE id=?",
            (name, note, inspection["id"]),
        )
        return self.redirect(f"/excavations/{excavation['id']}")

    def excavations_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        today = self.today_fn().isoformat()
        inspections = self._inspections_by_excavation(conn)
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "excavation_id",
                "site",
                "location",
                "depth_feet",
                "protective_system",
                "system_detail",
                "opened_date",
                "last_inspected",
                "competent_person",
                "last_result",
                "findings",
                "status",
                "notes",
                "correction_note",
                "withdraw_reason",
            ]
        )
        for excavation in self._excavation_rows(conn):
            flags = excavation_flags(
                excavation,
                inspections.get(int(excavation["id"]), []),
                today,
            )
            last = cast(Row | None, flags["last"])
            if not flags["live"]:
                status = "withdrawn"
            elif flags["do_not_enter"]:
                status = "do-not-enter"
            elif flags["never"]:
                status = "never inspected"
            elif flags["not_today"]:
                status = "not inspected today"
            else:
                status = "inspected today"
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        excavation["excavation_id"],
                        excavation["site_name"],
                        excavation["location"],
                        excavation["depth_feet"],
                        excavation["protective_system"],
                        excavation["system_detail"],
                        excavation["opened_date"],
                        last["inspected_date"] if last is not None else "",
                        last["competent_person"] if last is not None else "",
                        last["result"] if last is not None else "",
                        last["findings"] if last is not None else "",
                        status,
                        excavation["notes"],
                        excavation["correction_note"],
                        excavation["withdraw_reason"],
                    )
                ]
            )
        return self.download("excavations.csv", out.getvalue())
