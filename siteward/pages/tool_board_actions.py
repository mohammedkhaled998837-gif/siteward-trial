"""Tool board actions: detail, inspections, correction,
withdraw/restore and CSV export. Split from tool_board.py by
job; ToolBoardMixin inherits this.
"""

import csv
import io

from ..importing_common import identity_key
from .board_equipment_common import (
    equipment_correct_form,
    equipment_detail_forms,
    equipment_detail_suffix,
    equipment_reason_form,
    equipment_status,
)
from .common import (
    Connection,
    Fields,
    Files,
    Response,
    Row,
    esc,
    interval_days_value,
)
from .drills_actions import csv_cell
from .tool_board_inspections import GUARD_STATES, ToolBoardInspectionsMixin

KINDS = {
    "hand": "hand tool",
    "power": "power-operated hand tool",
    "abrasive": "abrasive wheel tool",
    "pneumatic": "pneumatic tool",
    "other": "other tool",
}
TOOL_FIELDS = (
    "kind",
    "name",
    "serial",
    "location",
    "interval_days",
    "interval_basis",
    "decided_by",
    "in_service_date",
    "notes",
)


tool_status = equipment_status


class ToolBoardActionsMixin(ToolBoardInspectionsMixin):
    # ToolBoardMixin provides these; declared for the checker.
    def _tool(self, conn: Connection, pk: str) -> Row | None:
        raise NotImplementedError

    def _tool_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _tool_latest(self, conn: Connection) -> dict[int, Row]:
        raise NotImplementedError

    # -- validation -------------------------------------------------------
    def _tool_field_errors(self, values: dict[str, str]) -> list[str]:
        return self._equipment_field_errors(
            values,
            required=(
                "name",
                "serial",
                "location",
                "interval_basis",
                "decided_by",
                "in_service_date",
            ),
            kinds=KINDS,
            kind_phrase="tool kind",
        )

    def _tool_serial_errors(
        self, conn: Connection, serial: str, exclude_pk: object = None
    ) -> list[str]:
        if not serial:
            return []
        # One serial, one identity: case and whitespace respelling
        # of a live tool's serial is the same tool, never a second
        # live record splitting its inspection history.
        for row in conn.execute(
            "SELECT tool_id, serial FROM tools WHERE withdrawn=0 "
            "AND id IS NOT ? ORDER BY id",
            (exclude_pk,),
        ):
            if identity_key(row[1]) == identity_key(serial):
                return [
                    (
                        f"serial {serial} is already recorded on live tool "
                        f"{row[0]}; the same tool is never registered twice."
                    )
                ]
        return []

    # -- detail -----------------------------------------------------------
    def tool_board_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        record = self._tool(conn, pk)
        if record is None:
            return self.html("Tool", "<h1>Not found</h1>", "404 Not Found")
        if method == "POST":
            return self._tool_action(conn, record, f)
        inspections = conn.execute(
            "SELECT * FROM tool_inspections WHERE tool_pk=? "
            "ORDER BY inspected_date DESC, id DESC",
            (record["id"],),
        ).fetchall()
        latest = next((r for r in inspections if not r["withdrawn"]), None)
        _key, label, due = tool_status(record, latest, self.today_fn())
        body = (
            f"<h1>{esc(record['tool_id'])} — {esc(record['name'])}</h1>"
            "<p><a href='/tool-board'>Tool board</a></p>"
            f"<p>Site: {esc(record['site_name'])} · "
            f"{esc(KINDS.get(record['kind'], record['kind']))} · "
            f"serial: {esc(record['serial'])} · "
            f"location: {esc(record['location'])}<br>"
            + equipment_detail_suffix(record, label, due, inspections, GUARD_STATES)
        )
        body += equipment_detail_forms(
            record,
            inspections,
            subject="tool",
            inspect_form=self._tool_inspect_form(),
            correct_form=self._tool_correct_form(record),
            reason_form=self._tool_reason_form,
            inspection_correct_form=self._tool_inspection_correct_form,
        )
        return self.html(f"{record['tool_id']} — tool", body)

    @staticmethod
    def _tool_reason_form(form: str, title: str, inspection_pk: object = "") -> str:
        return equipment_reason_form(form, title, inspection_pk)

    def _tool_correct_form(self, record: Row) -> str:
        return equipment_correct_form(
            record, kinds=KINDS, fields=TOOL_FIELDS, title="Correct tool"
        )

    # -- actions ----------------------------------------------------------
    def _tool_action(self, conn: Connection, record: Row, f: Fields) -> Response:
        form = f.get("form", "")
        if form == "inspect":
            return self._tool_inspect(conn, record, f)
        if form == "correct":
            return self._tool_correct(conn, record, f)
        if form in ("withdraw", "restore"):
            return self._tool_withdraw(conn, record, f, form)
        if form in ("correct_inspection", "withdraw_inspection", "restore_inspection"):
            return self._tool_inspection_action(conn, record, f, form)
        return self._tool_refusal(record, [f"form '{form}' is not known."])

    def _tool_correct(self, conn: Connection, record: Row, f: Fields) -> Response:
        if record["withdrawn"]:
            return self._tool_refusal(
                record, ["this tool is withdrawn; restore it before correcting."]
            )
        values = {k: f.get(k, "").strip() for k in TOOL_FIELDS}
        errors = self._tool_reason_errors(f)
        errors += self._tool_field_errors(values)
        errors += self._equipment_in_service_errors(
            conn,
            record,
            values["in_service_date"],
            table="tool_inspections",
            fk="tool_pk",
            subject="tool",
        )
        errors += self._tool_serial_errors(conn, values["serial"], record["id"])
        if errors:
            return self._tool_refusal(record, errors)
        # 07 is the recorded 7, not a change; compare the number.
        values["interval_days"] = str(interval_days_value(values["interval_days"]))
        changes = "; ".join(
            f"{k} {record[k]} -> {values[k]}"
            for k in TOOL_FIELDS
            if str(record[k]) != values[k]
        )
        if not changes:
            return self._tool_refusal(
                record,
                [
                    (
                        f"Tool {record['tool_id']} already "
                        "stands with these values; nothing was changed."
                    )
                ],
            )
        note = self._tool_note(
            record["correction_note"],
            f"Corrected {f['event_date'].strip()} by "
            f"{f['actor'].strip()}: {f['reason'].strip()} ({changes})",
        )
        conn.execute(
            "UPDATE tools SET kind=?, name=?, serial=?, location=?, "
            "interval_days=?, interval_basis=?, decided_by=?, "
            "in_service_date=?, notes=?, correction_note=? WHERE id=?",
            (
                values["kind"],
                values["name"],
                values["serial"],
                values["location"],
                interval_days_value(values["interval_days"]),
                values["interval_basis"],
                values["decided_by"],
                values["in_service_date"],
                values["notes"],
                note,
                record["id"],
            ),
        )
        conn.commit()
        return self.redirect(f"/tool-board/{record['id']}")

    def _tool_withdraw(
        self, conn: Connection, record: Row, f: Fields, form: str
    ) -> Response:
        errors = self._tool_reason_errors(f)
        if form == "withdraw" and record["withdrawn"]:
            errors.append("this tool is already withdrawn.")
        if form == "restore" and not record["withdrawn"]:
            errors.append("this tool is not withdrawn.")
        if form == "restore" and record["withdrawn"]:
            errors += self._tool_serial_errors(conn, record["serial"], record["id"])
            # Restoring brings the tool back live at its site, so
            # the same site-life rule as recording it applies: a
            # tool entering service after the site closed
            # (withdrawn before closure, so closure was not
            # blocked) stays withdrawn.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (record["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, str(record["in_service_date"]), "tool")
            if problem:
                errors.append(problem)
            # Restoring the tool also revives its standing
            # inspections, so each binds to the site's life
            # like recording or restoring that inspection: one
            # dated after the site closed (tool withdrawn
            # before closure, so closure was not blocked)
            # stays out with the tool.
            for inspection in conn.execute(
                "SELECT inspected_date FROM tool_inspections "
                "WHERE tool_pk=? AND withdrawn=0 "
                "ORDER BY inspected_date",
                (record["id"],),
            ):
                problem = self.lifecycle_error(
                    site,
                    str(inspection["inspected_date"]),
                    "tool inspection",
                )
                if problem:
                    errors.append(problem)
                    break
        if errors:
            return self._tool_refusal(record, errors)
        note = self._tool_note(
            record["correction_note"],
            f"{'Withdrawn' if form == 'withdraw' else 'Restored'} "
            f"{f['event_date'].strip()} by {f['actor'].strip()}: "
            f"{f['reason'].strip()}",
        )
        if form == "withdraw":
            conn.execute(
                "UPDATE tools SET withdrawn=1, withdraw_reason=?, "
                "correction_note=? WHERE id=?",
                (f["reason"].strip(), note, record["id"]),
            )
        else:
            conn.execute(
                "UPDATE tools SET withdrawn=0, withdraw_reason='', "
                "correction_note=? WHERE id=?",
                (note, record["id"]),
            )
        conn.commit()
        return self.redirect(f"/tool-board/{record['id']}")

    # -- export -----------------------------------------------------------
    def tool_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "tool_id",
                "site",
                "kind",
                "name",
                "serial",
                "location",
                "in_service_date",
                "interval_days",
                "interval_basis",
                "decided_by",
                "last_inspection",
                "last_result",
                "last_guard_state",
                "next_due",
                "status",
                "notes",
                "correction_note",
            ]
        )
        latest = self._tool_latest(conn)
        for r in self._tool_rows(conn):
            last = latest.get(r["id"])
            _key, label, due = tool_status(r, last, self.today_fn())
            writer.writerow(
                [
                    csv_cell(r["tool_id"]),
                    csv_cell(r["site_name"]),
                    KINDS.get(r["kind"], r["kind"]),
                    csv_cell(r["name"]),
                    csv_cell(r["serial"]),
                    csv_cell(r["location"]),
                    r["in_service_date"],
                    r["interval_days"],
                    csv_cell(r["interval_basis"]),
                    csv_cell(r["decided_by"]),
                    last["inspected_date"] if last else "",
                    last["result"] if last else "",
                    last["guard_state"] if last else "",
                    due,
                    label,
                    csv_cell(r["notes"]),
                    csv_cell(r["correction_note"]),
                ]
            )
        return self.download("tool-board.csv", out.getvalue())
