"""Equipment inspection pages: inspect, void, restore."""

from datetime import date

from .. import store
from ..importing_common import identity_key
from .common import Connection, Fields, Files, Response, Row
from .equipment_common import (
    EquipmentBaseMixin,
    corrected_inspection_date,
    corrected_inspection_result_notes,
    duplicate_inspection_error,
    equipment_site,
    inspection_errors,
    inspection_fields,
    ladder_blank_fail_error,
    ladder_fail_notes_error,
    record_inspection,
    void_reveals_blank_ladder_fail_error,
)


class EquipmentInspectionsMixin(EquipmentBaseMixin):
    # -- inspections ------------------------------------------------------
    def equipment_inspect(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        item = self._item(conn, pk)
        errors: list[str] = []
        when_text, when, inspector, result, notes = inspection_fields(f)
        if item is None:
            errors.append("Equipment item not found.")
        elif item["retired_reason"]:
            errors.append(
                f"{item['item_id']} is retired ({item['retired_reason']}); "
                "restore it before recording an inspection."
            )
        inspection_errors(
            errors,
            today=self.today_fn(),
            when_text=when_text,
            when=when,
            inspector=inspector,
            inspector_required="inspector is required — who inspected it.",
            result=result,
            notes=notes,
            fail_notes_error=(
                ladder_fail_notes_error(item["kind"]) if item is not None else ""
            ),
        )
        if item is not None and when is not None:
            problem = self.lifecycle_error(
                equipment_site(conn, str(item["site"])),
                when.isoformat(),
                "equipment inspection",
            )
            if problem:
                errors.append(problem)
        if item is not None and not errors:
            duplicate = duplicate_inspection_error(
                conn, item, when, inspector, result, notes
            )
            if duplicate:
                errors.append(duplicate)
        if errors:
            return self._refuse(errors)
        assert item is not None and when is not None
        record_inspection(
            conn, item, when, inspector, result, notes, on=self.today_fn()
        )
        return self.redirect("/equipment")

    def equipment_inspection_correct_inspector(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        row: Row | None = conn.execute(
            "SELECT i.*, e.item_id AS item_code, e.kind AS item_kind "
            "FROM equipment_inspections i "
            "JOIN equipment_items e ON e.id=i.item_id WHERE i.id=?",
            (int(pk),),
        ).fetchone()
        inspector = f.get("inspector", "").strip()
        reason = f.get("reason", "").strip()
        errors: list[str] = []
        if row is None:
            errors.append("Inspection not found.")
        elif row["void_reason"]:
            errors.append(
                "That inspection is void; restore it before correcting "
                "the inspector, nothing changed."
            )
        when, date_errors = corrected_inspection_date(
            f,
            str(row["inspection_date"]) if row is not None else "",
            self.today_fn(),
        )
        errors += date_errors
        result, notes, result_errors = corrected_inspection_result_notes(
            f,
            str(row["result"]) if row is not None else "",
            str(row["notes"] or "") if row is not None else "",
            fail_notes_error=(
                ladder_fail_notes_error(row["item_kind"]) if row is not None else ""
            ),
        )
        errors += result_errors
        same_inspector = row is not None and identity_key(inspector) == identity_key(
            str(row["inspector"])
        )
        same_date = (
            row is not None
            and when is not None
            and when.isoformat() == str(row["inspection_date"])
        )
        same_result = row is not None and result == str(row["result"])
        same_notes = row is not None and identity_key(notes) == identity_key(
            str(row["notes"] or "")
        )
        if not inspector:
            errors.append("inspector is required — who inspected it.")
        elif len(inspector) > 200:
            errors.append(
                f"inspector is too long: {len(inspector)} characters; limit 200."
            )
        elif same_inspector and same_date and same_result and same_notes:
            assert row is not None
            errors.append(
                f"inspector is already {str(row['inspector']).strip()} "
                f"on {row['inspection_date']}; nothing changed."
            )
        elif row is not None and not row["void_reason"] and inspector and when:
            item = self._item(conn, str(row["item_id"]))
            if item is not None:
                problem = self.lifecycle_error(
                    equipment_site(conn, str(item["site"])),
                    when.isoformat(),
                    "equipment inspection",
                )
                if problem:
                    errors.append(problem)
                duplicate = duplicate_inspection_error(
                    conn,
                    item,
                    when,
                    inspector,
                    result,
                    notes,
                    exclude_id=row["id"],
                )
                if duplicate:
                    errors.append(duplicate)
        if not reason:
            errors.append("A written reason is required; nothing changed.")
        if errors:
            return self._refuse(errors)
        assert row is not None and when is not None
        changes = []
        if not same_inspector:
            changes.append(f"inspector {row['inspector']} -> {inspector}")
        if not same_date:
            changes.append(
                f"inspection_date {row['inspection_date']} -> {when.isoformat()}"
            )
        if not same_result:
            changes.append(f"result {row['result']} -> {result}")
        if not same_notes:
            changes.append(f"notes {row['notes'] or ''} -> {notes}")
        note = "; ".join(changes) + f": {reason}"
        conn.execute(
            "UPDATE equipment_inspections SET inspector=?, inspection_date=?, "
            "result=?, notes=?, "
            "correction_note=CASE WHEN correction_note='' THEN ? "
            "ELSE correction_note || '; ' || ? END WHERE id=?",
            (inspector, when.isoformat(), result, notes, note, note, row["id"]),
        )
        store.audit(
            conn,
            "equipment",
            row["item_code"],
            "inspection inspector corrected",
            note,
            on=self.today_fn(),
        )
        return self.redirect("/equipment")

    def equipment_inspection_void(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        row: Row | None = conn.execute(
            "SELECT i.*, e.item_id AS item_code, e.kind AS item_kind "
            "FROM equipment_inspections i "
            "JOIN equipment_items e ON e.id=i.item_id WHERE i.id=?",
            (int(pk),),
        ).fetchone()
        reason = f.get("reason", "").strip()
        errors: list[str] = []
        if row is None:
            errors.append("Inspection not found.")
        elif row["void_reason"]:
            errors.append(f"That inspection is already void: {row['void_reason']}.")
        else:
            problem = void_reveals_blank_ladder_fail_error(
                conn, row["item_id"], row["item_code"], row["item_kind"], row["id"]
            )
            if problem:
                errors.append(problem)
        if not reason:
            errors.append(
                "A written void reason is required; the record stays visible."
            )
        if errors:
            return self._refuse(errors)
        assert row is not None
        conn.execute(
            "UPDATE equipment_inspections SET void_reason=? WHERE id=?",
            (reason, row["id"]),
        )
        store.audit(
            conn,
            "equipment",
            row["item_code"],
            "inspection voided",
            reason,
            on=self.today_fn(),
        )
        return self.redirect("/equipment")

    def equipment_inspection_restore(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        row: Row | None = conn.execute(
            "SELECT i.*, e.item_id AS item_code, e.kind AS item_kind, "
            "e.site AS item_site, "
            "e.retired_reason AS item_retired_reason "
            "FROM equipment_inspections i "
            "JOIN equipment_items e ON e.id=i.item_id WHERE i.id=?",
            (int(pk),),
        ).fetchone()
        reason = f.get("reason", "").strip()
        errors: list[str] = []
        if row is None:
            errors.append("Inspection not found.")
        elif not row["void_reason"]:
            errors.append("That inspection is not void; nothing changed.")
        elif row["item_retired_reason"]:
            # A live inspection must not stand on a retired item:
            # recording one there is refused, so restoring one is
            # too, until the item itself is restored.
            errors.append(
                f"{row['item_code']} is retired "
                f"({row['item_retired_reason']}); restore it before "
                "restoring an inspection on it, so no live inspection "
                "stands on a retired item. Nothing was saved."
            )
        if row is not None and row["void_reason"]:
            blank_fail = ladder_blank_fail_error(
                row["item_kind"], row["result"], row["notes"]
            )
            if blank_fail:
                errors.append(blank_fail)
            problem = self._equipment_life_error(
                conn,
                str(row["item_site"]),
                str(row["inspection_date"]),
                "equipment inspection",
            )
            if problem:
                errors.append(problem)
            item = self._item(conn, str(row["item_id"]))
            if item is not None:
                duplicate = duplicate_inspection_error(
                    conn,
                    item,
                    date.fromisoformat(str(row["inspection_date"])),
                    str(row["inspector"]),
                    str(row["result"]),
                    str(row["notes"] or ""),
                    exclude_id=row["id"],
                )
                if duplicate:
                    errors.append(duplicate)
        if not reason:
            errors.append(
                "A written restore reason is required; the void stays "
                "visible in the audit log."
            )
        if errors:
            return self._refuse(errors)
        assert row is not None
        conn.execute(
            "UPDATE equipment_inspections SET void_reason='' WHERE id=?",
            (row["id"],),
        )
        store.audit(
            conn,
            "equipment",
            row["item_code"],
            "inspection restored",
            f"void was: {row['void_reason']} — {reason}",
            on=self.today_fn(),
        )
        return self.redirect("/equipment")
