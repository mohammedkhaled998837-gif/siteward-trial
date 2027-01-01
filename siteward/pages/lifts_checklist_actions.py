"""Pre-lift checklist decisions, withdraw/restore and CSV.

Split from lifts_checklist.py by job (direction-2340); moved
verbatim, LiftChecklistMixin inherits this.
"""

import csv
import io
from typing import TYPE_CHECKING

from .common import Connection, Fields, Files, PageMixin, Response, Row
from .drills_actions import csv_cell


class LiftChecklistActionsMixin(PageMixin):
    if TYPE_CHECKING:

        def _lift_refusal(self, plan: Row, errors: list[str]) -> Response: ...

        def _lift_event_errors(self, f: Fields, date_field: str) -> list[str]: ...

        def _checklist_decision_life_error(
            self, conn: Connection, plan: Row, day: str
        ) -> str: ...

        def _checklist_item(
            self, conn: Connection, plan: Row, f: Fields
        ) -> Row | None: ...

        def _live_checklist_clash(
            self,
            conn: Connection,
            plan: Row,
            item_id: str,
            label: str,
            exclude_pk: object = None,
        ) -> list[str]: ...

    def _checklist_check(
        self, conn: Connection, plan: Row, item: Row, f: Fields
    ) -> Response:
        if item["status"] != "pending":
            return self._lift_refusal(
                plan,
                [
                    (
                        f"Item {item['item_id']} is already "
                        f"{str(item['status']).replace('_', ' ')}; reopen it first."
                    )
                ],
            )
        checked_by = f.get("checked_by", "").strip()
        checked_date = f.get("checked_date", "").strip()
        errors = []
        if not checked_by:
            errors.append("checked_by is empty; name who did the check.")
        if not checked_date:
            errors.append("checked_date is empty; enter it.")
        elif not self.valid_date(checked_date):
            errors.append(
                f"checked_date '{checked_date}' is not a valid YYYY-MM-DD date."
            )
        else:
            future = self.future_event_date_error(checked_date, "checked_date")
            if future:
                errors.append(future)
            problem = self._checklist_decision_life_error(conn, plan, checked_date)
            if problem:
                errors.append(problem)
        if errors:
            return self._lift_refusal(plan, errors)
        conn.execute(
            "UPDATE lift_checklist_items SET status='done', checked_by=?, "
            "checked_date=?, na_reason='' WHERE id=?",
            (checked_by, checked_date, item["id"]),
        )
        return self.redirect(f"/lifts/{plan['id']}")

    def _checklist_na(
        self, conn: Connection, plan: Row, item: Row, f: Fields
    ) -> Response:
        if item["status"] != "pending":
            return self._lift_refusal(
                plan,
                [
                    (
                        f"Item {item['item_id']} is already "
                        f"{str(item['status']).replace('_', ' ')}; reopen it first."
                    )
                ],
            )
        errors = self._lift_event_errors(f, "event_date")
        problem = self._checklist_decision_life_error(
            conn, plan, f.get("event_date", "").strip()
        )
        if problem:
            errors.append(problem)
        if errors:
            return self._lift_refusal(plan, errors)
        conn.execute(
            "UPDATE lift_checklist_items SET status='not_applicable', "
            "checked_by=?, checked_date=?, na_reason=? WHERE id=?",
            (
                f.get("actor", "").strip(),
                f.get("event_date", "").strip(),
                f.get("reason", "").strip(),
                item["id"],
            ),
        )
        return self.redirect(f"/lifts/{plan['id']}")

    def _checklist_reopen(
        self, conn: Connection, plan: Row, item: Row, f: Fields
    ) -> Response:
        if item["status"] == "pending":
            return self._lift_refusal(
                plan, [f"Item {item['item_id']} is already pending."]
            )
        errors = self._lift_event_errors(f, "event_date")
        # Reopening puts the item back pending at the plan's site
        # on the entered day, and deciding it again dated after
        # the site closed is already refused, so the reopening
        # day binds to the site's life like a decision day; the
        # closure day itself stands.
        problem = self._checklist_decision_life_error(
            conn, plan, f.get("event_date", "").strip()
        )
        if problem:
            errors.append(problem)
        if errors:
            return self._lift_refusal(plan, errors)
        note = (
            f"reopened from {item['status']} on "
            f"{f.get('event_date', '').strip()} by "
            f"{f.get('actor', '').strip()}: {f.get('reason', '').strip()}"
        )
        if item["correction_note"]:
            note = item["correction_note"] + "; " + note
        conn.execute(
            "UPDATE lift_checklist_items SET status='pending', checked_by='', "
            "checked_date='', na_reason='', correction_note=? WHERE id=?",
            (note, item["id"]),
        )
        return self.redirect(f"/lifts/{plan['id']}")

    def _checklist_correct(
        self, conn: Connection, plan: Row, item: Row, f: Fields
    ) -> Response:
        label = f.get("label", "").strip()
        errors = self._lift_event_errors(f, "event_date")
        if not label:
            errors.append("label is empty; write the check.")
        elif label == item["label"]:
            errors.append(f"label is already '{label}'; nothing was stored.")
        errors += self._live_checklist_clash(conn, plan, "", label, item["id"])
        if errors:
            return self._lift_refusal(plan, errors)
        note = (
            f"label {item['label']} -> {label} on "
            f"{f.get('event_date', '').strip()} by "
            f"{f.get('actor', '').strip()}: {f.get('reason', '').strip()}"
        )
        if item["status"] != "pending":
            # The done / not-applicable decision was made for the
            # old check. A changed check is pending again until a
            # named person decides the new wording.
            note += f"; reopened from {item['status']} because the check changed"
        if item["correction_note"]:
            note = item["correction_note"] + "; " + note
        conn.execute(
            "UPDATE lift_checklist_items SET label=?, status='pending', "
            "checked_by='', checked_date='', na_reason='', correction_note=? "
            "WHERE id=?",
            (label, note, item["id"]),
        )
        return self.redirect(f"/lifts/{plan['id']}")

    def _checklist_withdraw(
        self, conn: Connection, plan: Row, item: Row, f: Fields
    ) -> Response:
        errors = self._lift_event_errors(f, "event_date")
        if errors:
            return self._lift_refusal(plan, errors)
        entry = (
            f"withdrawn: {f.get('reason', '').strip()} "
            f"({f.get('actor', '').strip()}, "
            f"{f.get('event_date', '').strip()})"
        )
        note = entry
        if item["correction_note"]:
            note = item["correction_note"] + "; " + entry
        conn.execute(
            "UPDATE lift_checklist_items SET withdrawn=1, withdraw_reason=?, "
            "correction_note=? WHERE id=?",
            (
                (
                    f"{f.get('reason', '').strip()} "
                    f"({f.get('actor', '').strip()}, "
                    f"{f.get('event_date', '').strip()})"
                ),
                note,
                item["id"],
            ),
        )
        return self.redirect(f"/lifts/{plan['id']}")

    def _checklist_restore(
        self, conn: Connection, plan: Row, item: Row, f: Fields
    ) -> Response:
        if not item["withdrawn"]:
            return self._lift_refusal(
                plan, [f"Item {item['item_id']} is not withdrawn."]
            )
        errors = self._lift_event_errors(f, "event_date")
        errors += self._live_checklist_clash(
            conn, plan, str(item["item_id"]), str(item["label"]), item["id"]
        )
        # Restoring a decided item brings its decision date back
        # live at the plan's site, so the same site-life rule as
        # deciding it applies: a check dated after the site
        # closed (withdrawn before closure, so closure was not
        # blocked) stays withdrawn. A pending item carries no
        # decision date and restores as before.
        problem = self._checklist_decision_life_error(
            conn, plan, str(item["checked_date"] or "")
        )
        if problem:
            errors.append(problem)
        if errors:
            return self._lift_refusal(plan, errors)
        entry = (
            f"restored: {f.get('reason', '').strip()} "
            f"({f.get('actor', '').strip()}, "
            f"{f.get('event_date', '').strip()})"
        )
        note = item["correction_note"] or ""
        # Rows withdrawn before this history was kept name the
        # withdrawal only in withdraw_reason; carry it forward
        # so restoring never erases why the item was withdrawn.
        if item["withdraw_reason"] and item["withdraw_reason"] not in note:
            prior = f"withdrawn: {item['withdraw_reason']}"
            note = note + "; " + prior if note else prior
        note = note + "; " + entry if note else entry
        conn.execute(
            "UPDATE lift_checklist_items SET withdrawn=0, withdraw_reason='', "
            "correction_note=? WHERE id=?",
            (note, item["id"]),
        )
        return self.redirect(f"/lifts/{plan['id']}")

    def lifts_checklist_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "plan_id",
                "site",
                "item_id",
                "check",
                "status",
                "checked_by",
                "checked_date",
                "not_applicable_reason",
                "correction_note",
                "withdraw_reason",
            ]
        )
        rows = conn.execute(
            "SELECT p.plan_id, s.name AS site_name, i.* "
            "FROM lift_checklist_items i "
            "JOIN lift_plans p ON p.id=i.plan_pk "
            "LEFT JOIN sites s ON s.id=p.site_id "
            "ORDER BY p.planned_date, p.id, i.id"
        ).fetchall()
        for i in rows:
            status = "withdrawn" if i["withdrawn"] else str(i["status"])
            writer.writerow(
                [
                    csv_cell(i["plan_id"]),
                    csv_cell(i["site_name"]),
                    csv_cell(i["item_id"]),
                    csv_cell(i["label"]),
                    status,
                    csv_cell(i["checked_by"]),
                    csv_cell(i["checked_date"]),
                    csv_cell(i["na_reason"]),
                    csv_cell(i["correction_note"]),
                    csv_cell(i["withdraw_reason"]),
                ]
            )
        return self.download("lifts-checklist.csv", out.getvalue())
