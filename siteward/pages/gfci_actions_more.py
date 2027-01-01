"""GFCI withdraw/correct/CSV actions.

Split from gfci_actions.py by job (direction-2340); moved
verbatim, GfciActionsMixin inherits this.
"""

import csv
import io
from typing import TYPE_CHECKING, cast

from ..importing_common import identity_key
from .common import (
    Connection,
    Fields,
    Files,
    PageMixin,
    Response,
    Row,
    written_whole_value,
)
from .drills_actions import csv_cell
from .gfci_helpers import cap_flag, item_flags


class GfciActionsMoreMixin(PageMixin):
    if TYPE_CHECKING:

        def _gfci_rows(self, conn: Connection) -> list[Row]: ...

        def _tests_by_item(self, conn: Connection) -> dict[int, list[Row]]: ...

        @staticmethod
        def _interval_months_errors(value: str) -> list[str]: ...

        def _gfci_refusal(self, item: Row, errors: list[str]) -> Response: ...

        @staticmethod
        def _gfci_history(item: Row, event: str) -> str: ...

        def _gfci_row_duplicate_error(
            self,
            conn: Connection,
            item: Row,
            *,
            location: str | None = None,
            description: str | None = None,
            competent_person: str | None = None,
            in_service_date: str | None = None,
            interval_months: int | None = None,
        ) -> str | None: ...

    def _test_withdraw(
        self, conn: Connection, item: Row, f: Fields, form: str
    ) -> Response:
        reason, actor, event_date, errors = self._withdraw_fields(f)
        test_id = f.get("test_id", "").strip()
        if not test_id:
            errors.insert(
                0, "test_id is empty; enter it — it is never filled in for you."
            )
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
            if form == "restore_test" and test["withdrawn"] and not errors:
                # Restoring a test dated outside its site's life
                # would strand it there, the same refusal as
                # recording it on that date.
                site = conn.execute(
                    "SELECT * FROM sites WHERE id=?", (item["site_id"],)
                ).fetchone()
                problem = self.lifecycle_error(
                    site, str(test["tested_date"]), "GFCI test"
                )
                if problem:
                    errors.append(problem)
                if item["withdrawn"]:
                    # A test must not stand live on a withdrawn
                    # item: restoring it there would revive it
                    # the moment the item is restored, without
                    # anyone restoring it on a live item. Named
                    # after the site-life refusal above so both
                    # blockers show at once.
                    errors.append(
                        f"Item {item['item_id']} is withdrawn; restore it "
                        "before restoring a test on it, so no live test "
                        "stands on a withdrawn item. Nothing was saved."
                    )
                # A withdrawn test does not block re-recording, so
                # the identical test may already stand again;
                # restoring the withdrawn original beside it would
                # count one trip test twice.
                for other in conn.execute(
                    "SELECT * FROM gfci_tests WHERE item_pk=? "
                    "AND tested_date=? AND withdrawn=0 AND id<>? "
                    "ORDER BY id",
                    (item["id"], test["tested_date"], test["id"]),
                ):
                    if all(
                        identity_key(str(other[k] or ""))
                        == identity_key(str(test[k] or ""))
                        for k in (
                            "tested_by",
                            "test_kind",
                            "trigger",
                            "result",
                            "defect",
                            "notes",
                        )
                    ):
                        errors.append(
                            f"A standing test of {item['item_id']} on "
                            f"{other['tested_date']} by "
                            f"{other['tested_by']} with the same kind, "
                            f"trigger, result, defect and notes was "
                            f"recorded while this one was withdrawn; "
                            f"restoring would count the test twice. "
                            f"Nothing was saved."
                        )
                        break
        if errors or test is None:
            return self._gfci_refusal(item, errors)
        verb = "withdrawn" if form == "withdraw_test" else "restored"
        history = self._gfci_history(
            item,
            f"test {test['tested_date']} {verb}: {reason} (by {actor} on {event_date})",
        )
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
        conn.execute(
            "UPDATE gfci_items SET correction_note=? WHERE id=?",
            (history, item["id"]),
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
        competent = f.get("competent_person", str(item["competent_person"])).strip()
        if "competent_person" in f and not competent:
            errors.append(
                "competent_person is empty; enter it — it is never filled in for you."
            )
        in_service = f.get("in_service_date", str(item["in_service_date"])).strip()
        if "in_service_date" in f and not in_service:
            errors.append(
                "in_service_date is empty; enter it — it is never filled in for you."
            )
        elif in_service and not self.valid_date(in_service):
            errors.append(
                f"in_service_date '{in_service}' is not a valid YYYY-MM-DD date."
            )
        elif future_in_service := self.future_event_date_error(
            in_service, "in_service_date"
        ):
            errors.append(future_in_service)
        elif in_service != str(item["in_service_date"]):
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (item["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, in_service, "GFCI item")
            if problem:
                errors.append(problem)
            earliest = conn.execute(
                "SELECT MIN(tested_date) AS d FROM gfci_tests "
                "WHERE item_pk=? AND withdrawn=0",
                (item["id"],),
            ).fetchone()
            if earliest is not None and earliest["d"] and in_service > earliest["d"]:
                errors.append(
                    f"in_service_date {in_service} is after the "
                    f"earliest standing test {earliest['d']} of "
                    f"{item['item_id']}; a test cannot stand "
                    "before the item entered service. Nothing "
                    "was saved."
                )
        errors += self._interval_months_errors(values["test_interval_months"])
        if values["event_date"] and not self.valid_date(values["event_date"]):
            errors.append(
                f"event_date '{values['event_date']}' is not a valid YYYY-MM-DD date."
            )
        future = self.future_event_date_error(values["event_date"])
        if future:
            errors.append(future)
        if not errors:
            duplicate = self._gfci_row_duplicate_error(
                conn,
                item,
                location=values["location"],
                description=values["description"],
                competent_person=competent,
                in_service_date=in_service,
                interval_months=written_whole_value(values["test_interval_months"]),
            )
            if duplicate:
                errors.append(duplicate)
        if errors:
            return self._gfci_refusal(item, errors)
        changes = [
            f"{field} {item[field]} -> {values[field]}"
            for field in ("location", "description")
            if values[field] != str(item[field])
        ]
        interval = written_whole_value(values["test_interval_months"])
        if interval != int(item["test_interval_months"]):
            changes.append(
                f"test_interval_months {item['test_interval_months']} -> {interval}"
            )
        if competent != str(item["competent_person"]):
            changes.append(
                f"competent_person {item['competent_person']} -> {competent}"
            )
        if in_service != str(item["in_service_date"]):
            changes.append(f"in_service_date {item['in_service_date']} -> {in_service}")
        if not changes:
            return self._gfci_refusal(
                item,
                [
                    (
                        f"Item {item['item_id']} already stands with these "
                        "values; nothing was changed."
                    )
                ],
            )
        note = (
            ", ".join(changes) + f" on {values['event_date']} by {values['actor']}: "
            f"{values['reason']}"
        )
        if item["correction_note"]:
            note = f"{item['correction_note']}; {note}"
        conn.execute(
            "UPDATE gfci_items SET location=?, description=?, "
            "competent_person=?, in_service_date=?, "
            "test_interval_months=?, correction_note=? WHERE id=?",
            (
                values["location"],
                values["description"],
                competent,
                in_service,
                written_whole_value(values["test_interval_months"]),
                note,
                item["id"],
            ),
        )
        return self.redirect(f"/gfci/{item['id']}")

    def _gfci_withdraw(
        self, conn: Connection, item: Row, f: Fields, form: str
    ) -> Response:
        reason, actor, event_date, errors = self._withdraw_fields(f)
        if form == "withdraw" and item["withdrawn"]:
            errors.append(f"Item {item['item_id']} is already withdrawn.")
        if form == "restore" and not item["withdrawn"]:
            errors.append(
                f"Item {item['item_id']} is live, not withdrawn; "
                "there is nothing to restore."
            )
        if form == "restore" and item["withdrawn"] and not errors:
            # Restoring an item that entered service outside its
            # site's life would strand it there, the same refusal
            # as recording it on that date.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (item["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(
                site, str(item["in_service_date"]), "GFCI item"
            )
            if problem:
                errors.append(problem)
            duplicate = self._gfci_row_duplicate_error(conn, item)
            if duplicate:
                errors.append(duplicate)
            # Restoring the item also revives its standing
            # tests, so each binds to the site's life like
            # recording or restoring that test: a test dated
            # after the site closed (item withdrawn before
            # closure, so closure was not blocked) stays out
            # with the item. A withdrawn test binds nothing.
            for test in conn.execute(
                "SELECT tested_date FROM gfci_tests "
                "WHERE item_pk=? AND withdrawn=0 ORDER BY tested_date",
                (item["id"],),
            ):
                problem = self.lifecycle_error(
                    site, str(test["tested_date"]), "GFCI test"
                )
                if problem:
                    errors.append(problem)
                    break
        if errors:
            return self._gfci_refusal(item, errors)
        verb = "withdrawn" if form == "withdraw" else "restored"
        history = self._gfci_history(
            item, f"item {verb}: {reason} (by {actor} on {event_date})"
        )
        if form == "withdraw":
            conn.execute(
                "UPDATE gfci_items SET withdrawn=1, withdraw_reason=?, "
                "correction_note=? WHERE id=?",
                (f"{reason} (by {actor} on {event_date})", history, item["id"]),
            )
        else:
            conn.execute(
                "UPDATE gfci_items SET withdrawn=0, withdraw_reason='', "
                "correction_note=? WHERE id=?",
                (history, item["id"]),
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
                "correction_note",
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
                        item["correction_note"],
                    )
                ]
            )
        return self.download("gfci-tests.csv", out.getvalue())
