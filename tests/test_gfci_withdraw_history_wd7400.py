"""GFCI withdraw/restore history stays named (wd7400).

Hand expectation, written before running. Today 2027-01-11.
GF-7400 entered service 2026-10-11, interval 3 months, and
passed its GFCI trip test that day, so next due is
2027-01-11. Withdrawing that only test leaves no standing
test, so due is still in-service + 3 months = 2027-01-11;
restoring it makes the same pass stand once and due stays
2027-01-11. Withdrawing and restoring the item, then
withdrawing it again for a different reason, leaves it
withdrawn with the same due date. All five events keep
reason, actor, and date on the item screen and in the CSV
correction_note after each restore.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class GfciWithdrawHistoryWd7400Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha7400",
                "opened_date": "2026-09-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/gfci",
            {
                "item_id": "GF-7400",
                "site_id": "1",
                "location": "Gate cabin7400",
                "description": "GFCI receptacle7400",
                "protection_kind": "gfci",
                "fixed_not_exposed": "no",
                "competent_person": "Ana7400",
                "in_service_date": "2026-10-11",
                "test_interval_months": "3",
                "notes": "",
            },
        )
        self.post_ok(
            "/gfci/1",
            {
                "form": "test",
                "tested_date": "2026-10-11",
                "tested_by": "Ana7400",
                "test_kind": "gfci_trip",
                "trigger": "periodic",
                "result": "pass",
                "defect": "",
                "notes": "",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def detail(self) -> str:
        status, _h, body = self.c.request("GET", "/gfci/1")
        self.assertTrue(status.startswith("200"), status)
        return str(body)

    def act(self, form: str, reason: str, actor: str, event_date: str) -> None:
        fields = {
            "form": form,
            "reason": reason,
            "actor": actor,
            "event_date": event_date,
        }
        if form.endswith("_test"):
            fields["test_id"] = "1"
        self.post_ok("/gfci/1", fields)

    def test_withdraw_and_restore_events_stay_named(self) -> None:
        self.assertIn("next test due 2027-01-11", self.detail())

        self.act("withdraw_test", "entered twice7400", "Mona7400", "2027-01-10")
        body = self.detail()
        self.assertIn("[withdrawn]", body)
        self.assertIn("next test due 2027-01-11", body)

        self.act("restore_test", "test log confirmed7400", "Omar7400", "2027-01-11")
        body = self.detail()
        self.assertIn("[standing]", body)
        self.assertIn("entered twice7400", body)
        self.assertIn("Mona7400", body)
        self.assertIn("test log confirmed7400", body)
        self.assertIn("Omar7400", body)
        self.assertIn("next test due 2027-01-11", body)

        self.act("withdraw", "duplicate item7400", "Sara7400", "2027-01-11")
        self.assertIn("Status: <b>withdrawn</b>", self.detail())
        self.act("restore", "wrong item7400", "Layla7400", "2027-01-11")
        body = self.detail()
        self.assertIn("duplicate item7400", body)
        self.assertIn("Sara7400", body)
        self.assertIn("wrong item7400", body)
        self.assertIn("Layla7400", body)
        self.assertIn("next test due 2027-01-11", body)

        self.act("withdraw", "removed from gate7400", "Nadia7400", "2027-01-11")
        body = self.detail()
        self.assertIn("Status: <b>withdrawn</b>", body)
        for text in (
            "entered twice7400",
            "Mona7400",
            "test log confirmed7400",
            "Omar7400",
            "duplicate item7400",
            "Sara7400",
            "wrong item7400",
            "Layla7400",
            "removed from gate7400",
            "Nadia7400",
            "next test due 2027-01-11",
        ):
            self.assertIn(text, body)

        status, _h, body = self.c.request("GET", "/gfci.csv")
        self.assertTrue(status.startswith("200"), status)
        for text in (
            "GF-7400",
            "2027-01-11",
            "withdrawn",
            "entered twice7400",
            "Mona7400",
            "test log confirmed7400",
            "Omar7400",
            "duplicate item7400",
            "Sara7400",
            "wrong item7400",
            "Layla7400",
            "removed from gate7400",
            "Nadia7400",
        ):
            self.assertIn(text, body)


if __name__ == "__main__":
    unittest.main()
