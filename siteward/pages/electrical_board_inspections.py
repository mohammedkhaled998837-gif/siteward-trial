"""Electrical board inspections: validation, recording,
correction and withdraw/restore of inspections. Split from
electrical_board_actions.py by job; the actions mixin inherits
this.
"""

from .board_equipment_common import (
    EquipmentBoardCommonMixin,
    append_note,
    equipment_inspect_form,
    equipment_inspection_correct_form,
)
from .common import Connection, Fields, Response, Row

INSPECT_FIELDS = ("inspected_date", "inspector", "result", "defect", "notes")


class ElectricalBoardInspectionsMixin(EquipmentBoardCommonMixin):
    def _electrical_reason_errors(self, f: Fields) -> list[str]:
        return self._reason_errors(f)

    @staticmethod
    def _electrical_note(old: str, addition: str) -> str:
        return append_note(old, addition)

    def _electrical_refusal(self, record: Row, errors: list[str]) -> Response:
        return self._equipment_refusal(
            record,
            errors,
            title="Electrical installation",
            href=f"/electrical-board/{record['id']}",
            back_label="Back to installation",
        )

    def _electrical_inspect_errors(
        self,
        conn: Connection,
        record: Row,
        values: dict[str, str],
        exclude_pk: object = None,
    ) -> list[str]:
        return self._equipment_inspect_errors(
            conn,
            record,
            values,
            table="electrical_inspections",
            fk="installation_id",
            subject="installation",
            exclude_pk=exclude_pk,
        )

    @staticmethod
    def _electrical_inspect_form() -> str:
        return equipment_inspect_form()

    @staticmethod
    def _electrical_inspection_correct_form(r: Row) -> str:
        return equipment_inspection_correct_form(r)

    def _electrical_inspect(self, conn: Connection, record: Row, f: Fields) -> Response:
        values = {k: f.get(k, "").strip() for k in INSPECT_FIELDS}
        inspection_id = f.get("inspection_id", "").strip()
        errors = []
        if record["withdrawn"]:
            errors.append(
                "this installation is withdrawn; restore it before "
                "recording an inspection."
            )
        if not inspection_id:
            errors.append(
                "inspection_id is empty; enter it — it is never filled in for you."
            )
        elif conn.execute(
            "SELECT 1 FROM electrical_inspections WHERE lower(inspection_id)=lower(?)",
            (inspection_id,),
        ).fetchone():
            errors.append(f"inspection ID {inspection_id} is already recorded.")
        errors += self._electrical_inspect_errors(conn, record, values)
        if errors:
            return self._electrical_refusal(record, errors)
        conn.execute(
            "INSERT INTO electrical_inspections(inspection_id, "
            "installation_id, inspected_date, inspector, result, "
            "defect, notes) VALUES (?,?,?,?,?,?,?)",
            (
                inspection_id,
                record["id"],
                values["inspected_date"],
                values["inspector"],
                values["result"],
                values["defect"],
                values["notes"],
            ),
        )
        conn.commit()
        return self.redirect(f"/electrical-board/{record['id']}")

    def _electrical_inspection_action(
        self, conn: Connection, record: Row, f: Fields, form: str
    ) -> Response:
        pk = f.get("inspection_pk", "").strip()
        row = None
        if pk.isdigit():
            row = conn.execute(
                "SELECT * FROM electrical_inspections WHERE id=? AND installation_id=?",
                (pk, record["id"]),
            ).fetchone()
        if row is None:
            return self._electrical_refusal(
                record, ["that inspection is not on this installation."]
            )
        errors = self._electrical_reason_errors(f)
        if form == "withdraw_inspection" and row["withdrawn"]:
            errors.append("this inspection is already withdrawn.")
        if form == "restore_inspection" and not row["withdrawn"]:
            errors.append("this inspection is not withdrawn.")
        values = {k: f.get(k, "").strip() for k in INSPECT_FIELDS}
        if form == "correct_inspection":
            if row["withdrawn"]:
                errors.append(
                    "this inspection is withdrawn; restore it before correcting."
                )
            errors += self._electrical_inspect_errors(conn, record, values, row["id"])
        if form == "restore_inspection" and row["withdrawn"]:
            standing = {k: str(row[k]) for k in INSPECT_FIELDS}
            errors += self._electrical_inspect_errors(conn, record, standing, row["id"])
        if errors:
            return self._electrical_refusal(record, errors)
        if form == "correct_inspection":
            changes = "; ".join(
                f"{k} {row[k]} -> {values[k]}"
                for k in INSPECT_FIELDS
                if str(row[k]) != values[k]
            )
            note = self._electrical_note(
                row["correction_note"],
                f"Corrected {f['event_date'].strip()} by "
                f"{f['actor'].strip()}: {f['reason'].strip()}"
                + (f" ({changes})" if changes else " (no field changed)"),
            )
            conn.execute(
                "UPDATE electrical_inspections SET inspected_date=?, "
                "inspector=?, result=?, defect=?, notes=?, "
                "correction_note=? WHERE id=?",
                (
                    values["inspected_date"],
                    values["inspector"],
                    values["result"],
                    values["defect"],
                    values["notes"],
                    note,
                    row["id"],
                ),
            )
        else:
            verb = "Withdrawn" if form == "withdraw_inspection" else "Restored"
            note = self._electrical_note(
                row["correction_note"],
                f"{verb} {f['event_date'].strip()} by "
                f"{f['actor'].strip()}: {f['reason'].strip()}",
            )
            if form == "withdraw_inspection":
                conn.execute(
                    "UPDATE electrical_inspections SET withdrawn=1, "
                    "withdraw_reason=?, correction_note=? WHERE id=?",
                    (f["reason"].strip(), note, row["id"]),
                )
            else:
                conn.execute(
                    "UPDATE electrical_inspections SET withdrawn=0, "
                    "withdraw_reason='', correction_note=? WHERE id=?",
                    (note, row["id"]),
                )
        conn.commit()
        return self.redirect(f"/electrical-board/{record['id']}")
