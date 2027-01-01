"""Safety walk and finding withdraw/restore stay in history.

Hand calculation before running (today 2027-01-11): walk
SW-9000 on 2027-01-08 by Manager9000, one finding F-9000-A
owner Omar9000 due 2027-01-20: open 1, closed 0, overdue 0,
closed share 0.00%. Withdrawing the finding (2027-01-10,
"entered twice9000", Mona9000) and restoring it (2027-01-11,
"rail still missing9000", Omar9000) returns open 1 once with
both events named on screen and in the CSV history. Withdrawing
the walk (2027-01-10, "wrong site9000", Mona9000) and restoring
it (2027-01-11, "site confirmed9000", Omar9000) returns the walk
live once with both events named on screen and in the CSV
walk_correction_note; a second withdraw keeps all three named.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WalkWithdrawHistoryWd9000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Walk Site9000",
                "street_address": "1 Walk Way",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def pk(self, table: str, id_column: str, value: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            f"SELECT id FROM {table} WHERE {id_column}=?", (value,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def reason(self, form: str, reason: str, actor: str, day: str) -> dict[str, str]:
        return {
            "form": form,
            "reason": reason,
            "actor": actor,
            "event_date": day,
        }

    def test_walk_and_finding_withdraw_restore_history(self) -> None:
        self.post_ok(
            "/safety-walk",
            {
                "walk_id": "SW-9000",
                "site_id": "1",
                "walk_date": "2027-01-08",
                "walked_by": "Manager9000",
                "area": "Levels9000",
                "notes": "",
            },
        )
        walk_pk = self.pk("safety_walks", "walk_id", "SW-9000")
        self.post_ok(
            f"/safety-walk/{walk_pk}",
            {
                "form": "add_finding",
                "finding_id": "F-9000-A",
                "location": "Stairwell9000",
                "description": "Guardrail gap9000",
                "priority": "fix this week9000",
                "owner": "Omar9000",
                "action_agreed": "Refit rail9000",
                "due_date": "2027-01-20",
            },
        )
        finding_pk = self.pk("safety_findings", "finding_id", "F-9000-A")
        finding_action = f"/safety-walk/{walk_pk}/finding/{finding_pk}"

        self.post_ok(
            finding_action,
            self.reason("withdraw", "entered twice9000", "Mona9000", "2027-01-10"),
        )
        self.post_ok(
            finding_action,
            self.reason("restore", "rail still missing9000", "Omar9000", "2027-01-11"),
        )
        self.post_ok(
            f"/safety-walk/{walk_pk}",
            self.reason("withdraw", "wrong site9000", "Mona9000", "2027-01-10"),
        )
        self.post_ok(
            f"/safety-walk/{walk_pk}",
            self.reason("restore", "site confirmed9000", "Omar9000", "2027-01-11"),
        )

        detail = self.get_ok(f"/safety-walk/{walk_pk}")
        for text in (
            "entered twice9000",
            "rail still missing9000",
            "wrong site9000",
            "site confirmed9000",
            "Mona9000",
            "Omar9000",
        ):
            self.assertIn(text, detail)

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/safety-walk.csv"))))
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["walk_status"], "live")
        self.assertEqual(row["status"], "open")
        self.assertEqual(row["due_date"], "2027-01-20")
        self.assertIn("entered twice9000", row["history"])
        self.assertIn("rail still missing9000", row["history"])
        self.assertIn("wrong site9000", row["walk_correction_note"])
        self.assertIn("site confirmed9000", row["walk_correction_note"])

        self.post_ok(
            f"/safety-walk/{walk_pk}",
            self.reason("withdraw", "duplicate9000", "Mona9000", "2027-01-11"),
        )
        detail = self.get_ok(f"/safety-walk/{walk_pk}")
        for text in ("wrong site9000", "site confirmed9000", "duplicate9000"):
            self.assertIn(text, detail)
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/safety-walk.csv"))))
        self.assertEqual(rows[0]["walk_status"], "withdrawn")
        for text in ("wrong site9000", "site confirmed9000", "duplicate9000"):
            self.assertIn(text, rows[0]["walk_correction_note"])


if __name__ == "__main__":
    unittest.main()
