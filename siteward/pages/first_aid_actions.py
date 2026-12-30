"""First-aid kit actions: record/withdraw/restore a check,
correct a kit, withdraw/restore a kit, and CSV export.
Split from first_aid.py by job; FirstAidMixin inherits this.
"""

import csv
import io
from datetime import date, timedelta
from typing import cast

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


def standing_checks(checks: list[Row]) -> list[Row]:
    return [c for c in checks if not c["withdrawn"]]


def last_check(checks: list[Row]) -> Row | None:
    standing = standing_checks(checks)
    if not standing:
        return None
    return max(standing, key=lambda c: (c["checked_date"], c["id"]))


def next_due(kit: Row, checks: list[Row]) -> str:
    last = last_check(checks)
    base = last["checked_date"] if last is not None else kit["placed_date"]
    start = date.fromisoformat(base)
    try:
        due = start + timedelta(days=int(kit["check_interval_days"]))
    except OverflowError:
        return "after 9999-12-31"
    return due.isoformat()


def kit_flags(kit: Row, checks: list[Row], today: str) -> dict[str, object]:
    """Live/withdrawn, overdue, incomplete and never-checked
    for one kit, from its standing checks only."""
    live = not kit["withdrawn"]
    last = last_check(checks)
    due = next_due(kit, checks)
    overdue_days = 0
    if live and due < today:
        overdue_days = (date.fromisoformat(today) - date.fromisoformat(due)).days
    return {
        "live": live,
        "last": last,
        "due": due,
        "overdue_days": overdue_days,
        "incomplete": bool(live and last is not None and last["result"] == "missing"),
        "never": bool(live and last is None),
    }


def kit_interval_errors(value: str, placed_date: str) -> list[str]:
    """First-aid check-interval refusal, wording as entered."""
    return interval_days_errors(
        value,
        placed_date,
        "check_interval_days",
        "next check due date",
        "",
    )


class FirstAidActionsMixin(PageMixin):
    # FirstAidMixin provides these; declared for the checker.
    def _kit_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _checks_by_kit(self, conn: Connection) -> dict[int, list[Row]]:
        raise NotImplementedError

    def _kit_refusal(self, kit: Row, errors: list[str]) -> Response:
        raise NotImplementedError

    def _kit_action(self, conn: Connection, kit: Row, f: Fields) -> Response:
        form = f.get("form", "")
        if form in ("withdraw", "restore"):
            return self._kit_withdraw(conn, kit, f, form)
        if form in ("withdraw_check", "restore_check"):
            return self._check_withdraw(conn, kit, f, form)
        if kit["withdrawn"]:
            return self._kit_refusal(
                kit,
                [
                    (
                        f"Kit {kit['kit_id']} is withdrawn; it cannot be "
                        "checked or corrected until it is restored."
                    )
                ],
            )
        if form == "check":
            return self._kit_check(conn, kit, f)
        if form == "correct":
            return self._kit_correct(conn, kit, f)
        return self._kit_refusal(kit, [f"Unknown form '{form}'."])

    def _kit_check(self, conn: Connection, kit: Row, f: Fields) -> Response:
        values = {
            k: f.get(k, "").strip()
            for k in ("checked_date", "checked_by", "result", "missing_items", "notes")
        }
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("checked_date", "checked_by", "result")
            if not values[k]
        ]
        if values["checked_date"] and not self.valid_date(values["checked_date"]):
            errors.append(
                f"checked_date '{values['checked_date']}' is not a "
                "valid YYYY-MM-DD date."
            )
        elif values["checked_date"] and values["checked_date"] < kit["placed_date"]:
            errors.append(
                f"checked_date {values['checked_date']} is before "
                f"the kit was placed ({kit['placed_date']})."
            )
        if values["result"] and values["result"] not in ("complete", "missing"):
            errors.append(
                f"result '{values['result']}' is not a check result; "
                "choose complete or missing."
            )
        if values["result"] == "missing" and not values["missing_items"]:
            errors.append(
                "missing_items is empty; name what is missing so it can be replaced."
            )
        if values["result"] == "complete" and values["missing_items"]:
            errors.append(
                "A complete check cannot name missing items; record "
                "the result as missing, or clear missing_items."
            )
        if errors:
            return self._kit_refusal(kit, errors)
        conn.execute(
            "INSERT INTO first_aid_checks(kit_pk, checked_date, "
            "checked_by, result, missing_items, notes) "
            "VALUES(?,?,?,?,?,?)",
            (
                kit["id"],
                values["checked_date"],
                values["checked_by"],
                values["result"],
                values["missing_items"],
                values["notes"],
            ),
        )
        return self.redirect(f"/first-aid/{kit['id']}")

    def _check_withdraw(
        self, conn: Connection, kit: Row, f: Fields, form: str
    ) -> Response:
        reason = f.get("reason", "").strip()
        actor = f.get("actor", "").strip()
        event_date = f.get("event_date", "").strip()
        check_id = f.get("check_id", "").strip()
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k, v in (
                ("check_id", check_id),
                ("reason", reason),
                ("actor", actor),
                ("event_date", event_date),
            )
            if not v
        ]
        if event_date and not self.valid_date(event_date):
            errors.append(f"event_date '{event_date}' is not a valid YYYY-MM-DD date.")
        check = None
        if check_id.isascii() and check_id.isdigit() and len(check_id) <= 18:
            check = cast(
                Row | None,
                conn.execute(
                    "SELECT * FROM first_aid_checks WHERE id=? AND kit_pk=?",
                    (int(check_id), kit["id"]),
                ).fetchone(),
            )
        if check_id and check is None:
            errors.append(f"check_id '{check_id}' is not a check of this kit.")
        if check is not None:
            if form == "withdraw_check" and check["withdrawn"]:
                errors.append("That check is already withdrawn.")
            if form == "restore_check" and not check["withdrawn"]:
                errors.append("That check is standing, not withdrawn.")
        if errors or check is None:
            return self._kit_refusal(kit, errors)
        if form == "withdraw_check":
            conn.execute(
                "UPDATE first_aid_checks SET withdrawn=1, withdraw_reason=? WHERE id=?",
                (f"{reason} (by {actor} on {event_date})", check["id"]),
            )
        else:
            conn.execute(
                "UPDATE first_aid_checks SET withdrawn=0, "
                "withdraw_reason='' WHERE id=?",
                (check["id"],),
            )
        return self.redirect(f"/first-aid/{kit['id']}")

    def _kit_correct(self, conn: Connection, kit: Row, f: Fields) -> Response:
        values = {
            k: f.get(k, "").strip()
            for k in (
                "location",
                "contents",
                "check_interval_days",
                "reason",
                "actor",
                "event_date",
            )
        }
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("location", "contents", "reason", "actor", "event_date")
            if not values[k]
        ]
        errors += kit_interval_errors(values["check_interval_days"], kit["placed_date"])
        if values["event_date"] and not self.valid_date(values["event_date"]):
            errors.append(
                f"event_date '{values['event_date']}' is not a valid YYYY-MM-DD date."
            )
        if errors:
            return self._kit_refusal(kit, errors)
        note = (
            f"check_interval_days {kit['check_interval_days']} -> "
            f"{int(values['check_interval_days'])} on "
            f"{values['event_date']} by {values['actor']}: "
            f"{values['reason']}"
        )
        conn.execute(
            "UPDATE first_aid_kits SET location=?, contents=?, "
            "check_interval_days=?, correction_note=? WHERE id=?",
            (
                values["location"],
                values["contents"],
                int(values["check_interval_days"]),
                note,
                kit["id"],
            ),
        )
        return self.redirect(f"/first-aid/{kit['id']}")

    def _kit_withdraw(
        self, conn: Connection, kit: Row, f: Fields, form: str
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
        if form == "withdraw" and kit["withdrawn"]:
            errors.append(f"Kit {kit['kit_id']} is already withdrawn.")
        if form == "restore" and not kit["withdrawn"]:
            errors.append(
                f"Kit {kit['kit_id']} is live, not withdrawn; "
                "there is nothing to restore."
            )
        if errors:
            return self._kit_refusal(kit, errors)
        if form == "withdraw":
            conn.execute(
                "UPDATE first_aid_kits SET withdrawn=1, withdraw_reason=? WHERE id=?",
                (f"{reason} (by {actor} on {event_date})", kit["id"]),
            )
        else:
            conn.execute(
                "UPDATE first_aid_kits SET withdrawn=0, withdraw_reason='' WHERE id=?",
                (kit["id"],),
            )
        return self.redirect(f"/first-aid/{kit['id']}")

    # -- export ---------------------------------------------------------
    def first_aid_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        today = self.today_fn().isoformat()
        checks = self._checks_by_kit(conn)
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "kit_id",
                "site",
                "location",
                "contents",
                "responsible",
                "placed_date",
                "check_interval_days",
                "last_checked",
                "last_result",
                "missing_items",
                "next_due",
                "status",
                "overdue_days",
                "notes",
            ]
        )
        for kit in self._kit_rows(conn):
            flags = kit_flags(kit, checks.get(int(kit["id"]), []), today)
            last = cast(Row | None, flags["last"])
            if not flags["live"]:
                status = "withdrawn"
            elif flags["incomplete"]:
                status = "incomplete"
            elif flags["never"]:
                status = "never checked"
            else:
                status = "live"
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        kit["kit_id"],
                        kit["site_name"],
                        kit["location"],
                        kit["contents"],
                        kit["responsible"],
                        kit["placed_date"],
                        kit["check_interval_days"],
                        last["checked_date"] if last is not None else "",
                        last["result"] if last is not None else "",
                        last["missing_items"] if last is not None else "",
                        flags["due"],
                        status,
                        flags["overdue_days"] or "",
                        kit["notes"],
                    )
                ]
            )
        return self.download("first-aid-kits.csv", out.getvalue())
