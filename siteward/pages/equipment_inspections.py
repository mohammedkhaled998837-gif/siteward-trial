"""Equipment inspection pages: inspect, void, restore."""

from .. import store
from .common import Connection, Fields, Files, Response, Row
from .equipment_common import (
    EquipmentBaseMixin,
    inspection_errors,
    inspection_fields,
    record_inspection,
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
        )
        if errors:
            return self._refuse(errors)
        assert item is not None and when is not None
        record_inspection(conn, item, when, inspector, result, notes)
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
