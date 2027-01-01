"""Equipment assignment, correction, retire and restore pages."""

from datetime import date

from .. import store
from ..importing_common import canonical_id, identity_key
from .common import (
    Connection,
    Fields,
    Files,
    Response,
    Row,
    ended_company_worker_error,
    esc,
)
from .equipment_common import (
    _parse_date,
    _validate_item,
    equipment_state,
    ladder_blank_fail_error,
)
from .equipment_lifecycle_correct import EquipmentLifecycleCorrectMixin
from .equipment_lifecycle_correct import (
    latest_returned_assignment as latest_returned_assignment,
)


def correct_return_form(conn: Connection, item: Row) -> str:
    """Prefilled return-correction form, shared by both screens."""
    returned = latest_returned_assignment(conn, item["id"])
    if returned is None:
        return ""
    return (
        f"<div>last returned by {esc(returned['employee_id'])} "
        f"on {esc(returned['returned_date'])}"
        + (f" — {esc(returned['return_note'])}" if returned["return_note"] else "")
        + f"<form method='post' "
        f"action='/equipment/{item['id']}/correct-return'>"
        f"<input name='returned_date' "
        f"value='{esc(returned['returned_date'])}' "
        "placeholder='returned YYYY-MM-DD'>"
        f"<input name='note' value='{esc(returned['return_note'])}' "
        "placeholder='return note'>"
        "<input name='reason' placeholder='correction reason'>"
        "<button>Correct return</button></form></div>"
    )


class EquipmentLifecycleMixin(EquipmentLifecycleCorrectMixin):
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
            for candidate in conn.execute("SELECT * FROM workers").fetchall():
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
        errors += self._assignment_rule_errors(conn, item, worker, when, when_text)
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
            on=self.today_fn(),
        )
        return self.redirect("/equipment")

    def _assignment_rule_errors(
        self,
        conn: Connection,
        item: Row | None,
        worker: Row | None,
        when: date | None,
        when_text: str,
        exclude_id: object = None,
    ) -> list[str]:
        """Hire, company, site-life, custody and cleared refusals.

        Shared by assigning and by correcting a mistyped open
        assignment, so a correction stands under exactly the rules
        the assignment itself had to pass; correcting passes its own
        assignment as exclude_id so it never overlaps itself.
        """
        errors: list[str] = []
        if worker is not None and when is not None:
            # Kit is not handed to a worker before they were hired:
            # a date typed from last month's sheet (or the wrong
            # same-name worker picked) would put custody with
            # someone not yet employed and block the real holder.
            # A blank hire date is unknown, not a refusal; the hire
            # day itself stands.
            hire_date = str(worker["hire_date"] or "")
            if hire_date and when.isoformat() < hire_date:
                errors.append(
                    f"assigned_date {when.isoformat()} is before "
                    f"{worker['full_name']} ({worker['employee_id']}) "
                    f"was hired on {hire_date}; equipment is not "
                    "assigned to a worker before their hire date — "
                    "check the date or the worker. Nothing was "
                    "assigned."
                )
            ended = ended_company_worker_error(
                conn,
                worker,
                when.isoformat(),
                f"an equipment assignment dated {when.isoformat()}",
            )
            if ended:
                errors.append(ended)
        if item is not None and when is not None:
            # Same site-life rule as registering or inspecting the
            # item: kit is not handed out at a site on a date
            # outside that site's life, even while its last pass
            # still clears it.
            problem = self._equipment_life_error(
                conn, str(item["site"]), when.isoformat(), "equipment assignment"
            )
            if problem:
                errors.append(problem)
            # Custody is the interval [assigned_date, returned_date),
            # open-ended while not returned. A new assignment is
            # open-ended too, so it overlaps any standing custody
            # returned after its date (or not returned): a backdated
            # form typed in after the item came back must not put
            # two holders on the same dates. Assigning on the return
            # day itself touches the interval and stands.
            standing = conn.execute(
                "SELECT * FROM equipment_assignments WHERE item_id=? "
                "AND (returned_date='' OR returned_date>?) AND id<>? "
                "ORDER BY assigned_date, id LIMIT 1",
                (
                    item["id"],
                    when.isoformat(),
                    exclude_id if exclude_id is not None else -1,
                ),
            ).fetchone()
            if standing is not None:
                until = (
                    f"until {standing['returned_date']}"
                    if standing["returned_date"]
                    else "and not returned"
                )
                errors.append(
                    f"{item['item_id']} is already assigned to "
                    f"{standing['employee_id']} from "
                    f"{standing['assigned_date']} {until}; one item "
                    "has one holder at a time — check the assigned "
                    "date. Nothing was assigned."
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
        return errors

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
        if item["retired_reason"]:
            return self._refuse(
                [
                    (
                        f"{item['item_id']} is retired "
                        f"({item['retired_reason']}); restore it before "
                        "correcting it, so the retired record stands "
                        "as recorded. Nothing was saved."
                    )
                ]
            )
        reason = f.get("reason", "").strip()
        merged = {
            "item_id": item["item_id"],
            "kind": f["kind"].strip() if "kind" in f else item["kind"],
            "description": (
                f["description"].strip() if "description" in f else item["description"]
            ),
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
        if not errors and identity_key(cleaned["site"]) != identity_key(
            str(item["site"])
        ):
            problem = self._equipment_life_error(
                conn,
                cleaned["site"],
                self.today_fn().isoformat(),
                "equipment move",
            )
            if problem:
                errors.append(problem)
        if "description" in f and not f["description"].strip():
            errors.append(
                "description is required when sent; a blank description "
                "would erase the recorded one, nothing was saved."
            )
        if not errors:
            latest = self._latest_inspection(conn, item["id"])
            if latest is not None:
                problem = ladder_blank_fail_error(
                    cleaned["kind"], latest["result"], latest["notes"]
                )
                if problem:
                    errors.append(
                        f"{item['item_id']} stands failed on "
                        f"{latest['inspection_date']} with no defect "
                        f"named; {problem} Name the defect on that "
                        "inspection first, then correct the kind."
                    )
        if errors:
            return self._refuse(errors)
        changes = []
        for field in ("kind", "description", "site", "basis", "interval_days"):
            if str(item[field]) != str(cleaned[field]):
                changes.append(f"{field} {item[field]} -> {cleaned[field]}")
        if not changes:
            return self._refuse(
                [
                    (
                        f"{item['item_id']} already stands with these values; "
                        "nothing was saved and no correction history was written."
                    )
                ]
            )
        note = "; ".join(changes) + f" — {reason}"
        prior = item["correction_note"] or ""
        conn.execute(
            "UPDATE equipment_items SET kind=?, description=?, site=?, "
            "basis=?, interval_days=?, correction_note=? WHERE id=?",
            (
                cleaned["kind"],
                cleaned["description"],
                cleaned["site"],
                cleaned["basis"],
                cleaned["interval_days"],
                f"{prior}; {note}" if prior else note,
                item["id"],
            ),
        )
        store.audit(
            conn,
            "equipment",
            item["item_id"],
            "corrected",
            f"kind {item['kind']} -> {cleaned['kind']}, description "
            f"{item['description']} -> {cleaned['description']}, "
            f"{cleaned['basis']} {cleaned['interval_days']} at "
            f"{cleaned['site']} — {reason}",
            on=self.today_fn(),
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
        if item is not None and not retire and item["retired_reason"]:
            problem = self._equipment_life_error(
                conn,
                str(item["site"]),
                self.today_fn().isoformat(),
                "equipment restore",
            )
            if problem:
                errors.append(problem)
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
            on=self.today_fn(),
        )
        return self.redirect("/equipment")
