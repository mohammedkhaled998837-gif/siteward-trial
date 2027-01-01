"""Training matrix: required topics with the manager-entered
refresher interval, worker x topic cells from training records.

29 CFR 1926.21(b)(2) requires instruction in recognising and
avoiding unsafe conditions; it sets no universal refresher
interval, and topic-specific periods (crane, forklift,
respirator) stay on the Training page. The interval here is the
manager's, entered with its basis — never assumed.
"""

import csv
import io
from datetime import date, timedelta
from decimal import Decimal

from .. import importing
from .common import (
    Connection,
    Fields,
    Files,
    PageMixin,
    Response,
    Row,
    esc,
    interval_days_errors,
    interval_days_value,
)
from .drills_actions import csv_cell

identity_key = importing.identity_key


def matrix_cell_expiry(record: Row, interval_days: int) -> date:
    """A cell expires at the earlier of the manager-entered interval
    and the record's own card/OSHA expiry date, so a worker whose
    card has expired never reads current on the matrix while the
    Training page names the same record expired. Owner-review and
    trigger dates do not cap the cell, as on the Training page."""
    card: date | None = None
    if (
        record["expiry_kind"] in ("card_expiry", "osha_calendar")
        and record["expiry_or_review_date"]
    ):
        try:
            card = date.fromisoformat(str(record["expiry_or_review_date"]))
        except ValueError:
            card = None
    try:
        interval_expiry = date.fromisoformat(str(record["training_date"])) + timedelta(
            days=interval_days
        )
    except OverflowError:
        if card is not None:
            return card
        raise
    if card is not None and card < interval_expiry:
        return card
    return interval_expiry


class TrainingMatrixMixin(PageMixin):
    def _matrix_cells(self, conn: Connection) -> tuple[list[Row], list[dict[str, str]]]:
        reqs = conn.execute(
            "SELECT * FROM training_requirements WHERE withdrawn=0 ORDER BY topic, id"
        ).fetchall()
        workers = conn.execute("SELECT * FROM workers ORDER BY employee_id").fetchall()
        records = conn.execute(
            "SELECT * FROM training_records WHERE withdrawn=0"
            " AND superseded_by='' ORDER BY training_date, id"
        ).fetchall()
        latest: dict[tuple[str, str], Row] = {}
        for r in records:
            latest[(r["worker_id"], identity_key(r["topic"]))] = r
        today = self.today_fn()
        cells: list[dict[str, str]] = []
        for w in workers:
            for req in reqs:
                rec = latest.get((w["employee_id"], identity_key(req["topic"])))
                if rec is None:
                    cells.append(
                        {
                            "employee_id": w["employee_id"],
                            "full_name": w["full_name"],
                            "topic": req["topic"],
                            "interval_days": str(req["interval_days"]),
                            "basis": req["basis"],
                            "training_date": "",
                            "expiry": "",
                            "state": "missing",
                            "correction_note": req["correction_note"],
                        }
                    )
                    continue
                # A requirement stored before the interval was
                # refused past the calendar must still read here,
                # on the page that corrects it.
                try:
                    expiry_text = matrix_cell_expiry(
                        rec, int(req["interval_days"])
                    ).isoformat()
                    state = "expired" if expiry_text < today.isoformat() else "current"
                except OverflowError:
                    expiry_text = "after 9999-12-31"
                    state = "current"
                cells.append(
                    {
                        "employee_id": w["employee_id"],
                        "full_name": w["full_name"],
                        "topic": req["topic"],
                        "interval_days": str(req["interval_days"]),
                        "basis": req["basis"],
                        "training_date": rec["training_date"],
                        "expiry": expiry_text,
                        "state": state,
                        "correction_note": req["correction_note"],
                    }
                )
        return reqs, cells

    def _requirement_errors(
        self, conn: Connection, values: dict[str, str], exclude_id: int = 0
    ) -> list[str]:
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("requirement_id", "topic", "interval_days", "basis", "decided_by")
            if not values.get(k, "")
        ]
        interval = values.get("interval_days", "")
        if interval:
            # Shared interval reading: leading zeros are padding,
            # zero in any script and a superscript refuse by name,
            # and an interval putting the expiry past the calendar
            # refuses instead of bricking the matrix page.
            errors += interval_days_errors(
                interval,
                self.today_fn().isoformat(),
                "interval_days",
                "expiry",
                "",
            )
        for r in conn.execute(
            "SELECT id, requirement_id, topic, withdrawn FROM training_requirements"
        ).fetchall():
            if r["id"] == exclude_id:
                continue
            if identity_key(r["requirement_id"]) == identity_key(
                values.get("requirement_id", "")
            ):
                errors.append(f"Requirement {values['requirement_id']} already exists.")
            if not r["withdrawn"] and identity_key(r["topic"]) == identity_key(
                values.get("topic", "")
            ):
                errors.append(
                    f"Topic {values['topic']} already has a live"
                    f" requirement ({r['requirement_id']})."
                )
        return errors

    def training_matrix(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            values = {
                k: f.get(k, "").strip()
                for k in (
                    "requirement_id",
                    "topic",
                    "interval_days",
                    "basis",
                    "decided_by",
                )
            }
            errors = self._requirement_errors(conn, values)
            if errors:
                return self.html(
                    "Training matrix",
                    self.errors_block(errors)
                    + "<p><a href='/training-matrix'>Back to matrix</a></p>",
                    "400 Bad Request",
                )
            conn.execute(
                "INSERT INTO training_requirements(requirement_id, topic,"
                " interval_days, basis, decided_by) VALUES (?,?,?,?,?)",
                (
                    values["requirement_id"],
                    values["topic"],
                    interval_days_value(values["interval_days"]),
                    values["basis"],
                    values["decided_by"],
                ),
            )
            return self.redirect("/training-matrix")
        _reqs, cells = self._matrix_cells(conn)
        counts = {"current": 0, "expired": 0, "missing": 0}
        for c in cells:
            counts[c["state"]] += 1
        coverage = (
            f"{Decimal(counts['current']) * 100 / Decimal(len(cells)):.2f}%"
            if cells
            else "undefined"
        )
        all_reqs = conn.execute(
            "SELECT * FROM training_requirements ORDER BY topic, id"
        ).fetchall()
        req_rows = ""
        for r in all_reqs:
            state = (
                f"withdrawn — {esc(r['withdraw_reason'])}" if r["withdrawn"] else "live"
            )
            note = f"<br>{esc(r['correction_note'])}" if r["correction_note"] else ""
            action = (
                f"<form method='post' action='/training-matrix/{r['id']}/restore'>"
                "<input name='reason' placeholder='restore reason'>"
                "<button>Restore</button></form>"
                if r["withdrawn"]
                else f"<form method='post'"
                f" action='/training-matrix/{r['id']}/correct'>"
                f"<input name='topic' value=\"{esc(r['topic'])}\">"
                f"<input name='interval_days' value='{r['interval_days']}'>"
                f"<input name='basis' value=\"{esc(r['basis'])}\">"
                "<input name='reason' placeholder='correction reason'>"
                "<button>Correct</button></form>"
                f"<form method='post'"
                f" action='/training-matrix/{r['id']}/withdraw'>"
                "<input name='reason' placeholder='withdraw reason'>"
                "<button>Withdraw</button></form>"
            )
            req_rows += (
                f"<tr><td>{esc(r['requirement_id'])}</td>"
                f"<td>{esc(r['topic'])}</td><td>{r['interval_days']}</td>"
                f"<td>{esc(r['basis'])}</td><td>{esc(r['decided_by'])}</td>"
                f"<td>{state}{note}</td><td>{action}</td></tr>"
            )
        cell_rows = "".join(
            f"<tr><td>{esc(c['employee_id'])}</td>"
            f"<td>{esc(c['full_name'])}</td><td>{esc(c['topic'])}</td>"
            f"<td>{esc(c['training_date'])}</td><td>{esc(c['expiry'])}</td>"
            f"<td>{esc(c['state'])}</td></tr>"
            for c in cells
        )
        body = (
            "<h1>Training matrix</h1>"
            f"<p>As of {self.today_fn().isoformat()}. Cells: {len(cells)}"
            f" · current: {counts['current']}"
            f" · expired: {counts['expired']}"
            f" · missing: {counts['missing']}"
            f" · coverage: {coverage}</p>"
            "<p class='small'>Each required topic carries the refresher"
            " interval in days you enter with its basis; 29 CFR"
            " 1926.21(b)(2) requires instruction but sets no universal"
            " refresher interval, and topic-specific periods stay on"
            " the <a href='/training'>Training</a> page. A cell's expiry"
            " is the earlier of the latest active training date plus"
            " your interval and that record's card/OSHA expiry date;"
            " no record is named missing, never counted current.</p>"
            "<div class='card'><h2>Required topic</h2>"
            "<form method='post' action='/training-matrix'>"
            "<label>Requirement ID</label><input name='requirement_id'>"
            "<label>Topic</label><input name='topic'>"
            "<label>Refresher interval (days, yours to enter)</label>"
            "<input name='interval_days'>"
            "<label>Basis</label><input name='basis'>"
            "<label>Decided by</label><input name='decided_by'>"
            "<button>Add requirement</button></form></div>"
            "<table><tr><th>Requirement</th><th>Topic</th>"
            "<th>Interval days</th><th>Basis</th><th>Decided by</th>"
            "<th>State</th><th></th></tr>" + req_rows + "</table>"
            "<table><tr><th>Worker</th><th>Name</th><th>Topic</th>"
            "<th>Last trained</th><th>Expiry</th><th>State</th></tr>"
            + cell_rows
            + "</table>"
            "<p><a href='/training-matrix.csv'>Export matrix CSV</a></p>"
        )
        return self.html("Training matrix", body)

    def training_matrix_action(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
        action: str,
    ) -> Response:
        r = conn.execute(
            "SELECT * FROM training_requirements WHERE id=?", (pk,)
        ).fetchone()
        if r is None:
            return self.html(
                "Training matrix",
                "<p>Requirement not found.</p>",
                "404 Not Found",
            )
        reason = f.get("reason", "").strip()
        errors: list[str] = []
        if not reason:
            errors.append("reason is empty; enter it — it is never filled in for you.")
        if action == "withdraw" and r["withdrawn"]:
            errors.append(f"Requirement {r['requirement_id']} is withdrawn.")
        if action == "restore" and not r["withdrawn"]:
            errors.append(f"Requirement {r['requirement_id']} is not withdrawn.")
        if action == "restore" and r["withdrawn"]:
            # The same live-topic rule create/correct enforce: a
            # withdrawn requirement restored beside its live
            # replacement would count one worker x topic cell twice.
            for other in conn.execute(
                "SELECT requirement_id, topic FROM training_requirements"
                " WHERE withdrawn=0 AND id<>?",
                (pk,),
            ).fetchall():
                if identity_key(other["topic"]) == identity_key(r["topic"]):
                    errors.append(
                        f"Topic {r['topic']} already has a live"
                        f" requirement ({other['requirement_id']})."
                    )
        if action == "correct":
            values = {
                "requirement_id": r["requirement_id"],
                "topic": f.get("topic", "").strip(),
                "interval_days": f.get("interval_days", "").strip(),
                "basis": f.get("basis", "").strip(),
                "decided_by": r["decided_by"],
            }
            errors += self._requirement_errors(conn, values, exclude_id=int(pk))
            if (
                not errors
                and values["topic"] == r["topic"]
                and values["basis"] == r["basis"]
                # 0365 is the recorded 365, not a change.
                and interval_days_value(values["interval_days"])
                == int(r["interval_days"])
            ):
                errors.append(
                    f"Requirement {r['requirement_id']} already "
                    "stands with these values; nothing was changed."
                )
            if r["withdrawn"]:
                errors.append(
                    f"Requirement {r['requirement_id']} is withdrawn;"
                    " restore it before correcting."
                )
        if errors:
            return self.html(
                "Training matrix",
                self.errors_block(errors)
                + "<p><a href='/training-matrix'>Back to matrix</a></p>",
                "400 Bad Request",
            )
        if action == "correct":
            note = (
                f"{r['topic']} {r['interval_days']}d ({r['basis']})"
                f" -> {values['topic']} {values['interval_days']}d"
                f" ({values['basis']}): {reason}"
            )
            if r["correction_note"]:
                note = r["correction_note"] + "; " + note
            conn.execute(
                "UPDATE training_requirements SET topic=?, interval_days=?,"
                " basis=?, correction_note=? WHERE id=?",
                (
                    values["topic"],
                    interval_days_value(values["interval_days"]),
                    values["basis"],
                    note,
                    pk,
                ),
            )
        elif action in ("withdraw", "restore"):
            event = (
                f"{'withdrawn' if action == 'withdraw' else 'restored'} "
                f"{self.today_fn().isoformat()}: {reason}"
            )
            note = (
                r["correction_note"] + "; " + event if r["correction_note"] else event
            )
            if action == "withdraw":
                conn.execute(
                    "UPDATE training_requirements SET withdrawn=1,"
                    " withdraw_reason=?, correction_note=? WHERE id=?",
                    (reason, note, pk),
                )
            else:
                conn.execute(
                    "UPDATE training_requirements SET withdrawn=0,"
                    " withdraw_reason='', correction_note=? WHERE id=?",
                    (note, pk),
                )
        return self.redirect("/training-matrix")

    def training_matrix_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        _reqs, cells = self._matrix_cells(conn)
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "employee_id",
                "full_name",
                "topic",
                "interval_days",
                "basis",
                "training_date",
                "expiry",
                "state",
                "correction_note",
            ]
        )
        for c in cells:
            writer.writerow(
                [
                    csv_cell(c[k])
                    for k in (
                        "employee_id",
                        "full_name",
                        "topic",
                        "interval_days",
                        "basis",
                        "training_date",
                        "expiry",
                        "state",
                        "correction_note",
                    )
                ]
            )
        return self.download("training-matrix.csv", out.getvalue())
