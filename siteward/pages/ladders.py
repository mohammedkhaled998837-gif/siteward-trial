"""Ladder register: the ladders on the equipment register, alone.

Ladders are inspected periodically by a competent person
(29 CFR 1926.1053(b)(15)); the rule names no number of days, so
the period is the manager's, entered per ladder. A defective
ladder is tagged "Do Not Use" and withdrawn until repaired
(1926.1053(b)(16)). This screen reads and writes the same
equipment records as the Equipment page — one record per ladder,
never a second register counting the same ladder twice — and
answers the morning question: which ladders are cleared today,
which are do not use, and which are due an inspection.
"""

import csv
import io
from datetime import date
from decimal import Decimal

from .. import store
from ..importing_common import identity_key
from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell
from .equipment import _parse_date, _validate_item, equipment_state


def _is_ladder(item: Row) -> bool:
    return str(item["kind"]).strip().lower() == "ladder"


class LaddersMixin(PageMixin):
    def _ladder_rows(
        self, conn: Connection
    ) -> list[tuple[Row, Row | None, str, str, bool, Row | None]]:
        today: date = self.today_fn()
        rows: list[tuple[Row, Row | None, str, str, bool, Row | None]] = []
        items = conn.execute(
            "SELECT * FROM equipment_items ORDER BY item_id"
        ).fetchall()
        for item in items:
            if not _is_ladder(item):
                continue
            latest: Row | None = conn.execute(
                "SELECT * FROM equipment_inspections WHERE item_id=? "
                "AND void_reason='' ORDER BY inspection_date DESC, id DESC "
                "LIMIT 1",
                (item["id"],),
            ).fetchone()
            label, next_due, cleared = equipment_state(item, latest, today)
            assignment: Row | None = conn.execute(
                "SELECT * FROM equipment_assignments WHERE item_id=? "
                "AND returned_date='' ORDER BY id DESC LIMIT 1",
                (item["id"],),
            ).fetchone()
            rows.append((item, latest, label, next_due, cleared, assignment))

        def rank(row: tuple[Row, Row | None, str, str, bool, Row | None]) -> int:
            item, latest, _label, _due, cleared, _assign = row
            if item["retired_reason"]:
                return 3
            if latest is not None and latest["result"] == "fail":
                return 0
            return 2 if cleared else 1

        rows.sort(key=lambda r: (rank(r), str(r[0]["item_id"]).lower()))
        return rows

    def _ladder_refuse(self, errors: list[str]) -> Response:
        return self.html(
            "Ladders",
            self.errors_block(errors) + "<p><a href='/ladders'>Ladders</a></p>",
            "400 Bad Request",
        )

    def ladders(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            return self._ladder_create(conn, f)
        today: date = self.today_fn()
        rows = self._ladder_rows(conn)
        counts = {"live": 0, "cleared": 0, "failed": 0, "due": 0, "retired": 0}
        recall = 0
        rows_html = ""
        for item, latest, label, next_due, cleared, assignment in rows:
            if item["retired_reason"]:
                counts["retired"] += 1
            else:
                counts["live"] += 1
                if cleared:
                    counts["cleared"] += 1
                elif latest is not None and latest["result"] == "fail":
                    counts["failed"] += 1
                else:
                    counts["due"] += 1
            assign_html = ""
            if assignment is not None:
                assign_html = (
                    f"assigned to {esc(assignment['employee_id'])} "
                    f"since {esc(assignment['assigned_date'])}"
                )
                if not cleared:
                    recall += 1
                    assign_html += (
                        " <b class='overdue'>recall: assigned but not "
                        "cleared — return it now</b>"
                    )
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
                    f" <i>void: {esc(h['void_reason'])}</i>"
                    f"<form method='post' action='/ladders/inspection/"
                    f"{h['id']}/restore'><input name='reason' "
                    "placeholder='restore reason'>"
                    "<button>Restore inspection</button></form>"
                    if h["void_reason"]
                    else f"<form method='post' action='/ladders/inspection/"
                    f"{h['id']}/void'><input name='reason' "
                    "placeholder='void reason'><button>Void</button></form>"
                )
                + "</div>"
                for h in history
            )
            basis_text = (
                "before each use"
                if item["basis"] == "each_use"
                else f"every {esc(item['interval_days'])} days"
            )
            state_text = label
            if (
                not item["retired_reason"]
                and latest is not None
                and latest["result"] == "fail"
            ):
                state_text = "do not use (failed inspection)"
            rows_html += (
                f"<tr><td>{esc(item['item_id'])}<br>{esc(item['description'])}"
                f"</td><td>{esc(item['site'])}</td><td>{basis_text}</td>"
                f"<td>{esc(state_text)}"
                + (f"<br>next due: {esc(next_due)}" if next_due else "")
                + (
                    f"<br>retired: {esc(item['retired_reason'])}"
                    if item["retired_reason"]
                    else ""
                )
                + f"</td><td>{assign_html}</td>"
                f"<td><form method='post' action='/ladders/{item['id']}/inspect'>"
                "<input name='inspection_date' placeholder='inspected YYYY-MM-DD'>"
                "<input name='inspector' placeholder='inspector (competent person)'>"
                "<select name='result' required><option value=''>— result —</option>"
                "<option value='pass'>pass</option>"
                "<option value='fail'>fail — do not use</option></select>"
                "<input name='notes' "
                "placeholder='notes / defect found (required on fail)'>"
                "<button>Record inspection</button></form>"
                + history_html
                + "</td></tr>"
            )
        share = (
            f"{Decimal(counts['cleared']) * 100 / Decimal(counts['live']):.2f}%"
            if counts["live"]
            else "undefined"
        )
        summary = (
            f"Live ladders: {counts['live']} · cleared: {counts['cleared']} · "
            f"do not use: {counts['failed']} · "
            f"inspection due: {counts['due']} · retired: {counts['retired']} · "
            f"recall: {recall} · cleared share: {share}"
        )
        body = (
            f"<h1>Ladder register</h1><p>As of {today.isoformat()}. "
            "Ladders are inspected periodically by a competent person "
            "(29 CFR 1926.1053(b)(15)) — the rule names no number of "
            "days, so the period is entered per ladder. A defective "
            "ladder is tagged “Do Not Use” and withdrawn until "
            "repaired (1926.1053(b)(16)); a fail here must name the "
            "defect, and the ladder cannot be assigned while failed, "
            "due, or never inspected. These are the same records as "
            "the Equipment page, kind ladder — one record per ladder.</p>"
            f"<div class='card'><b>Register:</b> {summary} · "
            "<a href='/ladders.csv'>Export ladder CSV</a></div>"
            "<form method='post' class='card'><h2>Register a ladder</h2>"
            "<label>Ladder ID</label><input name='item_id'>"
            "<label>Description</label><input name='description'>"
            "<label>Site</label><input name='site'>"
            "<label>Inspection basis</label><select name='basis' required>"
            "<option value=''>— choose —</option>"
            "<option value='each_use'>before each use</option>"
            "<option value='days'>every N days (entered below)</option></select>"
            "<label>Interval days (days basis only)</label>"
            "<input name='interval_days'>"
            "<button>Register ladder</button></form>"
            "<table><tr><th>Ladder</th><th>Site</th><th>Basis</th>"
            "<th>State</th><th>Assignment</th><th>Inspect / history</th></tr>"
            + rows_html
            + "</table>"
        )
        return self.html("Ladders", body)

    def _ladder_create(self, conn: Connection, f: Fields) -> Response:
        fields = dict(f)
        fields["kind"] = "ladder"
        existing = {
            identity_key(r[0])
            for r in conn.execute("SELECT item_id FROM equipment_items")
        }
        errors, cleaned = _validate_item(fields, existing)
        if errors:
            return self._ladder_refuse(errors)
        conn.execute(
            "INSERT INTO equipment_items(item_id,kind,description,site,basis,"
            "interval_days) VALUES(?,?,?,?,?,?)",
            (
                cleaned["item_id"],
                "ladder",
                cleaned["description"],
                cleaned["site"],
                cleaned["basis"],
                cleaned["interval_days"],
            ),
        )
        store.audit(conn, "equipment", cleaned["item_id"], "registered", "ladder")
        return self.redirect("/ladders")

    def ladders_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "item_id",
                "description",
                "site",
                "basis",
                "interval_days",
                "state",
                "next_due",
                "last_inspection_date",
                "last_result",
                "last_inspector",
                "defect_notes",
                "assigned_to",
            ]
        )
        for item, latest, label, next_due, _cleared, assignment in self._ladder_rows(
            conn
        ):
            state = label
            if (
                not item["retired_reason"]
                and latest is not None
                and latest["result"] == "fail"
            ):
                state = "do not use (failed inspection)"
            writer.writerow(
                [
                    csv_cell(item["item_id"]),
                    csv_cell(item["description"]),
                    csv_cell(item["site"]),
                    csv_cell(item["basis"]),
                    csv_cell(item["interval_days"]),
                    csv_cell(state),
                    csv_cell(next_due),
                    csv_cell(latest["inspection_date"] if latest else ""),
                    csv_cell(latest["result"] if latest else ""),
                    csv_cell(latest["inspector"] if latest else ""),
                    csv_cell(latest["notes"] if latest else ""),
                    csv_cell(assignment["employee_id"] if assignment else ""),
                ]
            )
        return self.download("ladder-register.csv", out.getvalue())

    def ladder_inspect(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        item: Row | None = conn.execute(
            "SELECT * FROM equipment_items WHERE id=?", (int(pk),)
        ).fetchone()
        errors: list[str] = []
        when_text = f.get("inspection_date", "").strip()
        when = _parse_date(when_text)
        inspector = f.get("inspector", "").strip()
        result = f.get("result", "").strip()
        notes = f.get("notes", "").strip()
        if item is None:
            errors.append("Ladder not found.")
        elif not _is_ladder(item):
            errors.append(
                f"{item['item_id']} is not a ladder (kind {item['kind']}); "
                "record its inspection on the Equipment page, nothing "
                "was saved here."
            )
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
            errors.append("inspector is required — the competent person.")
        elif len(inspector) > 200:
            errors.append(
                f"inspector is too long: {len(inspector)} characters; limit 200."
            )
        if result not in ("pass", "fail"):
            errors.append(
                "result must be chosen explicitly: pass or fail; no result "
                "is preselected and nothing was saved."
            )
        elif result == "fail" and not notes:
            errors.append(
                "A failed ladder is tagged Do Not Use, so the defect is "
                "required in notes — what is wrong with it; nothing was saved."
            )
        if len(notes) > 10000:
            errors.append(f"notes are too long: {len(notes)} characters; limit 10000.")
        if errors:
            return self._ladder_refuse(errors)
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
        return self.redirect("/ladders")

    def ladder_inspection_void(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        return self._ladder_inspection_void_restore(conn, f, pk, void=True)

    def ladder_inspection_restore(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        return self._ladder_inspection_void_restore(conn, f, pk, void=False)

    def _ladder_inspection_void_restore(
        self, conn: Connection, f: Fields, pk: str, void: bool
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
        elif str(row["item_kind"]).strip().lower() != "ladder":
            errors.append(
                f"{row['item_code']} is not a ladder; change its "
                "inspections on the Equipment page, nothing changed here."
            )
        elif void and row["void_reason"]:
            errors.append(f"That inspection is already void: {row['void_reason']}.")
        elif not void and not row["void_reason"]:
            errors.append("That inspection is not void; nothing changed.")
        if not reason:
            errors.append("A written reason is required; the record stays visible.")
        if errors:
            return self._ladder_refuse(errors)
        assert row is not None
        conn.execute(
            "UPDATE equipment_inspections SET void_reason=? WHERE id=?",
            (reason if void else "", row["id"]),
        )
        store.audit(
            conn,
            "equipment",
            row["item_code"],
            "inspection voided" if void else "inspection restored",
            reason if void else f"void was: {row['void_reason']} — {reason}",
        )
        return self.redirect("/ladders")
