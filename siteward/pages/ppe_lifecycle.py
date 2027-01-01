"""
PPE due figures, replacement, return, withdraw/restore and CSV export. Split
from ppe_actions.py by job; PpeActionsMixin inherits this and re-exports the
helpers.
"""

import csv
import io
from datetime import date, timedelta
from typing import TYPE_CHECKING

from .common import (
    Connection,
    Fields,
    Files,
    PageMixin,
    Response,
    Row,
    duplicate_id_error,
    ended_company_worker_error,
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


def ppe_before_hire_error(worker: Row, issued_date: str) -> str | None:
    """Refusal when PPE is issued before the worker was hired.

    A year typed wrong on a new starter's first issue would put
    the replacement due date a year early and read overdue from
    day one. Issued on the hire date itself stands; a blank
    hire date is unknown and blocks nothing.
    """
    hire_date = str(worker["hire_date"] or "")
    if hire_date and issued_date < hire_date:
        return (
            f"issued_date {issued_date} is before "
            f"{worker['full_name']} ({worker['employee_id']}) was "
            f"hired on {hire_date}; PPE is not issued to a worker "
            "before their hire date — check the issued date. "
            "Nothing was saved."
        )
    return None


def ppe_interval_errors(value: str, issued_date: str) -> list[str]:
    """PPE replacement-interval refusal, wording as entered."""
    return interval_days_errors(
        value,
        issued_date,
        "replacement_interval_days",
        "replacement due date",
        " for this item",
    )


class PpeLifecycleMixin(PageMixin):
    if TYPE_CHECKING:

        def _ppe_future_error(self, field: str, value: str) -> list[str]: ...
        def _ppe_refusal(self, issue: Row, errors: list[str]) -> Response: ...
        def _live_same_item(
            self,
            conn: Connection,
            employee_id: str,
            item: str,
            exclude_id: int | None = None,
        ) -> Row | None: ...
        def _ppe_rows(self, conn: Connection) -> list[Row]: ...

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
            errors += self._ppe_future_error("issued_date", values["issued_date"])
            errors += ppe_interval_errors(
                values["replacement_interval_days"], values["issued_date"]
            )
            if values["issued_date"] < issue["issued_date"]:
                errors.append(
                    f"issued_date {values['issued_date']} is before "
                    f"the original issue date {issue['issued_date']}."
                )
        duplicate = duplicate_id_error(
            conn, "ppe_issues", "issue_id", values["new_issue_id"], "Issue ID", "issue"
        )
        if duplicate:
            errors.append(duplicate)
        if self.valid_date(values["issued_date"]):
            worker = conn.execute(
                "SELECT * FROM workers WHERE employee_id=?",
                (issue["employee_id"],),
            ).fetchone()
            ended = ended_company_worker_error(
                conn,
                worker,
                values["issued_date"],
                f"a PPE replacement dated {values['issued_date']}",
            )
            if ended:
                errors.append(ended)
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
        elif returned:
            errors += self._ppe_future_error("returned_date", returned)
            if returned < issue["issued_date"]:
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

    def _ppe_correct_return(self, conn: Connection, issue: Row, f: Fields) -> Response:
        # A mistyped return date or reason is correctable on the
        # returned issue's screen, rechecked under the return
        # rules; the issue stays returned and the worker who
        # recorded the return stays named in the reason.
        status = issue_status(issue)
        recorded = str(issue["return_reason"] or "")
        plain, marker, recorder = recorded.partition(" (recorded by ")
        suffix = f"{marker}{recorder}" if marker else ""
        if not marker:
            plain = recorded
        returned = (
            f.get("returned_date", "").strip()
            if "returned_date" in f
            else str(issue["returned_date"])
        )
        reason_text = (
            f.get("return_reason", "").strip() if "return_reason" in f else plain
        )
        extra: list[str] = []
        if status != "returned":
            extra.append(
                f"Issue {issue['issue_id']} is {status}, not returned; "
                "there is no return to correct."
            )
        if "returned_date" in f and not returned:
            extra.append(
                "returned_date is empty; enter it — it is never filled in for you."
            )
        elif returned and not self.valid_date(returned):
            extra.append(f"returned_date '{returned}' is not a valid YYYY-MM-DD date.")
        elif returned:
            extra += self._ppe_future_error("returned_date", returned)
            if returned < issue["issued_date"]:
                extra.append(
                    f"returned_date {returned} is before the issued "
                    f"date {issue['issued_date']}."
                )
        if "return_reason" in f and not reason_text:
            extra.append(
                "return_reason is empty; enter it — it is never filled in for you."
            )
        elif not extra and returned == issue["returned_date"] and reason_text == plain:
            extra.append(
                f"returned_date is already {returned} and the return "
                f"reason is already '{plain}'; nothing would change."
            )
        reason, actor, event_date, errors = self._withdraw_fields(f, extra)
        if errors:
            return self._ppe_refusal(issue, errors)
        changes = []
        if returned != issue["returned_date"]:
            changes.append(f"returned_date {issue['returned_date']} -> {returned}")
        if reason_text != plain:
            changes.append(f"return_reason {plain} -> {reason_text}")
        note = "; ".join(changes) + f" on {event_date} by {actor}: {reason}"
        if issue["correction_note"]:
            note = f"{issue['correction_note']} {note}"
        conn.execute(
            "UPDATE ppe_issues SET returned_date=?, return_reason=?, "
            "correction_note=? WHERE id=?",
            (returned, f"{reason_text}{suffix}", note, issue["id"]),
        )
        return self.redirect(f"/ppe/{issue['id']}")

    def _ppe_withdraw(
        self, conn: Connection, issue: Row, f: Fields, form: str
    ) -> Response:
        reason, actor, event_date, errors = self._withdraw_fields(f)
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
            live_same = self._live_same_item(
                conn,
                str(issue["employee_id"]),
                str(issue["item"]),
                int(issue["id"]),
            )
            if live_same is not None:
                errors.append(
                    f"A live {issue['item']} issue "
                    f"({live_same['issue_id']}) was recorded while "
                    "this one was withdrawn; restoring would count "
                    "the item twice."
                )
            # The company may have been ended before this issue
            # date while it stood withdrawn; restoring would put
            # a live issue on a company no longer engaged then,
            # the record the create door refuses.
            worker = conn.execute(
                "SELECT * FROM workers WHERE employee_id=?",
                (issue["employee_id"],),
            ).fetchone()
            ended = ended_company_worker_error(
                conn,
                worker,
                str(issue["issued_date"]),
                f"restoring this PPE issue dated {issue['issued_date']}",
            )
            if ended:
                errors.append(ended)
            # Same for the hire date: a withdrawn issue does not
            # block correcting it past the issued date, but
            # restoring afterwards would put a live issue dated
            # before the worker was hired, the record the
            # recording and worker-correction doors refuse.
            if worker is not None:
                before_hire = ppe_before_hire_error(worker, str(issue["issued_date"]))
                if before_hire:
                    errors.append(before_hire)
        if errors:
            return self._ppe_refusal(issue, errors)
        # Withdrawal and restore stay in the correction history,
        # so a restored issue never reads as never withdrawn on
        # the page or in the CSV correction_note column.
        verb = "Withdrawn" if form == "withdraw" else "Restored"
        note = f"{verb} on {event_date} by {actor}: {reason}"
        if issue["correction_note"]:
            note = f"{issue['correction_note']}; {note}"
        if form == "withdraw":
            conn.execute(
                "UPDATE ppe_issues SET withdrawn=1, withdraw_reason=?, "
                "correction_note=? WHERE id=?",
                (f"{reason} (by {actor} on {event_date})", note, issue["id"]),
            )
            # Undo from the screen: withdrawing a replacement
            # means that entry never stood, so the issue it
            # replaced stands live again instead of leaving the
            # worker with no live issue and no way back. A return
            # is a real handing-back and restores nothing.
            predecessor = conn.execute(
                "SELECT id, issue_id, correction_note FROM ppe_issues "
                "WHERE replaced_by_id=? AND withdrawn=0",
                (issue["id"],),
            ).fetchone()
            if predecessor is not None:
                restored = (
                    f"Replacement {issue['issue_id']} withdrawn on "
                    f"{event_date} by {actor}: {reason}; this issue "
                    "stands live again."
                )
                if predecessor["correction_note"]:
                    restored = f"{predecessor['correction_note']} {restored}"
                conn.execute(
                    "UPDATE ppe_issues SET replaced_by_id=NULL, "
                    "replaced_date='', replaced_reason='', "
                    "correction_note=? WHERE id=?",
                    (restored, predecessor["id"]),
                )
        else:
            conn.execute(
                "UPDATE ppe_issues SET withdrawn=0, withdraw_reason='', "
                "correction_note=? WHERE id=?",
                (note, issue["id"]),
            )
        return self.redirect(f"/ppe/{issue['id']}")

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
                "correction_note",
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
                        r["correction_note"] or "",
                    )
                ]
            )
        return self.download("ppe-issues.csv", out.getvalue())
