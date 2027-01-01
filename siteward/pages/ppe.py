"""PPE issue/replacement register per worker.

29 CFR 1926.95(a) requires protective equipment be provided,
used, and maintained in a sanitary and reliable condition
wherever hazards make it necessary, and 1926.95(c) requires
PPE be of safe design and selected to properly fit each
affected employee; 1926.96 sets the standard safety-toe
footwear must meet
(https://www.ecfr.gov/current/title-29/section-1926.95 and
https://www.ecfr.gov/current/title-29/section-1926.96).
No paragraph sets a replacement interval, so the manager
enters it in days for each issue and nothing is preselected;
the replacement due date is the issued date plus that
interval, and a live issue past it is listed overdue.
Replacing an issue records the new issue and marks the old
one replaced, so the live count never doubles.
"""

from datetime import date
from typing import cast

from .common import (
    Connection,
    Fields,
    Files,
    Response,
    Row,
    duplicate_id_error,
    ended_company_worker_error,
    esc,
)
from .ppe_actions import (
    PpeActionsMixin,
    due_date,
    issue_status,
    ppe_before_hire_error,
    ppe_interval_errors,
)


class PpeMixin(PpeActionsMixin):
    def _ppe_issue(self, conn: Connection, pk: str) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT p.*, w.full_name AS worker_name FROM ppe_issues p "
                "LEFT JOIN workers w ON w.employee_id=p.employee_id "
                "WHERE p.id=?",
                (pk,),
            ).fetchone(),
        )

    def _ppe_rows(self, conn: Connection) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT p.*, w.full_name AS worker_name FROM ppe_issues p "
                "LEFT JOIN workers w ON w.employee_id=p.employee_id "
                "ORDER BY p.issued_date, p.id"
            ).fetchall(),
        )

    # -- list + create --------------------------------------------------
    def ppe(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            return self._ppe_create(conn, f)
        today = self.today_fn().isoformat()
        rows = self._ppe_rows(conn)
        live = [r for r in rows if issue_status(r) == "live"]
        overdue = [r for r in live if due_date(r) < today]
        overdue_html = ""
        for r in overdue:
            days = (date.fromisoformat(today) - date.fromisoformat(due_date(r))).days
            overdue_html += (
                f"<li><a href='/ppe/{r['id']}'>{esc(r['issue_id'])}</a> "
                f"{esc(r['item'])} — {esc(r['worker_name'])} "
                f"({esc(r['employee_id'])}), replacement due "
                f"{due_date(r)}, <b class='overdue'>overdue by {days} "
                f"days</b></li>"
            )
        rows_html = ""
        for r in rows:
            status = issue_status(r)
            due = due_date(r)
            flag = ""
            if status == "live" and due < today:
                days = (date.fromisoformat(today) - date.fromisoformat(due)).days
                flag = f" <b class='overdue'>overdue by {days} days</b>"
            elif status == "live" and due == today:
                flag = " <b>due today</b>"
            rows_html += (
                f"<tr><td><a href='/ppe/{r['id']}'>{esc(r['issue_id'])}</a></td>"
                f"<td>{esc(r['worker_name'])} ({esc(r['employee_id'])})</td>"
                f"<td>{esc(r['item'])}</td><td>{esc(r['specification'])}</td>"
                f"<td>{esc(r['issued_date'])}</td><td>{status}</td>"
                f"<td>{due}{flag}</td></tr>"
            )
        worker_options = "".join(
            f"<option value='{esc(w['employee_id'])}'>"
            f"{esc(w['full_name'])} ({esc(w['employee_id'])})</option>"
            for w in conn.execute(
                "SELECT employee_id, full_name FROM workers "
                "ORDER BY full_name, employee_id"
            )
        )
        body = (
            "<h1>PPE issues</h1>"
            "<p>Personal protective equipment issued to each "
            "worker, with the replacement interval in days you "
            "enter for the item; no interval is preselected. A "
            "live issue past its replacement due date is listed "
            "overdue below.</p>"
            f"<div class='card'>Live issues: {len(live)} · "
            f"overdue replacements: {len(overdue)} (as of {today})</div>"
            + (
                "<h2>Overdue replacements</h2><ul>" + overdue_html + "</ul>"
                if overdue
                else ""
            )
            + "<p><a href='/ppe.csv'>Export CSV</a></p>"
            "<form method='post' class='card'><h2>Issue PPE</h2>"
            "<label>Issue ID</label><input name='issue_id'>"
            "<label>Worker</label><select name='employee_id'>"
            "<option value=''>— choose —</option>" + worker_options + "</select>"
            "<label>Item</label><input name='item'>"
            "<label>Specification / size as issued</label>"
            "<input name='specification'>"
            "<label>Issued date (YYYY-MM-DD)</label><input name='issued_date'>"
            "<label>Issued by</label><input name='issued_by'>"
            "<label>Replacement interval in days — you enter it</label>"
            "<input name='replacement_interval_days'>"
            "<label>Notes</label><input name='notes'>"
            "<button>Record issue</button></form>"
            "<table><tr><th>Issue</th><th>Worker</th><th>Item</th>"
            "<th>Specification</th><th>Issued</th><th>Status</th>"
            "<th>Replacement due</th></tr>" + rows_html + "</table>"
        )
        return self.html("PPE issues", body)

    def _ppe_create(self, conn: Connection, f: Fields) -> Response:
        keys = (
            "issue_id",
            "employee_id",
            "item",
            "specification",
            "issued_date",
            "issued_by",
            "replacement_interval_days",
            "notes",
        )
        values = {k: f.get(k, "").strip() for k in keys}
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("issue_id", "employee_id", "item", "issued_date", "issued_by")
            if not values[k]
        ]
        if values["issued_date"] and not self.valid_date(values["issued_date"]):
            errors.append(
                f"issued_date '{values['issued_date']}' is not a valid YYYY-MM-DD date."
            )
        if self.valid_date(values["issued_date"]):
            errors += self._ppe_future_error("issued_date", values["issued_date"])
            errors += ppe_interval_errors(
                values["replacement_interval_days"], values["issued_date"]
            )
        elif not values["replacement_interval_days"]:
            errors.append(
                "replacement_interval_days is empty; enter the "
                "interval your site uses — none is preselected."
            )
        worker = None
        if values["employee_id"]:
            worker = conn.execute(
                "SELECT * FROM workers WHERE employee_id=?",
                (values["employee_id"],),
            ).fetchone()
            if worker is None:
                errors.append(
                    f"employee_id '{values['employee_id']}' is not a recorded worker."
                )
            elif self.valid_date(values["issued_date"]):
                before_hire = ppe_before_hire_error(worker, values["issued_date"])
                if before_hire:
                    errors.append(before_hire)
                ended = ended_company_worker_error(
                    conn,
                    worker,
                    values["issued_date"],
                    f"a PPE issue dated {values['issued_date']}",
                )
                if ended:
                    errors.append(ended)
        duplicate = duplicate_id_error(
            conn, "ppe_issues", "issue_id", values["issue_id"], "Issue ID", "issue"
        )
        if duplicate:
            errors.append(duplicate)
        if worker is not None and values["item"]:
            live_same = self._live_same_item(
                conn, values["employee_id"], values["item"]
            )
            if live_same is not None:
                errors.append(
                    f"{worker['full_name']} already has a live "
                    f"{values['item']} issue ({live_same['issue_id']}); "
                    "replace or return it instead of recording a "
                    "second one."
                )
        if errors:
            return self.html(
                "PPE issues",
                self.errors_block(errors) + "<p><a href='/ppe'>PPE issues</a></p>",
            )
        cur = conn.execute(
            "INSERT INTO ppe_issues(issue_id, employee_id, item, "
            "specification, issued_date, issued_by, "
            "replacement_interval_days, notes) VALUES(?,?,?,?,?,?,?,?)",
            (
                values["issue_id"],
                values["employee_id"],
                values["item"],
                values["specification"],
                values["issued_date"],
                values["issued_by"],
                int(values["replacement_interval_days"]),
                values["notes"],
            ),
        )
        return self.redirect(f"/ppe/{cur.lastrowid}")

    # -- detail + actions -----------------------------------------------
    def ppe_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        issue = self._ppe_issue(conn, pk)
        if issue is None:
            return self.html("PPE issue", "<h1>Not found</h1>", "404 Not Found")
        if method == "POST":
            return self._ppe_action(conn, issue, f)
        today = self.today_fn().isoformat()
        status = issue_status(issue)
        due = due_date(issue)
        flag = ""
        if status == "live" and due < today:
            days = (date.fromisoformat(today) - date.fromisoformat(due)).days
            flag = f" <b class='overdue'>overdue by {days} days</b>"
        body = (
            f"<h1>{esc(issue['issue_id'])} — {esc(issue['item'])}</h1>"
            f"<p>Worker: {esc(issue['worker_name'])} "
            f"({esc(issue['employee_id'])})<br>"
            f"Specification: {esc(issue['specification'])}<br>"
            f"Issued: {esc(issue['issued_date'])} by "
            f"{esc(issue['issued_by'])}<br>"
            f"Replacement interval: every "
            f"{issue['replacement_interval_days']} days as entered · "
            f"replacement due {due}{flag}<br>"
            f"Status: <b>{status}</b>"
            + (f" ({esc(issue['withdraw_reason'])})" if status == "withdrawn" else "")
            + (
                f" on {esc(issue['replaced_date'])} ({esc(issue['replaced_reason'])})"
                if status == "replaced"
                else ""
            )
            + (
                f" on {esc(issue['returned_date'])} ({esc(issue['return_reason'])})"
                if status == "returned"
                else ""
            )
            + "</p>"
            f"<p>{esc(issue['notes'])}</p>"
            + (
                f"<p>{esc(issue['correction_note'])}</p>"
                if issue["correction_note"]
                else ""
            )
            + "<p><a href='/ppe'>All PPE issues</a></p>"
        )
        if status == "live":
            worker_options = "".join(
                f"<option value='{esc(w['employee_id'])}'>"
                f"{esc(w['full_name'])} ({esc(w['employee_id'])})</option>"
                for w in conn.execute(
                    "SELECT employee_id, full_name FROM workers "
                    "ORDER BY full_name, employee_id"
                )
            )
            body += (
                "<form method='post' class='card'><h2>Correct worker</h2>"
                "<input type='hidden' name='form' value='correct_worker'>"
                "<label>Worker it was handed to</label>"
                "<select name='employee_id'>"
                "<option value=''>— choose —</option>" + worker_options + "</select>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct worker</button></form>"
            )
            body += (
                "<form method='post' class='card'><h2>Replace this item</h2>"
                "<input type='hidden' name='form' value='replace'>"
                "<label>New issue ID</label><input name='new_issue_id'>"
                "<label>Specification / size as issued</label>"
                "<input name='specification'>"
                "<label>Issued date (YYYY-MM-DD)</label>"
                "<input name='issued_date'>"
                "<label>Issued by</label><input name='issued_by'>"
                "<label>Replacement interval in days — you enter it</label>"
                "<input name='replacement_interval_days'>"
                "<label>Reason for replacement</label><input name='reason'>"
                "<button>Record replacement</button></form>"
                "<form method='post' class='card'><h2>Return this item</h2>"
                "<input type='hidden' name='form' value='return'>"
                "<label>Returned date (YYYY-MM-DD)</label>"
                "<input name='returned_date'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<button>Record return</button></form>"
                "<form method='post' class='card'>"
                "<h2>Correct item, specification, issued date, "
                "interval and issuer</h2>"
                "<input type='hidden' name='form' value='correct'>"
                "<label>Item</label>"
                f"<input name='item' value='{esc(issue['item'])}'>"
                "<label>Specification / size as issued</label>"
                f"<input name='specification' "
                f"value='{esc(issue['specification'])}'>"
                "<label>Issued date (YYYY-MM-DD)</label>"
                f"<input name='issued_date' value='{esc(issue['issued_date'])}'>"
                "<label>Replacement interval in days</label>"
                f"<input name='replacement_interval_days' "
                f"value='{issue['replacement_interval_days']}'>"
                "<label>Issued by</label>"
                f"<input name='issued_by' value='{esc(issue['issued_by'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct</button></form>"
                "<form method='post' class='card'><h2>Withdraw issue</h2>"
                "<input type='hidden' name='form' value='withdraw'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Withdraw</button></form>"
            )
        elif status == "returned":
            plain_reason = str(issue["return_reason"] or "").partition(
                " (recorded by "
            )[0]
            body += (
                "<form method='post' class='card'>"
                "<h2>Correct return date and reason</h2>"
                "<input type='hidden' name='form' value='correct_return'>"
                "<label>Returned date (YYYY-MM-DD)</label>"
                f"<input name='returned_date' "
                f"value='{esc(issue['returned_date'])}'>"
                "<label>Return reason</label>"
                f"<input name='return_reason' value='{esc(plain_reason)}'>"
                "<label>Reason for correction</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct return</button></form>"
            )
        elif status == "withdrawn":
            body += (
                "<form method='post' class='card'><h2>Restore issue</h2>"
                "<input type='hidden' name='form' value='restore'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Restore</button></form>"
            )
        return self.html(f"{issue['issue_id']} — PPE issue", body)

    def _ppe_refusal(self, issue: Row, errors: list[str]) -> Response:
        return self.html(
            "PPE issue",
            self.errors_block(errors)
            + f"<p><a href='/ppe/{issue['id']}'>Back to issue</a></p>",
        )
