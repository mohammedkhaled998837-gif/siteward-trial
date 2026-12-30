"""PPE issue actions: replace, return, correct interval,
withdraw/restore and CSV export. Split from ppe.py by job;
PpeMixin inherits this."""

import csv
import io
from datetime import date, timedelta

from .common import (
    Connection,
    Fields,
    Files,
    PageMixin,
    Response,
    Row,
    interval_days_errors,
)
from .drills_actions import csv_cell


def due_date(issue: Row) -> str:
    start = date.fromisoformat(issue["issued_date"])
    return (start + timedelta(days=int(issue["replacement_interval_days"]))).isoformat()


def issue_status(issue: Row) -> str:
    if issue["withdrawn"]:
        return "withdrawn"
    if issue["replaced_by_id"]:
        return "replaced"
    if issue["returned_date"]:
        return "returned"
    return "live"


def ppe_interval_errors(value: str, issued_date: str) -> list[str]:
    """PPE replacement-interval refusal, wording as entered."""
    return interval_days_errors(
        value,
        issued_date,
        "replacement_interval_days",
        "replacement due date",
        " for this item",
    )


class PpeActionsMixin(PageMixin):
    # PpeMixin provides these; declared for the type checker.
    def _ppe_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _ppe_refusal(self, issue: Row, errors: list[str]) -> Response:
        raise NotImplementedError

    def _ppe_action(self, conn: Connection, issue: Row, f: Fields) -> Response:
        form = f.get("form", "")
        status = issue_status(issue)
        if form in ("withdraw", "restore"):
            return self._ppe_withdraw(conn, issue, f, form)
        if status != "live":
            return self._ppe_refusal(
                issue,
                [
                    (
                        f"Issue {issue['issue_id']} is already {status}; "
                        "it cannot be replaced, returned or corrected."
                    )
                ],
            )
        if form == "replace":
            return self._ppe_replace(conn, issue, f)
        if form == "return":
            return self._ppe_return(conn, issue, f)
        if form == "correct":
            return self._ppe_correct(conn, issue, f)
        return self._ppe_refusal(issue, [f"Unknown form '{form}'."])

    def _ppe_replace(self, conn: Connection, issue: Row, f: Fields) -> Response:
        values = {
            k: f.get(k, "").strip()
            for k in (
                "new_issue_id",
                "specification",
                "issued_date",
                "issued_by",
                "replacement_interval_days",
                "reason",
            )
        }
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("new_issue_id", "issued_date", "issued_by", "reason")
            if not values[k]
        ]
        if values["issued_date"] and not self.valid_date(values["issued_date"]):
            errors.append(
                f"issued_date '{values['issued_date']}' is not a valid YYYY-MM-DD date."
            )
        if self.valid_date(values["issued_date"]):
            errors += ppe_interval_errors(
                values["replacement_interval_days"], values["issued_date"]
            )
            if values["issued_date"] < issue["issued_date"]:
                errors.append(
                    f"issued_date {values['issued_date']} is before "
                    f"the original issue date {issue['issued_date']}."
                )
        if values["new_issue_id"]:
            existing = conn.execute(
                "SELECT issue_id FROM ppe_issues WHERE lower(issue_id)=lower(?)",
                (values["new_issue_id"],),
            ).fetchone()
            if existing is not None:
                errors.append(
                    f"Issue ID '{existing['issue_id']}' is already "
                    "recorded; the same issue is not recorded twice."
                )
        if errors:
            return self._ppe_refusal(issue, errors)
        cur = conn.execute(
            "INSERT INTO ppe_issues(issue_id, employee_id, item, "
            "specification, issued_date, issued_by, "
            "replacement_interval_days, notes) VALUES(?,?,?,?,?,?,?,?)",
            (
                values["new_issue_id"],
                issue["employee_id"],
                issue["item"],
                values["specification"],
                values["issued_date"],
                values["issued_by"],
                int(values["replacement_interval_days"]),
                "",
            ),
        )
        conn.execute(
            "UPDATE ppe_issues SET replaced_by_id=?, replaced_date=?, "
            "replaced_reason=? WHERE id=? AND replaced_by_id IS NULL "
            "AND returned_date='' AND withdrawn=0",
            (cur.lastrowid, values["issued_date"], values["reason"], issue["id"]),
        )
        return self.redirect(f"/ppe/{cur.lastrowid}")

    def _ppe_return(self, conn: Connection, issue: Row, f: Fields) -> Response:
        returned = f.get("returned_date", "").strip()
        reason = f.get("reason", "").strip()
        actor = f.get("actor", "").strip()
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k, v in (
                ("returned_date", returned),
                ("reason", reason),
                ("actor", actor),
            )
            if not v
        ]
        if returned and not self.valid_date(returned):
            errors.append(f"returned_date '{returned}' is not a valid YYYY-MM-DD date.")
        elif returned and returned < issue["issued_date"]:
            errors.append(
                f"returned_date {returned} is before the issued "
                f"date {issue['issued_date']}."
            )
        if errors:
            return self._ppe_refusal(issue, errors)
        conn.execute(
            "UPDATE ppe_issues SET returned_date=?, return_reason=? WHERE id=?",
            (returned, f"{reason} (recorded by {actor})", issue["id"]),
        )
        return self.redirect(f"/ppe/{issue['id']}")

    def _ppe_correct(self, conn: Connection, issue: Row, f: Fields) -> Response:
        value = f.get("replacement_interval_days", "").strip()
        reason = f.get("reason", "").strip()
        actor = f.get("actor", "").strip()
        event_date = f.get("event_date", "").strip()
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k, v in (
                ("reason", reason),
                ("actor", actor),
                ("event_date", event_date),
            )
            if not v
        ]
        errors += ppe_interval_errors(value, issue["issued_date"])
        if event_date and not self.valid_date(event_date):
            errors.append(f"event_date '{event_date}' is not a valid YYYY-MM-DD date.")
        if errors:
            return self._ppe_refusal(issue, errors)
        note = (
            f"replacement_interval_days "
            f"{issue['replacement_interval_days']} -> {int(value)} "
            f"on {event_date} by {actor}: {reason}"
        )
        conn.execute(
            "UPDATE ppe_issues SET replacement_interval_days=?, "
            "correction_note=? WHERE id=?",
            (int(value), note, issue["id"]),
        )
        return self.redirect(f"/ppe/{issue['id']}")

    def _ppe_withdraw(
        self, conn: Connection, issue: Row, f: Fields, form: str
    ) -> Response:
        reason = f.get("reason", "").strip()
        actor = f.get("actor", "").strip()
        event_date = f.get("event_date", "").strip()
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k, v in (
                ("reason", reason),
                ("actor", actor),
                ("event_date", event_date),
            )
            if not v
        ]
        if event_date and not self.valid_date(event_date):
            errors.append(f"event_date '{event_date}' is not a valid YYYY-MM-DD date.")
        status = issue_status(issue)
        if form == "withdraw" and status != "live":
            errors.append(
                f"Issue {issue['issue_id']} is already {status}; "
                "only a live issue can be withdrawn."
            )
        if form == "restore" and status != "withdrawn":
            errors.append(
                f"Issue {issue['issue_id']} is {status}, not "
                "withdrawn; there is nothing to restore."
            )
        if form == "restore" and status == "withdrawn":
            live_same = conn.execute(
                "SELECT issue_id FROM ppe_issues WHERE employee_id=? "
                "AND lower(item)=lower(?) AND withdrawn=0 "
                "AND replaced_by_id IS NULL AND returned_date='' "
                "AND id<>?",
                (issue["employee_id"], issue["item"], issue["id"]),
            ).fetchone()
            if live_same is not None:
                errors.append(
                    f"A live {issue['item']} issue "
                    f"({live_same['issue_id']}) was recorded while "
                    "this one was withdrawn; restoring would count "
                    "the item twice."
                )
        if errors:
            return self._ppe_refusal(issue, errors)
        if form == "withdraw":
            conn.execute(
                "UPDATE ppe_issues SET withdrawn=1, withdraw_reason=? WHERE id=?",
                (f"{reason} (by {actor} on {event_date})", issue["id"]),
            )
        else:
            conn.execute(
                "UPDATE ppe_issues SET withdrawn=0, withdraw_reason='' WHERE id=?",
                (issue["id"],),
            )
        return self.redirect(f"/ppe/{issue['id']}")

    # -- export ---------------------------------------------------------
    def ppe_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        today = self.today_fn().isoformat()
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "issue_id",
                "employee_id",
                "worker_name",
                "item",
                "specification",
                "issued_date",
                "issued_by",
                "replacement_interval_days",
                "replacement_due",
                "status",
                "overdue_days",
                "notes",
            ]
        )
        for r in self._ppe_rows(conn):
            status = issue_status(r)
            due = due_date(r)
            overdue_days = ""
            if status == "live" and due < today:
                overdue_days = str(
                    (date.fromisoformat(today) - date.fromisoformat(due)).days
                )
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        r["issue_id"],
                        r["employee_id"],
                        r["worker_name"] or "",
                        r["item"],
                        r["specification"],
                        r["issued_date"],
                        r["issued_by"],
                        r["replacement_interval_days"],
                        due,
                        status,
                        overdue_days,
                        r["notes"],
                    )
                ]
            )
        return self.download("ppe-issues.csv", out.getvalue())
