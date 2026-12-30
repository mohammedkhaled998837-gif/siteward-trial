"""Equipment inspection pages: inspect, void, restore."""

from .. import store
from .common import Connection, Fields, Files, Response, Row
from .equipment_common import EquipmentBaseMixin, _parse_date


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
        when_text = f.get("inspection_date", "").strip()
        when = _parse_date(when_text)
        inspector = f.get("inspector", "").strip()
        result = f.get("result", "").strip()
        notes = f.get("notes", "").strip()
        if item is None:
            errors.append("Equipment item not found.")
        elif item["retired_reason"]:
            errors.append(
                f"{item['item_id']} is retired ({item['retired_reason']}); "
                "restore it before recording an inspection."
            )
        if when is None:
            errors.append(f"inspection_date '{when_text}' is not a YYYY-MM-DD date.")
        elif when > self.today_fn():
            errors.append(
                f"inspection_date {when_text} is in the future; an "
                "inspection is recorded after it happens, nothing was saved."
            )
        if not inspector:
            errors.append("inspector is required — who inspected it.")
        elif len(inspector) > 200:
            errors.append(
                f"inspector is too long: {len(inspector)} characters; limit 200."
            )
        if result not in ("pass", "fail"):
            errors.append(
                "result must be chosen explicitly: pass or fail; no result "
                "is preselected and nothing was saved."
            )
        if len(notes) > 10000:
            errors.append(f"notes are too long: {len(notes)} characters; limit 10000.")
        if errors:
            return self._refuse(errors)
        assert item is not None and when is not None
        conn.execute(
            "INSERT INTO equipment_inspections(item_id,inspection_date,"
            "inspector,result,notes) VALUES(?,?,?,?,?)",
            (item["id"], when.isoformat(), inspector, result, notes),
        )
        store.audit(
            conn,
            "equipment",
            item["item_id"],
            f"inspection {result}",
            f"{when.isoformat()} by {inspector}",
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
            "SELECT i.*, e.item_id AS item_code FROM equipment_inspections i "
            "JOIN equipment_items e ON e.id=i.item_id WHERE i.id=?",
            (int(pk),),
        ).fetchone()
        reason = f.get("reason", "").strip()
        errors: list[str] = []
        if row is None:
            errors.append("Inspection not found.")
        elif row["void_reason"]:
            errors.append(f"That inspection is already void: {row['void_reason']}.")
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
        store.audit(conn, "equipment", row["item_code"], "inspection voided", reason)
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
            "SELECT i.*, e.item_id AS item_code FROM equipment_inspections i "
            "JOIN equipment_items e ON e.id=i.item_id WHERE i.id=?",
            (int(pk),),
        ).fetchone()
        reason = f.get("reason", "").strip()
        errors: list[str] = []
        if row is None:
            errors.append("Inspection not found.")
        elif not row["void_reason"]:
            errors.append("That inspection is not void; nothing changed.")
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
        )
        return self.redirect("/equipment")
