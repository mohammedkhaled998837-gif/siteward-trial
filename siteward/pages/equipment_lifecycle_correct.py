"""Equipment assignment/return corrections, split from
equipment_lifecycle.py by job; EquipmentLifecycleMixin
inherits this."""

from datetime import date

from .. import store
from ..importing_common import canonical_id, identity_key
from .common import Connection, Fields, Files, Response, Row
from .equipment_common import EquipmentBaseMixin, _parse_date


def latest_returned_assignment(conn: Connection, item_pk: int) -> Row | None:
    row: Row | None = conn.execute(
        "SELECT * FROM equipment_assignments WHERE item_id=? "
        "AND returned_date<>'' ORDER BY id DESC LIMIT 1",
        (item_pk,),
    ).fetchone()
    return row


class EquipmentLifecycleCorrectMixin(EquipmentBaseMixin):
    # EquipmentLifecycleMixin provides this; declared for the checker.
    def _assignment_rule_errors(
        self,
        conn: Connection,
        item: Row | None,
        worker: Row | None,
        when: date | None,
        when_text: str,
        exclude_id: object = None,
    ) -> list[str]:
        raise NotImplementedError

    def equipment_correct_assignment(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        """Correct a mistyped holder or date on the open assignment.

        One shared door for the Equipment and Ladder screens (the
        same record): custody names the worker who really holds the
        item, instead of a fake return plus a fresh assignment
        falsifying the history. An absent field keeps the recorded
        value; a sent blank is refused by name.
        """
        item = self._item(conn, pk)
        errors: list[str] = []
        assignment = self._open_assignment(conn, item["id"]) if item else None
        if item is None:
            errors.append("Equipment item not found.")
        elif assignment is None:
            errors.append(
                f"{item['item_id']} has no open assignment to correct; nothing changed."
            )
        employee_id = (
            canonical_id(f.get("employee_id", ""))
            if "employee_id" in f
            else str(assignment["employee_id"])
            if assignment
            else ""
        )
        when_text = (
            f.get("assigned_date", "").strip()
            if "assigned_date" in f
            else str(assignment["assigned_date"])
            if assignment
            else ""
        )
        when = _parse_date(when_text)
        reason = f.get("reason", "").strip()
        worker: Row | None = None
        if employee_id:
            for candidate in conn.execute("SELECT * FROM workers").fetchall():
                if identity_key(candidate["employee_id"]) == identity_key(employee_id):
                    worker = candidate
                    break
        if not employee_id:
            errors.append(
                "employee_id is empty; enter who holds the item — it "
                "is never filled in for you, nothing changed."
            )
        elif worker is None:
            errors.append(
                f"employee_id {employee_id} is not on the roster; import or "
                "register the worker first, nothing changed."
            )
        if not when_text:
            errors.append(
                "assigned_date is empty; enter it — it is never filled "
                "in for you, nothing changed."
            )
        elif when is None:
            errors.append(f"assigned_date '{when_text}' is not a YYYY-MM-DD date.")
        future = self.future_event_date_error(when_text, "assigned_date")
        if future:
            errors.append(future)
        if not reason:
            errors.append("A written correction reason is required.")
        identical = (
            assignment is not None
            and worker is not None
            and when is not None
            and identity_key(str(worker["employee_id"]))
            == identity_key(str(assignment["employee_id"]))
            and when.isoformat() == str(assignment["assigned_date"])
        )
        if identical:
            assert assignment is not None
            errors.append(
                f"{item['item_id'] if item else ''} already stands "
                f"assigned to {assignment['employee_id']} from "
                f"{assignment['assigned_date']}; nothing changed."
            )
        elif assignment is not None:
            errors += self._assignment_rule_errors(
                conn, item, worker, when, when_text, exclude_id=assignment["id"]
            )
        if errors:
            return self._refuse(errors)
        assert item is not None and assignment is not None
        assert worker is not None and when is not None
        changes = []
        if identity_key(str(worker["employee_id"])) != identity_key(
            str(assignment["employee_id"])
        ):
            changes.append(
                f"employee_id {assignment['employee_id']} -> {worker['employee_id']}"
            )
        if when.isoformat() != str(assignment["assigned_date"]):
            changes.append(
                f"assigned_date {assignment['assigned_date']} -> {when.isoformat()}"
            )
        note = "; ".join(changes) + f": {reason}"
        conn.execute(
            "UPDATE equipment_assignments SET employee_id=?, "
            "assigned_date=? WHERE id=?",
            (worker["employee_id"], when.isoformat(), assignment["id"]),
        )
        store.audit(
            conn,
            "equipment",
            item["item_id"],
            "assignment corrected",
            note,
            on=self.today_fn(),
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
        if item is not None and when is not None and not future:
            # Same site-life rule as assigning the item: custody
            # cannot end at the item's site on a date outside that
            # site's life, as closing the site before a standing
            # return already refuses. Returning after a company
            # engagement ends still records; only site life binds.
            problem = self._equipment_life_error(
                conn, str(item["site"]), when.isoformat(), "equipment return"
            )
            if problem:
                errors.append(problem)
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
            on=self.today_fn(),
        )
        return self.redirect("/equipment")

    def equipment_correct_return(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        """Correct a mistyped return date or note on the last return.

        One shared door for the Equipment and Ladder screens (the
        same record): a return typed late keeps the item in the
        first holder's custody on paper and blocks the next real
        assignment, so the correction stands under the return rules
        plus custody overlap against every other assignment. An
        absent field keeps the recorded value; a sent blank is
        refused by name.
        """
        item = self._item(conn, pk)
        errors: list[str] = []
        assignment = latest_returned_assignment(conn, item["id"]) if item else None
        if item is None:
            errors.append("Equipment item not found.")
        elif assignment is None:
            errors.append(
                f"{item['item_id']} has no returned assignment to correct; "
                "nothing changed."
            )
        when_text = (
            f.get("returned_date", "").strip()
            if "returned_date" in f
            else str(assignment["returned_date"])
            if assignment
            else ""
        )
        note = (
            f.get("note", "").strip()
            if "note" in f
            else str(assignment["return_note"])
            if assignment
            else ""
        )
        when = _parse_date(when_text)
        reason = f.get("reason", "").strip()
        if not when_text:
            errors.append(
                "returned_date is empty; enter it — it is never filled "
                "in for you, nothing changed."
            )
        elif when is None:
            errors.append(f"returned_date '{when_text}' is not a YYYY-MM-DD date.")
        if "note" in f and not note and assignment and assignment["return_note"]:
            errors.append(
                "note is empty; a blank note would erase the recorded "
                "return note, nothing changed."
            )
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
                f"{assignment['assigned_date']}; nothing changed."
            )
        if not reason:
            errors.append("A written correction reason is required.")
        identical = (
            assignment is not None
            and when is not None
            and when.isoformat() == str(assignment["returned_date"])
            and note == str(assignment["return_note"])
        )
        if identical:
            assert assignment is not None
            errors.append(
                f"{item['item_id'] if item else ''} already stands "
                f"returned on {assignment['returned_date']} with that "
                "note; nothing changed."
            )
        elif item is not None and assignment is not None and when is not None:
            if not future:
                problem = self._equipment_life_error(
                    conn, str(item["site"]), when.isoformat(), "equipment return"
                )
                if problem:
                    errors.append(problem)
            # Custody is [assigned_date, returned_date): the corrected
            # interval must not overlap any other standing custody,
            # or one item would have two holders on the same dates.
            standing = conn.execute(
                "SELECT * FROM equipment_assignments WHERE item_id=? "
                "AND id<>? AND assigned_date<? "
                "AND (returned_date='' OR returned_date>?) "
                "ORDER BY assigned_date, id LIMIT 1",
                (
                    item["id"],
                    assignment["id"],
                    when.isoformat(),
                    assignment["assigned_date"],
                ),
            ).fetchone()
            if standing is not None:
                until = (
                    f"until {standing['returned_date']}"
                    if standing["returned_date"]
                    else "and not returned"
                )
                errors.append(
                    f"returned_date {when.isoformat()} would overlap "
                    f"{item['item_id']} assigned to "
                    f"{standing['employee_id']} from "
                    f"{standing['assigned_date']} {until}; one item "
                    "has one holder at a time — check the returned "
                    "date. Nothing changed."
                )
        if errors:
            return self._refuse(errors)
        assert item is not None and assignment is not None and when is not None
        changes = []
        if when.isoformat() != str(assignment["returned_date"]):
            changes.append(
                f"returned_date {assignment['returned_date']} -> {when.isoformat()}"
            )
        if note != str(assignment["return_note"]):
            changes.append(f"note {assignment['return_note']} -> {note}")
        conn.execute(
            "UPDATE equipment_assignments SET returned_date=?, return_note=? "
            "WHERE id=?",
            (when.isoformat(), note, assignment["id"]),
        )
        store.audit(
            conn,
            "equipment",
            item["item_id"],
            "return corrected",
            "; ".join(changes) + f": {reason}",
            on=self.today_fn(),
        )
        return self.redirect("/equipment")
