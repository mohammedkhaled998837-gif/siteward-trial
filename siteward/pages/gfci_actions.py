"""GFCI / assured grounding actions: record/withdraw/restore
a test, correct an item, withdraw/restore an item, and CSV
export. Split from gfci.py by job; GfciMixin inherits this.
"""

from ..importing_common import identity_key
from .common import Connection, Fields, Response, Row
from .gfci_actions_more import GfciActionsMoreMixin
from .gfci_helpers import REQUIRED_KINDS as REQUIRED_KINDS
from .gfci_helpers import TEST_KINDS as TEST_KINDS
from .gfci_helpers import TRIGGERS as TRIGGERS
from .gfci_helpers import add_months as add_months
from .gfci_helpers import cap_flag as cap_flag
from .gfci_helpers import failed_tests as failed_tests
from .gfci_helpers import item_flags as item_flags
from .gfci_helpers import last_test as last_test
from .gfci_helpers import next_due as next_due
from .gfci_helpers import standing_tests as standing_tests


class GfciActionsMixin(GfciActionsMoreMixin):
    def _gfci_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _tests_by_item(self, conn: Connection) -> dict[int, list[Row]]:
        raise NotImplementedError

    @staticmethod
    def _interval_months_errors(value: str) -> list[str]:
        raise NotImplementedError

    def _gfci_refusal(self, item: Row, errors: list[str]) -> Response:
        raise NotImplementedError

    @staticmethod
    def _gfci_history(item: Row, event: str) -> str:
        if item["correction_note"]:
            return f"{item['correction_note']}; {event}"
        return event

    def _gfci_duplicate_error(
        self,
        conn: Connection,
        *,
        site_id: int,
        location: str,
        description: str,
        protection_kind: str,
        fixed_not_exposed: int,
        competent_person: str,
        in_service_date: str,
        interval_months: int,
        notes: str,
        exclude_id: int | None = None,
    ) -> str | None:
        # The identical live item under a new ID is the same item
        # entered twice: it would double the live and
        # never-tested counts. A withdrawn item does not block
        # re-recording it.
        for other in conn.execute(
            "SELECT * FROM gfci_items WHERE site_id=? "
            "AND in_service_date=? AND withdrawn=0 ORDER BY id",
            (site_id, in_service_date),
        ):
            if exclude_id is not None and int(other["id"]) == exclude_id:
                continue
            if int(other["fixed_not_exposed"]) != fixed_not_exposed:
                continue
            if int(other["test_interval_months"]) != interval_months:
                continue
            if all(
                identity_key(str(other[k] or "")) == identity_key(value)
                for k, value in (
                    ("location", location),
                    ("description", description),
                    ("protection_kind", protection_kind),
                    ("competent_person", competent_person),
                    ("notes", notes),
                )
            ):
                return (
                    f"This item is already recorded as "
                    f"{other['item_id']} at {other['location']} "
                    f"in service {other['in_service_date']} under "
                    f"{other['competent_person']}; the same live "
                    "item is never recorded twice. "
                    "Nothing was saved."
                )
        return None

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
    ) -> str | None:
        return self._gfci_duplicate_error(
            conn,
            site_id=int(item["site_id"]),
            location=location if location is not None else str(item["location"]),
            description=(
                description if description is not None else str(item["description"])
            ),
            protection_kind=str(item["protection_kind"]),
            fixed_not_exposed=int(item["fixed_not_exposed"]),
            competent_person=(
                competent_person
                if competent_person is not None
                else str(item["competent_person"])
            ),
            in_service_date=(
                in_service_date
                if in_service_date is not None
                else str(item["in_service_date"])
            ),
            interval_months=(
                interval_months
                if interval_months is not None
                else int(item["test_interval_months"])
            ),
            notes=str(item["notes"] or ""),
            exclude_id=int(item["id"]),
        )

    def _gfci_action(self, conn: Connection, item: Row, f: Fields) -> Response:
        form = f.get("form", "")
        if form in ("withdraw", "restore"):
            return self._gfci_withdraw(conn, item, f, form)
        if item["withdrawn"] and form == "restore_test":
            # A test must not stand live on a withdrawn item:
            # restoring it there would revive it the moment the
            # item is restored, without anyone restoring it on a
            # live item. Withdrawing a test stays allowed; it
            # only removes a standing record.
            return self._gfci_refusal(
                item,
                [
                    (
                        f"Item {item['item_id']} is withdrawn; restore it "
                        "before restoring a test on it, so no live test "
                        "stands on a withdrawn item. Nothing was saved."
                    )
                ],
            )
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
        elif future := self.future_event_date_error(
            values["tested_date"], "tested_date"
        ):
            # A test records work already done: dated after today
            # (one day late is the usual typo) a pass would clear
            # do-not-use before anyone retested the item.
            errors.append(future)
        elif values["tested_date"] and values["tested_date"] < item["in_service_date"]:
            errors.append(
                f"tested_date {values['tested_date']} is before "
                f"the item entered service ({item['in_service_date']})."
            )
        elif values["tested_date"] and self.valid_date(values["tested_date"]):
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (item["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, values["tested_date"], "GFCI test")
            if problem:
                errors.append(problem)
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
        if not errors:
            # The identical standing test resubmitted is the same
            # trip test entered twice: it would double the
            # standing-test count. A withdrawn test does not
            # block re-recording.
            for other in conn.execute(
                "SELECT * FROM gfci_tests WHERE item_pk=? "
                "AND tested_date=? AND withdrawn=0 ORDER BY id",
                (item["id"], values["tested_date"]),
            ):
                if all(
                    identity_key(str(other[k] or "")) == identity_key(values[k])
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
                        f"This test is already recorded for "
                        f"{item['item_id']} on {other['tested_date']} "
                        f"by {other['tested_by']} with the same kind, "
                        f"trigger, result, defect and notes; the same "
                        f"test is never recorded twice. "
                        f"Nothing was saved."
                    )
                    break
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
