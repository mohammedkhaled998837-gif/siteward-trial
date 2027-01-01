"""Equipment inspection register: harnesses, ladders, other kit.

One record per item.  The inspection basis is chosen per item by
the safety manager: "before each use" (29 CFR 1926.502(d)(21) for
personal fall arrest systems) or "every N days" with N entered by
the manager, because the ladder rule (1926.1053(b)(15)) and the
general equipment rule (1926.20(b)(2)) require periodic / frequent
and regular inspection without naming a number.  The program
invents no interval and preselects no pass/fail.  A failed item is
out of service (1926.502(d)(21), 1926.1053(b)(16)): assignment to
a worker is refused by name while the item is failed, overdue, or
never inspected, and an open assignment on an item that stops
being cleared is flagged for recall.
"""

from .. import store
from ..importing_common import identity_key
from .common import Connection, Fields, Files, Response, esc
from .equipment_common import BASES as BASES
from .equipment_common import IMPORT_COLUMNS as IMPORT_COLUMNS
from .equipment_common import _parse_date as _parse_date
from .equipment_common import _validate_item as _validate_item
from .equipment_common import equipment_site as equipment_site
from .equipment_common import equipment_state as equipment_state
from .equipment_import import EquipmentImportMixin
from .equipment_inspections import EquipmentInspectionsMixin
from .equipment_lifecycle import EquipmentLifecycleMixin, correct_return_form


class EquipmentMixin(
    EquipmentImportMixin, EquipmentInspectionsMixin, EquipmentLifecycleMixin
):
    # -- register page --------------------------------------------------
    def equipment(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            return self._equipment_create(conn, f)
        today = self.today_fn()
        items = conn.execute(
            "SELECT * FROM equipment_items ORDER BY item_id"
        ).fetchall()
        counts = {"cleared": 0, "failed": 0, "due": 0, "retired": 0}
        rows_html = ""
        for item in items:
            latest = self._latest_inspection(conn, item["id"])
            label, next_due, cleared = equipment_state(item, latest, today)
            if item["retired_reason"]:
                counts["retired"] += 1
            elif cleared:
                counts["cleared"] += 1
            elif latest is not None and latest["result"] == "fail":
                counts["failed"] += 1
            else:
                counts["due"] += 1
            assignment = self._open_assignment(conn, item["id"])
            assign_html = ""
            if assignment is not None:
                assign_html = (
                    f"assigned to {esc(assignment['employee_id'])} "
                    f"since {esc(assignment['assigned_date'])}"
                )
                if not cleared:
                    assign_html += (
                        " <b class='overdue'>recall: assigned but not "
                        "cleared — return it now</b>"
                    )
                assign_html += (
                    f"<form method='post' action='/equipment/{item['id']}/return'>"
                    "<input name='returned_date' placeholder='returned YYYY-MM-DD'>"
                    "<input name='note' placeholder='return note'>"
                    "<button>Return</button></form>"
                    f"<form method='post' "
                    f"action='/equipment/{item['id']}/correct-assignment'>"
                    f"<input name='employee_id' "
                    f"value='{esc(assignment['employee_id'])}' "
                    "placeholder='correct employee ID'>"
                    f"<input name='assigned_date' "
                    f"value='{esc(assignment['assigned_date'])}' "
                    "placeholder='assigned YYYY-MM-DD'>"
                    "<input name='reason' placeholder='correction reason'>"
                    "<button>Correct assignment</button></form>"
                )
            elif not item["retired_reason"]:
                assign_html = (
                    f"<form method='post' action='/equipment/{item['id']}/assign'>"
                    "<input name='employee_id' placeholder='employee ID'>"
                    "<input name='assigned_date' placeholder='assigned YYYY-MM-DD'>"
                    "<button>Assign</button></form>"
                )
            assign_html += correct_return_form(conn, item)
            history = conn.execute(
                "SELECT * FROM equipment_inspections WHERE item_id=? "
                "ORDER BY inspection_date, id",
                (item["id"],),
            ).fetchall()
            history_html = "".join(
                f"<div>{esc(h['inspection_date'])} {esc(h['result'])} by "
                f"{esc(h['inspector'])}"
                + (f" — {esc(h['notes'])}" if h["notes"] else "")
                + (
                    f" <i>corrected: {esc(h['correction_note'])}</i>"
                    if h["correction_note"]
                    else ""
                )
                + (
                    f" <i>void: {esc(h['void_reason'])}</i>"
                    f"<form method='post' action='/equipment/inspection/"
                    f"{h['id']}/restore'><input name='reason' "
                    "placeholder='restore reason'>"
                    "<button>Restore inspection</button></form>"
                    if h["void_reason"]
                    else f"<form method='post' action='/equipment/inspection/"
                    f"{h['id']}/correct-inspector'>"
                    "<input name='inspector' "
                    "placeholder='correct inspector name'>"
                    f"<input name='inspection_date' "
                    f"value='{esc(h['inspection_date'])}' "
                    "placeholder='inspection YYYY-MM-DD'>"
                    "<select name='result' required>"
                    "<option value=''>— result —</option>"
                    f"<option value='pass'"
                    f"{' selected' if h['result'] == 'pass' else ''}>pass</option>"
                    f"<option value='fail'"
                    f"{' selected' if h['result'] == 'fail' else ''}>"
                    "fail — out of service</option></select>"
                    f"<input name='notes' value='{esc(h['notes'])}' "
                    "placeholder='notes / defect found'>"
                    "<input name='reason' placeholder='correction reason'>"
                    "<button>Correct inspection</button></form>"
                    f"<form method='post' action='/equipment/inspection/"
                    f"{h['id']}/void'><input name='reason' "
                    "placeholder='void reason'><button>Void</button></form>"
                )
                + "</div>"
                for h in history
            )
            corrections = conn.execute(
                "SELECT event_date, detail FROM audit_log WHERE "
                "entity='equipment' AND entity_id=? AND event='corrected' "
                "ORDER BY event_date, id",
                (item["item_id"],),
            ).fetchall()
            history_html += "".join(
                f"<div>corrected {esc(c['event_date'])}: {esc(c['detail'])}</div>"
                for c in corrections
            )
            basis_text = (
                "before each use"
                if item["basis"] == "each_use"
                else f"every {esc(item['interval_days'])} days"
            )
            rows_html += (
                f"<tr><td>{esc(item['item_id'])}</td><td>{esc(item['kind'])}"
                f"<br>{esc(item['description'])}</td><td>{esc(item['site'])}</td>"
                f"<td>{basis_text}</td>"
                f"<td>{esc(label)}"
                + (f"<br>next due: {esc(next_due)}" if next_due else "")
                + (
                    f"<br>retired: {esc(item['retired_reason'])}"
                    if item["retired_reason"]
                    else ""
                )
                + f"</td><td>{assign_html}</td>"
                f"<td><form method='post' action='/equipment/{item['id']}/inspect'>"
                "<input name='inspection_date' placeholder='inspected YYYY-MM-DD'>"
                "<input name='inspector' placeholder='inspector (competent person)'>"
                "<select name='result' required><option value=''>— result —</option>"
                "<option value='pass'>pass</option>"
                "<option value='fail'>fail — out of service</option></select>"
                "<input name='notes' placeholder='notes / defect found'>"
                "<button>Record inspection</button></form>"
                + history_html
                + f"<form method='post' action='/equipment/{item['id']}/correct'>"
                f"<input name='kind' value='{esc(item['kind'])}' "
                "placeholder='kind'>"
                f"<input name='description' value='{esc(item['description'])}' "
                "placeholder='description'>"
                "<select name='basis'><option value=''>— basis —</option>"
                f"<option value='each_use'"
                f"{' selected' if item['basis'] == 'each_use' else ''}>"
                "before each use</option>"
                f"<option value='days'"
                f"{' selected' if item['basis'] == 'days' else ''}>"
                "every N days</option></select>"
                f"<input name='interval_days' "
                f"value='{esc(item['interval_days'] or '')}' "
                "placeholder='interval days'>"
                f"<input name='site' value='{esc(item['site'])}' "
                "placeholder='site'>"
                "<input name='reason' placeholder='correction reason'>"
                "<button>Correct item</button></form>"
                + (
                    f"<form method='post' action='/equipment/{item['id']}/restore'>"
                    "<input name='reason' placeholder='restore reason'>"
                    "<button>Restore</button></form>"
                    if item["retired_reason"]
                    else f"<form method='post' action='/equipment/{item['id']}/retire'>"
                    "<input name='reason' placeholder='retire reason'>"
                    "<button>Retire</button></form>"
                )
                + "</td></tr>"
            )
        summary = (
            f"cleared: {counts['cleared']} · failed: {counts['failed']} · "
            f"inspection due: {counts['due']} · retired: {counts['retired']}"
        )
        body = (
            f"<h1>Equipment inspections</h1><p>As of {today.isoformat()}. "
            "Harnesses are inspected before each use (29 CFR "
            "1926.502(d)(21)); ladders periodically by a competent person "
            "(1926.1053(b)(15)) and equipment frequently and regularly "
            "(1926.20(b)(2)) — those rules name no number of days, so the "
            "period is entered per item. A failed item is out of service "
            "and cannot be assigned.</p>"
            f"<div class='card'><b>Register:</b> {summary} · "
            "<a href='/equipment.csv'>Export register CSV</a></div>"
            "<div class='card'><h2>Import equipment CSV</h2>"
            "<p>Columns: item_id,kind,description,site,basis,interval_days "
            "(basis: each_use or days).</p>"
            "<form method='post' action='/equipment/import' "
            "enctype='multipart/form-data'>"
            "<label>Encoding</label><select name='encoding' required>"
            "<option value=''>— choose —</option>"
            "<option value='utf-8'>UTF-8</option>"
            "<option value='windows-1256'>Windows-1256</option></select>"
            "<label>File</label><input type='file' name='file' required>"
            "<button>Import</button></form></div>"
            "<form method='post' class='card'><h2>Register an item</h2>"
            "<label>Item ID</label><input name='item_id'>"
            "<label>Kind (harness, ladder, …)</label><input name='kind'>"
            "<label>Description</label><input name='description'>"
            "<label>Site</label><input name='site'>"
            "<label>Inspection basis</label><select name='basis' required>"
            "<option value=''>— choose —</option>"
            "<option value='each_use'>before each use</option>"
            "<option value='days'>every N days (entered below)</option></select>"
            "<label>Interval days (days basis only)</label>"
            "<input name='interval_days'>"
            "<button>Register item</button></form>"
            "<table><tr><th>Item</th><th>Kind</th><th>Site</th><th>Basis</th>"
            "<th>State</th><th>Assignment</th><th>Inspect / history</th></tr>"
            + rows_html
            + "</table>"
        )
        return self.html("Equipment", body)

    def _equipment_create(self, conn: Connection, f: Fields) -> Response:
        existing = {
            identity_key(r[0])
            for r in conn.execute("SELECT item_id FROM equipment_items")
        }
        errors, cleaned = _validate_item(f, existing)
        if not errors:
            problem = self.lifecycle_error(
                equipment_site(conn, cleaned["site"]),
                self.today_fn().isoformat(),
                "equipment registration",
            )
            if problem:
                errors.append(problem)
        if errors:
            return self._refuse(errors)
        conn.execute(
            "INSERT INTO equipment_items(item_id,kind,description,site,basis,"
            "interval_days) VALUES(?,?,?,?,?,?)",
            (
                cleaned["item_id"],
                cleaned["kind"],
                cleaned["description"],
                cleaned["site"],
                cleaned["basis"],
                cleaned["interval_days"],
            ),
        )
        store.audit(
            conn,
            "equipment",
            cleaned["item_id"],
            "registered",
            cleaned["kind"],
            on=self.today_fn(),
        )
        return self.redirect("/equipment")
