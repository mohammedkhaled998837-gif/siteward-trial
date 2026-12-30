"""Equipment assignment, correction, retire and restore pages."""

from datetime import date

from .. import store
from ..importing_common import canonical_id, identity_key
from .common import Connection, Fields, Files, Response, Row
from .equipment_common import (
    EquipmentBaseMixin,
    _parse_date,
    _validate_item,
    equipment_state,
)


class EquipmentLifecycleMixin(EquipmentBaseMixin):
    # -- assignment -------------------------------------------------------
    def equipment_assign(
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
        employee_id = canonical_id(f.get("employee_id", ""))
        when_text = f.get("assigned_date", "").strip()
        when = _parse_date(when_text)
        worker: Row | None = None
        if employee_id:
            for candidate in conn.execute("SELECT employee_id FROM workers").fetchall():
                if identity_key(candidate["employee_id"]) == identity_key(employee_id):
                    worker = candidate
                    break
        if item is None:
            errors.append("Equipment item not found.")
        if not employee_id:
            errors.append("employee_id is required — who the item is assigned to.")
        elif worker is None:
            errors.append(
                f"employee_id {employee_id} is not on the roster; import or "
                "register the worker first, nothing was assigned."
            )
        if when is None:
            errors.append(f"assigned_date '{when_text}' is not a YYYY-MM-DD date.")
        future = self.future_event_date_error(when_text, "assigned_date")
        if future:
            errors.append(future)
        if item is not None and when is not None:
            if self._open_assignment(conn, item["id"]) is not None:
                errors.append(
                    f"{item['item_id']} is already assigned and not returned; "
                    "return it before assigning it again."
                )
            # Rechecked at assignment, on the assignment date and now:
            # a later fail or retirement blocks even a backdated form.
            latest_then = self._latest_inspection(conn, item["id"], when)
            label, next_due, cleared = equipment_state(item, latest_then, when)
            latest_now = self._latest_inspection(conn, item["id"])
            now_label, _due, now_cleared = equipment_state(
                item, latest_now, self.today_fn()
            )
            if not cleared:
                detail = (
                    f"last inspection {latest_then['inspection_date']} "
                    f"{latest_then['result']}"
                    if latest_then is not None
                    else "no inspection on record"
                )
                errors.append(
                    f"{item['item_id']} cannot be assigned on {when_text}: "
                    f"it is {label} ({detail}; next due: {next_due}). "
                    "Inspect it and record a pass first."
                )
            elif (
                not now_cleared
                and latest_now is not None
                and (latest_now["result"] == "fail" or item["retired_reason"])
            ):
                errors.append(
                    f"{item['item_id']} cannot be assigned: it is now "
                    f"{now_label} (last inspection "
                    f"{latest_now['inspection_date']} {latest_now['result']}); "
                    "a backdated assignment does not dodge the block."
                )
        if errors:
            return self._refuse(errors)
        assert item is not None and when is not None and worker is not None
        conn.execute(
            "INSERT INTO equipment_assignments(item_id,employee_id,assigned_date) "
            "VALUES(?,?,?)",
            (item["id"], worker["employee_id"], when.isoformat()),
        )
        store.audit(
            conn,
            "equipment",
            item["item_id"],
            "assigned",
            f"{worker['employee_id']} on {when.isoformat()}",
        )
        return self.redirect("/equipment")

    def equipment_return(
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
        when_text = f.get("returned_date", "").strip()
        when = _parse_date(when_text)
        note = f.get("note", "").strip()
        assignment = self._open_assignment(conn, item["id"]) if item else None
        if item is None:
            errors.append("Equipment item not found.")
        elif assignment is None:
            errors.append(f"{item['item_id']} has no open assignment to return.")
        if when is None:
            errors.append(f"returned_date '{when_text}' is not a YYYY-MM-DD date.")
        future = self.future_event_date_error(when_text, "returned_date")
        if future:
            errors.append(future)
        elif (
            assignment is not None
            and when is not None
            and when < date.fromisoformat(assignment["assigned_date"])
        ):
            errors.append(
                f"returned_date {when_text} is before assigned_date "
                f"{assignment['assigned_date']}; nothing was saved."
            )
        if errors:
            return self._refuse(errors)
        assert item is not None and assignment is not None and when is not None
        conn.execute(
            "UPDATE equipment_assignments SET returned_date=?, return_note=? "
            "WHERE id=?",
            (when.isoformat(), note, assignment["id"]),
        )
        store.audit(
            conn,
            "equipment",
            item["item_id"],
            "returned",
            f"{assignment['employee_id']} on {when.isoformat()}",
        )
        return self.redirect("/equipment")

    # -- correct / retire / restore ---------------------------------------
    def equipment_correct(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        item = self._item(conn, pk)
        if item is None:
            return self._refuse(["Equipment item not found."])
        reason = f.get("reason", "").strip()
        merged = {
            "item_id": item["item_id"],
            "kind": item["kind"],
            "description": item["description"],
            "site": f.get("site", "").strip() or item["site"],
            "basis": f.get("basis", "").strip(),
            "interval_days": f.get("interval_days", "").strip(),
        }
        existing = {
            identity_key(r[0])
            for r in conn.execute("SELECT item_id FROM equipment_items")
        }
        errors, cleaned = _validate_item(
            merged, existing, own_key=identity_key(item["item_id"])
        )
        if not reason:
            errors.append("A written correction reason is required.")
        if errors:
            return self._refuse(errors)
        conn.execute(
            "UPDATE equipment_items SET site=?, basis=?, interval_days=? WHERE id=?",
            (cleaned["site"], cleaned["basis"], cleaned["interval_days"], item["id"]),
        )
        store.audit(
            conn,
            "equipment",
            item["item_id"],
            "corrected",
            f"{cleaned['basis']} {cleaned['interval_days']} at "
            f"{cleaned['site']} — {reason}",
        )
        return self.redirect("/equipment")

    def equipment_retire(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        return self._equipment_retire_restore(conn, f, pk, retire=True)

    def equipment_restore(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        return self._equipment_retire_restore(conn, f, pk, retire=False)

    def _equipment_retire_restore(
        self, conn: Connection, f: Fields, pk: str, retire: bool
    ) -> Response:
        item = self._item(conn, pk)
        reason = f.get("reason", "").strip()
        errors: list[str] = []
        if item is None:
            errors.append("Equipment item not found.")
        elif retire and item["retired_reason"]:
            errors.append(f"{item['item_id']} is already retired.")
        elif not retire and not item["retired_reason"]:
            errors.append(f"{item['item_id']} is not retired.")
        if not reason:
            errors.append("A written reason is required.")
        if errors:
            return self._refuse(errors)
        assert item is not None
        conn.execute(
            "UPDATE equipment_items SET retired_reason=? WHERE id=?",
            (reason if retire else "", item["id"]),
        )
        store.audit(
            conn,
            "equipment",
            item["item_id"],
            "retired" if retire else "restored",
            reason,
        )
        return self.redirect("/equipment")
