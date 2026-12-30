"""GFCI / assured grounding actions: record/withdraw/restore
a test, correct an item, withdraw/restore an item, and CSV
export. Split from gfci.py by job; GfciMixin inherits this.
"""

import calendar
import csv
import io
from datetime import date
from typing import cast

from .common import Connection, Fields, Files, PageMixin, Response, Row
from .drills_actions import csv_cell

TEST_KINDS = ("gfci_trip", "continuity", "correct_attachment")
TRIGGERS = ("first_use", "after_repair", "after_incident", "periodic")


def standing_tests(tests: list[Row]) -> list[Row]:
    return [t for t in tests if not t["withdrawn"]]


def last_test(tests: list[Row]) -> Row | None:
    standing = standing_tests(tests)
    if not standing:
        return None
    return max(standing, key=lambda t: (t["tested_date"], t["id"]))


def add_months(start: date, months: int) -> date:
    total = start.year * 12 + (start.month - 1) + months
    year, month = divmod(total, 12)
    month += 1
    if year > 9999:
        raise OverflowError
    day = min(start.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def next_due(item: Row, tests: list[Row]) -> str:
    last = last_test(tests)
    base = last["tested_date"] if last is not None else item["in_service_date"]
    try:
        due = add_months(date.fromisoformat(base), int(item["test_interval_months"]))
    except OverflowError:
        return "after 9999-12-31"
    return due.isoformat()


def cap_flag(item: Row) -> str:
    """Assured-grounding interval over the (E)(4) cap, named.

    GFCI items carry no federal test interval in (b)(1)(ii),
    so their entered interval is not flagged here.
    """
    if item["protection_kind"] != "assured_grounding":
        return ""
    cap = 6 if item["fixed_not_exposed"] else 3
    if int(item["test_interval_months"]) <= cap:
        return ""
    return (
        f"longer than the {cap}-month interval cap in 29 CFR 1926.404(b)(1)(iii)(E)(4)"
    )


def item_flags(item: Row, tests: list[Row], today: str) -> dict[str, object]:
    """Live/withdrawn, overdue, do-not-use and never-tested
    for one item, from its standing tests only."""
    live = not item["withdrawn"]
    last = last_test(tests)
    due = next_due(item, tests)
    overdue_days = 0
    if live and due < today:
        overdue_days = (date.fromisoformat(today) - date.fromisoformat(due)).days
    return {
        "live": live,
        "last": last,
        "due": due,
        "overdue_days": overdue_days,
        "do_not_use": bool(live and last is not None and last["result"] == "fail"),
        "never": bool(live and last is None),
    }


class GfciActionsMixin(PageMixin):
    # GfciMixin provides these; declared for the checker.
    def _gfci_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _tests_by_item(self, conn: Connection) -> dict[int, list[Row]]:
        raise NotImplementedError

    @staticmethod
    def _interval_months_errors(value: str) -> list[str]:
        raise NotImplementedError

    def _gfci_refusal(self, item: Row, errors: list[str]) -> Response:
        raise NotImplementedError

    def _gfci_action(self, conn: Connection, item: Row, f: Fields) -> Response:
        form = f.get("form", "")
        if form in ("withdraw", "restore"):
            return self._gfci_withdraw(conn, item, f, form)
        if form in ("withdraw_test", "restore_test"):
            return self._test_withdraw(conn, item, f, form)
        if item["withdrawn"]:
            return self._gfci_refusal(
                item,
                [
                    (
                        f"Item {item['item_id']} is withdrawn; it cannot be "
                        "tested or corrected until it is restored."
                    )
                ],
            )
        if form == "test":
            return self._gfci_test(conn, item, f)
        if form == "correct":
            return self._gfci_correct(conn, item, f)
        return self._gfci_refusal(item, [f"Unknown form '{form}'."])

    def _gfci_test(self, conn: Connection, item: Row, f: Fields) -> Response:
        values = {
            k: f.get(k, "").strip()
            for k in (
                "tested_date",
                "tested_by",
                "test_kind",
                "trigger",
                "result",
                "defect",
                "notes",
            )
        }
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("tested_date", "tested_by", "test_kind", "trigger", "result")
            if not values[k]
        ]
        if values["tested_date"] and not self.valid_date(values["tested_date"]):
            errors.append(
                f"tested_date '{values['tested_date']}' is not a valid YYYY-MM-DD date."
            )
        elif values["tested_date"] and values["tested_date"] < item["in_service_date"]:
            errors.append(
                f"tested_date {values['tested_date']} is before "
                f"the item entered service ({item['in_service_date']})."
            )
        if values["test_kind"] and values["test_kind"] not in TEST_KINDS:
            errors.append(
                f"test_kind '{values['test_kind']}' is not a test "
                "kind; choose gfci_trip, continuity or "
                "correct_attachment."
            )
        if values["trigger"] and values["trigger"] not in TRIGGERS:
            errors.append(
                f"trigger '{values['trigger']}' is not a test "
                "trigger; choose first_use, after_repair, "
                "after_incident or periodic."
            )
        if values["result"] and values["result"] not in ("pass", "fail"):
            errors.append(
                f"result '{values['result']}' is not a test "
                "result; choose pass or fail."
            )
        if values["result"] == "fail" and not values["defect"]:
            errors.append(
                "defect is empty; name what failed so the item "
                "stays out of use until it is repaired and retested."
            )
        if values["result"] == "pass" and values["defect"]:
            errors.append(
                "A passing test cannot name a defect; record the "
                "result as fail, or clear defect."
            )
        if errors:
            return self._gfci_refusal(item, errors)
        conn.execute(
            "INSERT INTO gfci_tests(item_pk, tested_date, "
            "tested_by, test_kind, trigger, result, defect, notes) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (
                item["id"],
                values["tested_date"],
                values["tested_by"],
                values["test_kind"],
                values["trigger"],
                values["result"],
                values["defect"],
                values["notes"],
            ),
        )
        return self.redirect(f"/gfci/{item['id']}")

    def _test_withdraw(
        self, conn: Connection, item: Row, f: Fields, form: str
    ) -> Response:
        reason = f.get("reason", "").strip()
        actor = f.get("actor", "").strip()
        event_date = f.get("event_date", "").strip()
        test_id = f.get("test_id", "").strip()
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k, v in (
                ("test_id", test_id),
                ("reason", reason),
                ("actor", actor),
                ("event_date", event_date),
            )
            if not v
        ]
        if event_date and not self.valid_date(event_date):
            errors.append(f"event_date '{event_date}' is not a valid YYYY-MM-DD date.")
        test = None
        if test_id.isascii() and test_id.isdigit() and len(test_id) <= 18:
            test = cast(
                Row | None,
                conn.execute(
                    "SELECT * FROM gfci_tests WHERE id=? AND item_pk=?",
                    (int(test_id), item["id"]),
                ).fetchone(),
            )
        if test_id and test is None:
            errors.append(f"test_id '{test_id}' is not a test of this item.")
        if test is not None:
            if form == "withdraw_test" and test["withdrawn"]:
                errors.append("That test is already withdrawn.")
            if form == "restore_test" and not test["withdrawn"]:
                errors.append("That test is standing, not withdrawn.")
        if errors or test is None:
            return self._gfci_refusal(item, errors)
        if form == "withdraw_test":
            conn.execute(
                "UPDATE gfci_tests SET withdrawn=1, withdraw_reason=? WHERE id=?",
                (f"{reason} (by {actor} on {event_date})", test["id"]),
            )
        else:
            conn.execute(
                "UPDATE gfci_tests SET withdrawn=0, withdraw_reason='' WHERE id=?",
                (test["id"],),
            )
        return self.redirect(f"/gfci/{item['id']}")

    def _gfci_correct(self, conn: Connection, item: Row, f: Fields) -> Response:
        values = {
            k: f.get(k, "").strip()
            for k in (
                "location",
                "description",
                "test_interval_months",
                "reason",
                "actor",
                "event_date",
            )
        }
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("location", "description", "reason", "actor", "event_date")
            if not values[k]
        ]
        errors += self._interval_months_errors(values["test_interval_months"])
        if values["event_date"] and not self.valid_date(values["event_date"]):
            errors.append(
                f"event_date '{values['event_date']}' is not a valid YYYY-MM-DD date."
            )
        if errors:
            return self._gfci_refusal(item, errors)
        note = (
            f"test_interval_months {item['test_interval_months']} -> "
            f"{int(values['test_interval_months'])} on "
            f"{values['event_date']} by {values['actor']}: "
            f"{values['reason']}"
        )
        conn.execute(
            "UPDATE gfci_items SET location=?, description=?, "
            "test_interval_months=?, correction_note=? WHERE id=?",
            (
                values["location"],
                values["description"],
                int(values["test_interval_months"]),
                note,
                item["id"],
            ),
        )
        return self.redirect(f"/gfci/{item['id']}")

    def _gfci_withdraw(
        self, conn: Connection, item: Row, f: Fields, form: str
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
        if form == "withdraw" and item["withdrawn"]:
            errors.append(f"Item {item['item_id']} is already withdrawn.")
        if form == "restore" and not item["withdrawn"]:
            errors.append(
                f"Item {item['item_id']} is live, not withdrawn; "
                "there is nothing to restore."
            )
        if errors:
            return self._gfci_refusal(item, errors)
        if form == "withdraw":
            conn.execute(
                "UPDATE gfci_items SET withdrawn=1, withdraw_reason=? WHERE id=?",
                (f"{reason} (by {actor} on {event_date})", item["id"]),
            )
        else:
            conn.execute(
                "UPDATE gfci_items SET withdrawn=0, withdraw_reason='' WHERE id=?",
                (item["id"],),
            )
        return self.redirect(f"/gfci/{item['id']}")

    # -- export ---------------------------------------------------------
    def gfci_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        today = self.today_fn().isoformat()
        tests = self._tests_by_item(conn)
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "item_id",
                "site",
                "location",
                "description",
                "protection_kind",
                "fixed_not_exposed",
                "competent_person",
                "in_service_date",
                "test_interval_months",
                "last_tested",
                "last_test_kind",
                "last_trigger",
                "last_result",
                "defect",
                "next_due",
                "status",
                "overdue_days",
                "interval_cap_flag",
                "notes",
            ]
        )
        for item in self._gfci_rows(conn):
            flags = item_flags(item, tests.get(int(item["id"]), []), today)
            last = cast(Row | None, flags["last"])
            if not flags["live"]:
                status = "withdrawn"
            elif flags["do_not_use"]:
                status = "do not use"
            elif flags["never"]:
                status = "never tested"
            else:
                status = "live"
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        item["item_id"],
                        item["site_name"],
                        item["location"],
                        item["description"],
                        item["protection_kind"],
                        "yes" if item["fixed_not_exposed"] else "no",
                        item["competent_person"],
                        item["in_service_date"],
                        item["test_interval_months"],
                        last["tested_date"] if last is not None else "",
                        last["test_kind"] if last is not None else "",
                        last["trigger"] if last is not None else "",
                        last["result"] if last is not None else "",
                        last["defect"] if last is not None else "",
                        flags["due"],
                        status,
                        flags["overdue_days"] or "",
                        cap_flag(item),
                        item["notes"],
                    )
                ]
            )
        return self.download("gfci-tests.csv", out.getvalue())
