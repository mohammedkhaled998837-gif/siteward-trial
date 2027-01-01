"""PPE issue actions: replace, return, correct interval,
withdraw/restore and CSV export. Split from ppe.py by job;
PpeMixin inherits this."""

from typing import cast

from ..importing_common import identity_key
from .common import (
    Connection,
    Fields,
    Response,
    Row,
    ended_company_worker_error,
)
from .ppe_lifecycle import (
    PpeLifecycleMixin,
    due_date,
    issue_status,
    ppe_before_hire_error,
    ppe_interval_errors,
)

__all__ = [
    "PpeActionsMixin",
    "due_date",
    "issue_status",
    "ppe_before_hire_error",
    "ppe_interval_errors",
]


class PpeActionsMixin(PpeLifecycleMixin):
    # PpeMixin provides these; declared for the type checker.
    def _ppe_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _ppe_refusal(self, issue: Row, errors: list[str]) -> Response:
        raise NotImplementedError

    def _live_same_item(
        self,
        conn: Connection,
        employee_id: str,
        item: str,
        exclude_id: int | None = None,
    ) -> Row | None:
        """The worker's standing live issue of this item, if any.

        Spacing or case in the item name does not make it a
        different item, so "hard  hat" is the same live issue as
        "hard hat" at the create, correct-worker and restore
        doors alike; withdrawn, replaced and returned issues do
        not block a new one.
        """
        for row in conn.execute(
            "SELECT id, issue_id, item FROM ppe_issues "
            "WHERE employee_id=? AND withdrawn=0 "
            "AND replaced_by_id IS NULL AND returned_date='' "
            "ORDER BY id",
            (employee_id,),
        ):
            if exclude_id is not None and row["id"] == exclude_id:
                continue
            if identity_key(str(row["item"])) == identity_key(item):
                return cast(Row, row)
        return None

    def _ppe_future_error(self, field: str, value: str) -> list[str]:
        # Issuing, replacing and returning PPE all happened, so a
        # date typed after today (one day late is the usual typo)
        # is refused naming the date and today.
        today = self.today_fn().isoformat()
        if self.valid_date(value) and value > today:
            return [
                (
                    f"{field} {value} is after today ({today}); "
                    "it records something that happened, so it "
                    "cannot be dated in the future. Nothing was saved."
                )
            ]
        return []

    def _ppe_action(self, conn: Connection, issue: Row, f: Fields) -> Response:
        form = f.get("form", "")
        status = issue_status(issue)
        if form in ("withdraw", "restore"):
            return self._ppe_withdraw(conn, issue, f, form)
        if form == "correct_return":
            return self._ppe_correct_return(conn, issue, f)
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
        if form == "correct_worker":
            return self._ppe_correct_worker(conn, issue, f)
        return self._ppe_refusal(issue, [f"Unknown form '{form}'."])

    def _ppe_correct(self, conn: Connection, issue: Row, f: Fields) -> Response:
        value = f.get("replacement_interval_days", "").strip()
        # An old form without the field keeps the recorded issuer;
        # a blank one sent from the screen is refused by name.
        issued_by = (
            f.get("issued_by", "").strip()
            if "issued_by" in f
            else str(issue["issued_by"])
        )
        # Same for the issued date: absent keeps the recorded
        # date, a present blank is refused by name.
        issued = (
            f.get("issued_date", "").strip()
            if "issued_date" in f
            else str(issue["issued_date"])
        )
        # Same for the item and its specification/size: absent
        # keeps the recorded wording, a present blank is refused
        # by name, so a mistyped item or size is correctable on
        # the issue screen instead of standing wrong.
        item = f.get("item", "").strip() if "item" in f else str(issue["item"])
        specification = (
            f.get("specification", "").strip()
            if "specification" in f
            else str(issue["specification"])
        )
        # A replacement stands paired with the issue it replaced:
        # its replaced_date was set to this issued_date, so a
        # correction moves both, and the replace door's rule
        # (never issued before the original) is rechecked here.
        predecessor = conn.execute(
            "SELECT id, issue_id, issued_date, replaced_date, "
            "correction_note FROM ppe_issues WHERE replaced_by_id=? "
            "AND withdrawn=0",
            (issue["id"],),
        ).fetchone()
        extra: list[str] = []
        if "item" in f and not item:
            extra.append("item is empty; enter it — it is never filled in for you.")
        elif item != issue["item"]:
            live_same = self._live_same_item(
                conn, str(issue["employee_id"]), item, int(issue["id"])
            )
            if live_same is not None:
                extra.append(
                    f"{issue['worker_name']} already has a live "
                    f"{item} issue ({live_same['issue_id']}); "
                    "correcting this one to that item would count "
                    "the item twice. Nothing was saved."
                )
        # Specification is optional at recording, so a present
        # blank clears a wrong one; it is never filled in.
        if "issued_date" in f and not issued:
            extra.append(
                "issued_date is empty; enter it — it is never filled in for you."
            )
        elif issued and not self.valid_date(issued):
            extra.append(f"issued_date '{issued}' is not a valid YYYY-MM-DD date.")
        elif issued:
            extra += self._ppe_future_error("issued_date", issued)
            extra += ppe_interval_errors(value, issued)
            worker = conn.execute(
                "SELECT * FROM workers WHERE employee_id=?",
                (issue["employee_id"],),
            ).fetchone()
            if worker is not None:
                before_hire = ppe_before_hire_error(worker, issued)
                if before_hire:
                    extra.append(before_hire)
                ended = ended_company_worker_error(
                    conn,
                    worker,
                    issued,
                    f"a PPE issue dated {issued}",
                )
                if ended:
                    extra.append(ended)
            if predecessor is not None and issued < predecessor["issued_date"]:
                extra.append(
                    f"issued_date {issued} is before the original "
                    f"issue {predecessor['issue_id']} was issued "
                    f"({predecessor['issued_date']}); a replacement "
                    "cannot predate the issue it replaced. "
                    "Nothing was saved."
                )
        if "issued_by" in f and not issued_by:
            extra.append(
                "issued_by is empty; enter who issued it — "
                "it is never filled in for you."
            )
        elif (
            not extra
            and issued == issue["issued_date"]
            and issued_by == issue["issued_by"]
            and item == issue["item"]
            and specification == issue["specification"]
            and int(value) == int(issue["replacement_interval_days"])
        ):
            extra.append(
                f"item is already '{item}', specification is "
                f"already '{specification}', issued_date is "
                f"already {issued}, issued_by is already "
                f"'{issued_by}' and the replacement interval is "
                f"already {value} days; nothing would change."
            )
        reason, actor, event_date, errors = self._withdraw_fields(f, extra)
        if errors:
            return self._ppe_refusal(issue, errors)
        changes = []
        if item != issue["item"]:
            changes.append(f"item {issue['item']} -> {item}")
        if specification != issue["specification"]:
            changes.append(f"specification {issue['specification']} -> {specification}")
        if issued != issue["issued_date"]:
            changes.append(f"issued_date {issue['issued_date']} -> {issued}")
        if int(value) != int(issue["replacement_interval_days"]):
            changes.append(
                f"replacement_interval_days "
                f"{issue['replacement_interval_days']} -> {int(value)}"
            )
        if issued_by != issue["issued_by"]:
            changes.append(f"issued_by {issue['issued_by']} -> {issued_by}")
        note = "; ".join(changes) + f" on {event_date} by {actor}: {reason}"
        if issue["correction_note"]:
            note = f"{issue['correction_note']} {note}"
        conn.execute(
            "UPDATE ppe_issues SET item=?, specification=?, "
            "issued_date=?, replacement_interval_days=?, "
            "issued_by=?, correction_note=? WHERE id=?",
            (item, specification, issued, int(value), issued_by, note, issue["id"]),
        )
        if predecessor is not None and issued != predecessor["replaced_date"]:
            moved = (
                f"replaced_date {predecessor['replaced_date']} -> {issued} "
                f"on {event_date} by {actor}: {reason}"
            )
            if predecessor["correction_note"]:
                moved = f"{predecessor['correction_note']} {moved}"
            conn.execute(
                "UPDATE ppe_issues SET replaced_date=?, correction_note=? WHERE id=?",
                (issued, moved, predecessor["id"]),
            )
        return self.redirect(f"/ppe/{issue['id']}")

    def _ppe_correct_worker(self, conn: Connection, issue: Row, f: Fields) -> Response:
        employee_id = f.get("employee_id", "").strip()
        reason, actor, event_date, errors = self._withdraw_fields(f)
        worker = None
        if not employee_id:
            errors.append(
                "employee_id is empty; enter it — it is never filled in for you."
            )
        elif employee_id == issue["employee_id"]:
            errors.append(
                f"Issue {issue['issue_id']} already names worker "
                f"{employee_id}; choose the worker it was handed to."
            )
        else:
            worker = conn.execute(
                "SELECT * FROM workers WHERE employee_id=?", (employee_id,)
            ).fetchone()
            if worker is None:
                errors.append(f"employee_id '{employee_id}' is not a recorded worker.")
        if worker is not None:
            before_hire = ppe_before_hire_error(worker, str(issue["issued_date"]))
            if before_hire:
                errors.append(before_hire)
            ended = ended_company_worker_error(
                conn,
                worker,
                issue["issued_date"],
                f"correcting this PPE issue to them, issued {issue['issued_date']}",
            )
            if ended:
                errors.append(ended)
            live_same = self._live_same_item(
                conn, employee_id, str(issue["item"]), int(issue["id"])
            )
            if live_same is not None:
                errors.append(
                    f"{worker['full_name']} already has a live "
                    f"{issue['item']} issue ({live_same['issue_id']}); "
                    "correcting this one to them would count the item twice."
                )
        if errors or worker is None:
            return self._ppe_refusal(issue, errors)
        note = (
            f"worker {issue['worker_name']} ({issue['employee_id']}) -> "
            f"{worker['full_name']} ({employee_id}) "
            f"on {event_date} by {actor}: {reason}"
        )
        if issue["correction_note"]:
            note = f"{issue['correction_note']}; {note}"
        conn.execute(
            "UPDATE ppe_issues SET employee_id=?, correction_note=? WHERE id=?",
            (employee_id, note, issue["id"]),
        )
        return self.redirect(f"/ppe/{issue['id']}")

    # -- export ---------------------------------------------------------
