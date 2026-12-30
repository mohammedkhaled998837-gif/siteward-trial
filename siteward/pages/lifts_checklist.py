"""Pre-lift checklist for a crane lift plan.

29 CFR 1926 Subpart CC governs the lift itself: 1926.1417(c)(1)
keeps the load chart in the cab, 1926.1417(o)(1) forbids
operating in excess of the rated capacity and 1926.1417(o)(3)
requires the load weight to be verified; 1926.1412(d) requires
a pre-shift inspection by a competent person
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1417).
No paragraph hands the site a fixed checklist, so the manager
writes each item for the plan and nothing is preselected. An
item is pending until a named person marks it done on a date,
or not applicable with a reason. While any live item is
pending the plan is neither approved nor recorded complete —
the gate is checked again at completion, so an item added
after approval still blocks the final step.
"""

import csv
import io
from decimal import Decimal, localcontext
from typing import cast

from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell


def checklist_pending(conn: Connection, plan_pk: int) -> int:
    row = conn.execute(
        "SELECT COUNT(*) FROM lift_checklist_items "
        "WHERE plan_pk=? AND withdrawn=0 AND status='pending'",
        (plan_pk,),
    ).fetchone()
    return int(row[0])


def pending_gate_error(pending: int) -> str:
    if pending == 1:
        return (
            "1 checklist item is still pending; mark it done or "
            "not applicable, or withdraw it with a reason, first."
        )
    return (
        f"{pending} checklist items are still pending; mark each "
        "done or not applicable, or withdraw it with a reason, first."
    )


class LiftChecklistMixin(PageMixin):
    # LiftsMixin / LiftsActionsMixin provide these.
    def _lift_refusal(self, plan: Row, errors: list[str]) -> Response:
        raise NotImplementedError

    def _lift_event_errors(self, f: Fields, date_field: str) -> list[str]:
        raise NotImplementedError

    def _checklist_items(self, conn: Connection, plan_pk: int) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT * FROM lift_checklist_items WHERE plan_pk=? ORDER BY id",
                (plan_pk,),
            ).fetchall(),
        )

    def _lift_checklist_html(self, conn: Connection, plan: Row) -> str:
        items = self._checklist_items(conn, int(plan["id"]))
        live = [i for i in items if not i["withdrawn"]]
        done = [i for i in live if i["status"] == "done"]
        na = [i for i in live if i["status"] == "not_applicable"]
        pending = [i for i in live if i["status"] == "pending"]
        applicable = len(done) + len(pending)
        if applicable:
            with localcontext() as ctx:
                ctx.prec = 50
                percent = (Decimal(len(done)) * 100 / applicable).quantize(
                    Decimal("0.01")
                )
            percent_text = f"{percent:.2f}%"
        else:
            percent_text = "undefined"
        rows = ""
        for i in items:
            status = "withdrawn" if i["withdrawn"] else str(i["status"])
            status = status.replace("_", " ")
            detail = ""
            if i["status"] == "done" and not i["withdrawn"]:
                detail = f"{esc(i['checked_by'])}, {esc(i['checked_date'])}"
            elif i["status"] == "not_applicable" and not i["withdrawn"]:
                detail = (
                    f"{esc(i['na_reason'])} ({esc(i['checked_by'])}, "
                    f"{esc(i['checked_date'])})"
                )
            elif i["withdrawn"]:
                detail = esc(i["withdraw_reason"])
            rows += (
                f"<tr><td>{esc(i['item_id'])}</td><td>{esc(i['label'])}"
                + (f"<br>{esc(i['correction_note'])}" if i["correction_note"] else "")
                + f"</td><td>{status}</td><td>{detail}</td>"
                f"<td>{self._checklist_forms(plan, i)}</td></tr>"
            )
        return (
            "<h2>Pre-lift checklist</h2>"
            "<p>Write the checks this lift needs; no item is "
            "preselected. While an item is pending the plan is "
            "neither approved nor recorded complete.</p>"
            f"<div class='card'>Checklist items: {len(live)} · "
            f"done: {len(done)} · not applicable: {len(na)} · "
            f"pending: {len(pending)} · "
            f"done of applicable: {percent_text}</div>"
            "<p><a href='/lifts-checklist.csv'>Export checklist CSV</a></p>"
            "<form method='post' class='card'><h3>Add checklist item</h3>"
            "<input type='hidden' name='form' value='checklist_add'>"
            "<label>Item ID</label><input name='item_id'>"
            "<label>Check</label><input name='label'>"
            "<button>Add item</button></form>"
            "<table><tr><th>Item</th><th>Check</th><th>Status</th>"
            "<th>By / reason</th><th>Act</th></tr>" + rows + "</table>"
        )

    @staticmethod
    def _checklist_forms(plan: Row, item: Row) -> str:
        pk = item["id"]
        forms = ""
        if item["withdrawn"]:
            forms += (
                "<form method='post'>"
                "<input type='hidden' name='form' value='checklist_restore'>"
                f"<input type='hidden' name='item_pk' value='{pk}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Restore item</button></form>"
            )
            return forms
        if item["status"] == "pending":
            forms += (
                "<form method='post'>"
                "<input type='hidden' name='form' value='checklist_check'>"
                f"<input type='hidden' name='item_pk' value='{pk}'>"
                "<label>Checked by</label><input name='checked_by'>"
                "<label>Checked date (YYYY-MM-DD)</label>"
                "<input name='checked_date'>"
                "<button>Mark done</button></form>"
                "<form method='post'>"
                "<input type='hidden' name='form' value='checklist_na'>"
                f"<input type='hidden' name='item_pk' value='{pk}'>"
                "<label>Why not applicable</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Not applicable</button></form>"
            )
        else:
            forms += (
                "<form method='post'>"
                "<input type='hidden' name='form' value='checklist_reopen'>"
                f"<input type='hidden' name='item_pk' value='{pk}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Reopen item</button></form>"
            )
        forms += (
            "<form method='post'>"
            "<input type='hidden' name='form' value='checklist_correct'>"
            f"<input type='hidden' name='item_pk' value='{pk}'>"
            "<label>Check</label>"
            f"<input name='label' value='{esc(item['label'])}'>"
            "<label>Reason</label><input name='reason'>"
            "<label>Actor</label><input name='actor'>"
            "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
            "<button>Correct item</button></form>"
            "<form method='post'>"
            "<input type='hidden' name='form' value='checklist_withdraw'>"
            f"<input type='hidden' name='item_pk' value='{pk}'>"
            "<label>Reason</label><input name='reason'>"
            "<label>Actor</label><input name='actor'>"
            "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
            "<button>Withdraw item</button></form>"
        )
        return forms

    def _checklist_action(
        self, conn: Connection, plan: Row, f: Fields, status: str
    ) -> Response:
        form = f.get("form", "")
        if status in ("withdrawn", "completed"):
            return self._lift_refusal(
                plan,
                [
                    f"Plan {plan['plan_id']} is {status}; its checklist "
                    "is read-only until the plan is restored."
                    if status == "withdrawn"
                    else f"Plan {plan['plan_id']} is completed; its "
                    "checklist no longer changes."
                ],
            )
        if form == "checklist_add":
            return self._checklist_add(conn, plan, f)
        item = self._checklist_item(conn, plan, f)
        if item is None:
            return self._lift_refusal(
                plan, [f"item_pk '{f.get('item_pk', '')}' is not an item of this plan."]
            )
        if form == "checklist_restore":
            return self._checklist_restore(conn, plan, item, f)
        if item["withdrawn"]:
            return self._lift_refusal(
                plan,
                [f"Item {item['item_id']} is withdrawn; restore it first."],
            )
        if form == "checklist_check":
            return self._checklist_check(conn, plan, item, f)
        if form == "checklist_na":
            return self._checklist_na(conn, plan, item, f)
        if form == "checklist_reopen":
            return self._checklist_reopen(conn, plan, item, f)
        if form == "checklist_correct":
            return self._checklist_correct(conn, plan, item, f)
        if form == "checklist_withdraw":
            return self._checklist_withdraw(conn, plan, item, f)
        return self._lift_refusal(plan, [f"Unknown form '{form}'."])

    def _checklist_item(self, conn: Connection, plan: Row, f: Fields) -> Row | None:
        raw = f.get("item_pk", "").strip()
        if not raw.isdigit():
            return None
        return cast(
            Row | None,
            conn.execute(
                "SELECT * FROM lift_checklist_items WHERE id=? AND plan_pk=?",
                (raw, plan["id"]),
            ).fetchone(),
        )

    def _checklist_add(self, conn: Connection, plan: Row, f: Fields) -> Response:
        item_id = f.get("item_id", "").strip()
        label = f.get("label", "").strip()
        errors = []
        if not item_id:
            errors.append("item_id is empty; enter it — it is never filled in for you.")
        if not label:
            errors.append(
                "label is empty; write the check — it is never filled in for you."
            )
        if item_id:
            existing = conn.execute(
                "SELECT item_id FROM lift_checklist_items WHERE plan_pk=? "
                "AND withdrawn=0 AND lower(item_id)=lower(?)",
                (plan["id"], item_id),
            ).fetchone()
            if existing is not None:
                errors.append(
                    f"Item ID '{existing['item_id']}' is already recorded "
                    "on this plan; the same item is not recorded twice."
                )
        if errors:
            return self._lift_refusal(plan, errors)
        conn.execute(
            "INSERT INTO lift_checklist_items(plan_pk, item_id, label) VALUES(?,?,?)",
            (plan["id"], item_id, label),
        )
        return self.redirect(f"/lifts/{plan['id']}")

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
        if errors:
            return self._lift_refusal(plan, errors)
        note = (
            f"label {item['label']} -> {label} on "
            f"{f.get('event_date', '').strip()} by "
            f"{f.get('actor', '').strip()}: {f.get('reason', '').strip()}"
        )
        if item["correction_note"]:
            note = item["correction_note"] + "; " + note
        conn.execute(
            "UPDATE lift_checklist_items SET label=?, correction_note=? WHERE id=?",
            (label, note, item["id"]),
        )
        return self.redirect(f"/lifts/{plan['id']}")

    def _checklist_withdraw(
        self, conn: Connection, plan: Row, item: Row, f: Fields
    ) -> Response:
        errors = self._lift_event_errors(f, "event_date")
        if errors:
            return self._lift_refusal(plan, errors)
        conn.execute(
            "UPDATE lift_checklist_items SET withdrawn=1, withdraw_reason=? WHERE id=?",
            (
                (
                    f"{f.get('reason', '').strip()} "
                    f"({f.get('actor', '').strip()}, "
                    f"{f.get('event_date', '').strip()})"
                ),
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
        existing = conn.execute(
            "SELECT item_id FROM lift_checklist_items WHERE plan_pk=? "
            "AND withdrawn=0 AND lower(item_id)=lower(?)",
            (plan["id"], item["item_id"]),
        ).fetchone()
        if existing is not None:
            errors.append(
                f"Item ID '{existing['item_id']}' is already recorded live "
                "on this plan; the withdrawn item is not restored over it."
            )
        if errors:
            return self._lift_refusal(plan, errors)
        conn.execute(
            "UPDATE lift_checklist_items SET withdrawn=0, withdraw_reason='' "
            "WHERE id=?",
            (item["id"],),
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
                ]
            )
        return self.download("lifts-checklist.csv", out.getvalue())
