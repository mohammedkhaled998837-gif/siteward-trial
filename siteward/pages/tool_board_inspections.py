"""Tool board inspections: validation, recording, correction
and withdraw/restore of inspections. Split from
tool_board_actions.py by job; the actions mixin inherits this.
"""

from .board_equipment_common import (
    EquipmentBoardCommonMixin,
    append_note,
    equipment_inspect_form,
    equipment_inspection_correct_form,
    kind_options,
)
from .common import Connection, Fields, Response, Row, duplicate_id_error

GUARD_STATES = {
    "present": "guard present",
    "missing": "guard missing",
    "not_applicable": "no guard applies",
}
INSPECT_FIELDS = (
    "inspected_date",
    "inspector",
    "result",
    "guard_state",
    "defect",
    "notes",
)


class ToolBoardInspectionsMixin(EquipmentBoardCommonMixin):
    def _tool_reason_errors(self, f: Fields) -> list[str]:
        return self._reason_errors(f)

    @staticmethod
    def _tool_note(old: str, addition: str) -> str:
        return append_note(old, addition)

    def _tool_refusal(self, record: Row, errors: list[str]) -> Response:
        return self._equipment_refusal(
            record,
            errors,
            title="Tool",
            href=f"/tool-board/{record['id']}",
            back_label="Back to tool",
        )

    # -- inspections --------------------------------------------------------
    def _tool_inspect_errors(
        self,
        conn: Connection,
        record: Row,
        values: dict[str, str],
        exclude_pk: object = None,
    ) -> list[str]:
        def guard_errors() -> list[str]:
            errors = []
            if values["guard_state"] not in GUARD_STATES:
                errors.append(
                    "guard_state is not chosen; choose guard present, "
                    "guard missing, or no guard applies as found — it "
                    "is never chosen for you."
                )
            if values["result"] == "pass" and values["guard_state"] == "missing":
                errors.append(
                    "guard_state is missing on a pass; a power-operated "
                    "tool designed to accommodate a guard is equipped "
                    "with it when in use (29 CFR 1926.300(b)(1)) — "
                    "record a fail naming the defect instead."
                )
            return errors

        errors = self._equipment_inspect_errors(
            conn,
            record,
            values,
            table="tool_inspections",
            fk="tool_pk",
            subject="tool",
            extra_errors_fn=guard_errors,
            exclude_pk=exclude_pk,
        )
        if values["inspected_date"] and self.valid_date(values["inspected_date"]):
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (record["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(
                site, values["inspected_date"], "tool inspection"
            )
            if problem:
                errors.append(problem)
        return errors

    @staticmethod
    def _tool_inspect_form() -> str:
        guard_options = kind_options(GUARD_STATES)
        return equipment_inspect_form(
            f"<label>Guard</label><select name='guard_state'>{guard_options}</select>"
        )

    @staticmethod
    def _tool_inspection_correct_form(r: Row) -> str:
        guard_options = kind_options(GUARD_STATES, r["guard_state"])
        return equipment_inspection_correct_form(
            r,
            f"<label>guard_state</label><select name='guard_state'>"
            f"{guard_options}</select>",
        )

    def _tool_inspect(self, conn: Connection, record: Row, f: Fields) -> Response:
        values = {k: f.get(k, "").strip() for k in INSPECT_FIELDS}
        inspection_id = f.get("inspection_id", "").strip()
        errors = []
        if record["withdrawn"]:
            errors.append(
                "this tool is withdrawn; restore it before recording an inspection."
            )
        if not inspection_id:
            errors.append(
                "inspection_id is empty; enter it — it is never filled in for you."
            )
        else:
            duplicate = duplicate_id_error(
                conn,
                "tool_inspections",
                "inspection_id",
                inspection_id,
                "Inspection ID",
                "inspection",
            )
            if duplicate:
                errors.append(duplicate)
        errors += self._tool_inspect_errors(conn, record, values)
        if errors:
            return self._tool_refusal(record, errors)
        conn.execute(
            "INSERT INTO tool_inspections(inspection_id, tool_pk, "
            "inspected_date, inspector, result, guard_state, defect, "
            "notes) VALUES (?,?,?,?,?,?,?,?)",
            (
                inspection_id,
                record["id"],
                values["inspected_date"],
                values["inspector"],
                values["result"],
                values["guard_state"],
                values["defect"],
                values["notes"],
            ),
        )
        conn.commit()
        return self.redirect(f"/tool-board/{record['id']}")

    def _tool_inspection_action(
        self, conn: Connection, record: Row, f: Fields, form: str
    ) -> Response:
        pk = f.get("inspection_pk", "").strip()
        row = None
        if pk.isdigit():
            row = conn.execute(
                "SELECT * FROM tool_inspections WHERE id=? AND tool_pk=?",
                (pk, record["id"]),
            ).fetchone()
        if row is None:
            return self._tool_refusal(record, ["that inspection is not on this tool."])
        errors = self._tool_reason_errors(f)
        if form == "withdraw_inspection" and row["withdrawn"]:
            errors.append("this inspection is already withdrawn.")
        if form == "restore_inspection" and not row["withdrawn"]:
            errors.append("this inspection is not withdrawn.")
        if form in ("restore_inspection", "correct_inspection") and record["withdrawn"]:
            # A live inspection must not stand on a withdrawn
            # tool: recording one there is refused, so restoring
            # or correcting one is too, until the tool itself is
            # restored. Withdrawing an inspection stays allowed,
            # so the record can still be cleaned up.
            errors.append(
                f"tool {record['tool_id']} is withdrawn "
                f"({record['withdraw_reason']}); restore it before "
                "restoring or correcting an inspection on it, so no "
                "live inspection stands on a withdrawn tool. "
                "Nothing was saved."
            )
        values = {k: f.get(k, "").strip() for k in INSPECT_FIELDS}
        if form == "correct_inspection":
            if row["withdrawn"]:
                errors.append(
                    "this inspection is withdrawn; restore it before correcting."
                )
            errors += self._tool_inspect_errors(conn, record, values, row["id"])
        if form == "restore_inspection" and row["withdrawn"]:
            standing = {k: str(row[k]) for k in INSPECT_FIELDS}
            errors += self._tool_inspect_errors(conn, record, standing, row["id"])
        if errors:
            return self._tool_refusal(record, errors)
        if form == "correct_inspection":
            changes = "; ".join(
                f"{k} {row[k]} -> {values[k]}"
                for k in INSPECT_FIELDS
                if str(row[k]) != values[k]
            )
            if not changes:
                return self._tool_refusal(
                    record,
                    [
                        (
                            f"Inspection {row['inspection_id']} already "
                            "stands with these values; nothing was changed."
                        )
                    ],
                )
            note = self._tool_note(
                row["correction_note"],
                f"Corrected {f['event_date'].strip()} by "
                f"{f['actor'].strip()}: {f['reason'].strip()} ({changes})",
            )
            conn.execute(
                "UPDATE tool_inspections SET inspected_date=?, "
                "inspector=?, result=?, guard_state=?, defect=?, "
                "notes=?, correction_note=? WHERE id=?",
                (
                    values["inspected_date"],
                    values["inspector"],
                    values["result"],
                    values["guard_state"],
                    values["defect"],
                    values["notes"],
                    note,
                    row["id"],
                ),
            )
        else:
            verb = "Withdrawn" if form == "withdraw_inspection" else "Restored"
            note = self._tool_note(
                row["correction_note"],
                f"{verb} {f['event_date'].strip()} by "
                f"{f['actor'].strip()}: {f['reason'].strip()}",
            )
            if form == "withdraw_inspection":
                conn.execute(
                    "UPDATE tool_inspections SET withdrawn=1, "
                    "withdraw_reason=?, correction_note=? WHERE id=?",
                    (f["reason"].strip(), note, row["id"]),
                )
            else:
                conn.execute(
                    "UPDATE tool_inspections SET withdrawn=0, "
                    "withdraw_reason='', correction_note=? WHERE id=?",
                    (note, row["id"]),
                )
        conn.commit()
        return self.redirect(f"/tool-board/{record['id']}")
