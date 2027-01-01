"""Incident follow-up register: what still has to happen after an
incident, item by item, until each is done with evidence.

OSHA incident-investigation guidance is at
https://www.osha.gov/incident-investigation . It is guidance: no
federal paragraph sets a follow-up deadline for witness
statements, root-cause review or insurer notification, so none
is invented here — the manager enters each item, its named owner
and the due date from the site's own plan, and chooses open or
done explicitly. An item is done only with a done date, who did
it and an evidence note saying what proves it; overdue open
items are named against today, never hidden.
"""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import cast

from .common import (
    Connection,
    Fields,
    Files,
    Response,
    Row,
    duplicate_id_error,
    esc,
    written_id_value,
)
from .incident_followups_actions import IncidentFollowupsActionsMixin
from .incident_followups_common import (
    completion_days,
    done_date_error,
    due_date_error,
    incident_label,
    live_followup_item_id,
    median_completion_days,
    median_completion_text,
)

_STATUSES = ("open", "done")


class IncidentFollowupsMixin(IncidentFollowupsActionsMixin):
    def _followup_rows(self, conn: Connection) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT f.*, i.case_number, i.incident_date, "
                "i.privacy_case, s.name AS site_name "
                "FROM incident_followups f "
                "JOIN incidents i ON i.id=f.incident_id "
                "JOIN sites s ON s.id=i.site_id "
                "ORDER BY f.due_date, f.id"
            ).fetchall(),
        )

    def _followup(self, conn: Connection, pk: str) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT f.*, i.case_number, i.incident_date, "
                "i.privacy_case, s.name AS site_name "
                "FROM incident_followups f "
                "JOIN incidents i ON i.id=f.incident_id "
                "JOIN sites s ON s.id=i.site_id WHERE f.id=?",
                (pk,),
            ).fetchone(),
        )

    def _due_state(self, r: Row) -> str:
        if r["withdrawn"]:
            return "withdrawn"
        if r["status"] == "done":
            return f"done {r['done_date']} by {r['done_by']}"
        today = self.today_fn()
        due = date.fromisoformat(r["due_date"])
        if due < today:
            days = (today - due).days
            return f"{days} day{'s' if days != 1 else ''} overdue"
        if due == today:
            return "due today"
        return f"due in {(due - today).days} days"

    def incident_followups(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            return self._followup_create(conn, f)
        rows = self._followup_rows(conn)
        live = [r for r in rows if not r["withdrawn"]]
        open_rows = [r for r in live if r["status"] == "open"]
        done = len(live) - len(open_rows)
        today = self.today_fn()
        overdue = sum(1 for r in open_rows if date.fromisoformat(r["due_date"]) < today)
        if live:
            percent = (Decimal(done) * 100 / Decimal(len(live))).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            percent_text = f"{percent}%"
        else:
            percent_text = "undefined"
        durations = completion_days(rows)
        median = median_completion_days(durations)
        median_shown = (
            f"{median_completion_text(median)} days across "
            f"{len(durations)} live done items"
            if median is not None
            else "undefined"
        )
        incidents = conn.execute(
            "SELECT i.id, i.case_number, i.incident_date, i.privacy_case, "
            "i.id AS incident_id, s.name AS site_name FROM incidents i "
            "JOIN sites s ON s.id=i.site_id ORDER BY i.incident_date DESC, i.id DESC"
        ).fetchall()
        options = "<option value=''>— choose —</option>" + "".join(
            f"<option value='{r['id']}'>{esc(incident_label(r))}</option>"
            for r in incidents
        )
        rows_html = "".join(
            f"<tr><td><a href='/incident-followups/{r['id']}'>"
            f"{esc(r['followup_id'])}</a></td>"
            f"<td>{esc(incident_label(r))}</td>"
            f"<td>{esc(r['item'])}</td><td>{esc(r['owner'])}</td>"
            f"<td>{esc(r['due_date'])}</td><td>{esc(r['status'])}</td>"
            f"<td>{esc(self._due_state(r))}</td>"
            f"<td>{esc(r['evidence_note'])}</td></tr>"
            for r in rows
        )
        body = (
            "<h1>Incident follow-ups</h1>"
            "<p>What still has to happen after an incident, item by "
            "item: you enter each item, its named owner and the due "
            "date from your own plan — no deadline is preselected. "
            "An item is done only with a done date, who did it and "
            "an evidence note.</p>"
            f"<div class='card'>Live follow-ups: {len(live)}"
            f" · open: {len(open_rows)} · done: {done}"
            f" · overdue: {overdue}"
            f" · done percent: {percent_text}"
            f" · median completion: {median_shown}"
            "<p class='small'>The median completion is the middle "
            "number of days from the incident date to the done date "
            "of the live done items, or the mean of the two middle "
            "numbers for an even count (NIST/SEMATECH e-Handbook "
            "1.3.5.1); open and withdrawn items are outside it, and "
            "OSHA incident-investigation guidance sets no typical "
            "completion time, so none is assumed.</p></div>"
            "<p><a href='/incident-followups.csv'>Export CSV</a></p>"
            "<form method='post' class='card'>"
            "<h2>New follow-up item</h2>"
            "<label>Follow-up ID</label><input name='followup_id'>"
            f"<label>Incident</label><select name='incident_id'>{options}</select>"
            "<label>Item, as written</label><input name='item'>"
            "<label>Owner</label><input name='owner'>"
            "<label>Due date (YYYY-MM-DD) — you enter it</label>"
            "<input name='due_date'>"
            "<label>Status</label><select name='status'>"
            "<option value=''>— choose —</option>"
            "<option value='open'>open</option>"
            "<option value='done'>done</option></select>"
            "<label>Done date (done only)</label><input name='done_date'>"
            "<label>Done by (done only)</label><input name='done_by'>"
            "<label>Evidence note (done only)</label>"
            "<input name='evidence_note'>"
            "<label>Notes</label><input name='notes'>"
            "<button>Record follow-up</button></form>"
            "<table><tr><th>Follow-up</th><th>Incident</th><th>Item</th>"
            "<th>Owner</th><th>Due</th><th>Status</th><th>State</th>"
            "<th>Evidence</th></tr>" + rows_html + "</table>"
        )
        return self.html("Incident follow-ups", body)

    def _followup_create(self, conn: Connection, f: Fields) -> Response:
        keys = (
            "followup_id",
            "incident_id",
            "item",
            "owner",
            "due_date",
            "status",
            "done_date",
            "done_by",
            "evidence_note",
            "notes",
        )
        v = {k: f.get(k, "").strip() for k in keys}
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("followup_id", "incident_id", "item", "owner", "due_date")
            if not v[k]
        ]
        if v["due_date"] and not self.valid_date(v["due_date"]):
            errors.append(f"due_date '{v['due_date']}' is not a valid YYYY-MM-DD date.")
        if v["status"] not in _STATUSES:
            errors.append(
                f"status '{v['status']}' is not chosen; choose open or "
                "done — it is never assumed."
            )
        elif v["status"] == "done":
            errors += [
                f"{k} is empty; a done item needs its {k} as evidence."
                for k in ("done_date", "done_by", "evidence_note")
                if not v[k]
            ]
            if v["done_date"] and not self.valid_date(v["done_date"]):
                errors.append(
                    f"done_date '{v['done_date']}' is not a valid YYYY-MM-DD date."
                )
        else:
            carried = [k for k in ("done_date", "done_by", "evidence_note") if v[k]]
            if carried:
                errors.append(
                    "an open item cannot carry "
                    + ", ".join(carried)
                    + "; choose done, or clear them."
                )
        incident = None
        incident_number = written_id_value(v["incident_id"])
        if incident_number is not None:
            incident = conn.execute(
                "SELECT id, incident_date, case_number, withdrawn, "
                "withdraw_reason FROM incidents WHERE id=?",
                (incident_number,),
            ).fetchone()
        if v["incident_id"] and incident is None:
            errors.append(
                f"incident_id '{v['incident_id']}' is not a recorded incident."
            )
        if incident is not None and incident["withdrawn"]:
            errors.append(
                f"Incident {incident['case_number'] or incident['id']} is "
                f"withdrawn ({incident['withdraw_reason']}); restore it "
                "before adding follow-up work — nothing was stored."
            )
        duplicate = duplicate_id_error(
            conn,
            "incident_followups",
            "followup_id",
            v["followup_id"],
            "Follow-up ID",
            "item",
        )
        if duplicate:
            errors.append(duplicate)
        if incident is not None and v["item"]:
            dup_id = live_followup_item_id(conn, incident["id"], v["item"])
            if dup_id is not None:
                errors.append(
                    f"Item '{v['item']}' is already a live follow-up "
                    f"({dup_id}) on this incident; it is not "
                    "counted twice."
                )
        if incident is not None and v["due_date"] and self.valid_date(v["due_date"]):
            refusal = due_date_error(v["due_date"], incident["incident_date"])
            if refusal:
                errors.append(refusal)
        if (
            incident is not None
            and v["status"] == "done"
            and v["done_date"]
            and self.valid_date(v["done_date"])
        ):
            refusal = done_date_error(
                v["done_date"], incident["incident_date"], self.today_fn()
            )
            if refusal:
                errors.append(refusal)
            problem = self._followup_done_life_error(
                conn, incident["id"], v["done_date"]
            )
            if problem:
                errors.append(problem)
        if errors:
            return self.html(
                "Incident follow-ups",
                self.errors_block(errors)
                + "<p><a href='/incident-followups'>Incident follow-ups</a></p>",
            )
        cur = conn.execute(
            "INSERT INTO incident_followups(followup_id, incident_id, item, "
            "owner, due_date, status, done_date, done_by, evidence_note, notes) "
            "VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                v["followup_id"],
                incident["id"] if incident is not None else 0,
                v["item"],
                v["owner"],
                v["due_date"],
                v["status"],
                v["done_date"],
                v["done_by"],
                v["evidence_note"],
                v["notes"],
            ),
        )
        return self.redirect(f"/incident-followups/{cur.lastrowid}")

    def incident_followup_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        r = self._followup(conn, pk)
        if r is None:
            return self.html(
                "Incident follow-up", "<h1>Not found</h1>", "404 Not Found"
            )
        if method == "POST":
            return self._followup_action(conn, r, f)
        body = (
            f"<h1>{esc(r['followup_id'])} — {esc(r['item'])}</h1>"
            f"<p>Incident: {esc(incident_label(r))}<br>"
            f"Owner {esc(r['owner'])} · due {esc(r['due_date'])} · "
            f"status <b>{esc(r['status'])}</b> · {esc(self._due_state(r))}"
            + (
                f"<br>Done by {esc(r['done_by'])} on {esc(r['done_date'])}"
                if r["status"] == "done"
                else ""
            )
            + (f"<br>Evidence: {esc(r['evidence_note'])}" if r["evidence_note"] else "")
            + "</p>"
            f"<p>{esc(r['notes'])}</p>"
            + (f"<p>{esc(r['correction_note'])}</p>" if r["correction_note"] else "")
            + (
                f"<p>Withdrawn: {esc(r['withdraw_reason'])}</p>"
                if r["withdrawn"]
                else ""
            )
            + "<p><a href='/incident-followups'>All follow-ups</a></p>"
        )
        reason_fields = (
            "<label>Reason</label><input name='reason'>"
            "<label>Actor</label><input name='actor'>"
            "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
        )
        if r["withdrawn"]:
            body += (
                "<form method='post' class='card'><h2>Restore item</h2>"
                "<input type='hidden' name='form' value='restore'>"
                + reason_fields
                + "<button>Restore</button></form>"
            )
        else:
            if r["status"] == "open":
                body += (
                    "<form method='post' class='card'><h2>Complete item</h2>"
                    "<input type='hidden' name='form' value='complete'>"
                    "<label>Done date (YYYY-MM-DD)</label>"
                    "<input name='done_date'>"
                    "<label>Done by</label><input name='done_by'>"
                    "<label>Evidence note</label><input name='evidence_note'>"
                    "<button>Complete</button></form>"
                )
            else:
                body += (
                    "<form method='post' class='card'><h2>Reopen item</h2>"
                    "<input type='hidden' name='form' value='reopen'>"
                    + reason_fields
                    + "<button>Reopen</button></form>"
                )
            body += (
                "<form method='post' class='card'><h2>Correct item</h2>"
                "<input type='hidden' name='form' value='correct'>"
                "<label>Item</label>"
                f"<input name='item' value='{esc(r['item'])}'>"
                "<label>Owner</label>"
                f"<input name='owner' value='{esc(r['owner'])}'>"
                "<label>Due date (YYYY-MM-DD)</label>"
                f"<input name='due_date' value='{esc(r['due_date'])}'>"
                + (
                    "<label>Done by</label>"
                    f"<input name='done_by' value='{esc(r['done_by'])}'>"
                    if r["status"] == "done"
                    else ""
                )
                + reason_fields
                + "<button>Correct</button></form>"
                "<form method='post' class='card'><h2>Withdraw item</h2>"
                "<input type='hidden' name='form' value='withdraw'>"
                + reason_fields
                + "<button>Withdraw</button></form>"
            )
        return self.html("Incident follow-up", body)
