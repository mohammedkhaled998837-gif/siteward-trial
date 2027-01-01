"""Withdrawn exposure sample restored beside identical copy.

Hand calculation first (today 2027-01-11): EX-S14 silica 62 against
entered limit 50 = 124.00% over, sampled 2027-01-06. Withdraw it,
re-record identical as EX-S14B (measured written 62.0): live 1,
over 1. Restoring EX-S14 must be refused naming EX-S14B; EX-S14
stays withdrawn, live 1, over 1 (not 2/2). Control: withdraw
EX-S14B, then restoring EX-S14 stands: live 1, over 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_exposure_board3411 import SITE
from tests.test_import_form_bugs import Client


class ExposureRestoreIdenticalWatchdog1050s14Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", {"name": "Alpha1050S14", **SITE})

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def fields(self, **over: str) -> dict[str, str]:
        values = {
            "sample_id": "EX-S14",
            "site_id": "1",
            "agent": "Silica1050S14",
            "task_area": "Cutting bay1050S14",
            "sampled_date": "2027-01-06",
            "sampled_by": "Lab1050S14",
            "worker_or_area": "Operator1050S14",
            "measured_value": "62",
            "unit": "ug/m3",
            "limit_value": "50",
            "limit_basis": "entered by manager1050S14",
            "averaging_period": "8-hour TWA",
            "notes": "",
        }
        values.update(over)
        return values

    def event(self, pk: int, form: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/exposure/{pk}",
            {
                "form": form,
                "reason": "checked1050S14",
                "actor": "Dana1050S14",
                "event_date": "2027-01-10",
            },
        )
        return status, str(body)

    def test_restore_beside_identical_copy_refused(self) -> None:
        self.post_ok("/exposure", self.fields())
        status, _ = self.event(1, "withdraw")
        self.assertTrue(status.startswith(("200", "303")), status)
        self.post_ok(
            "/exposure", self.fields(sample_id="EX-S14B", measured_value="62.0")
        )
        self.assertEqual(
            self.sql(
                "SELECT withdrawn, COUNT(*) FROM exposure_samples "
                "GROUP BY withdrawn ORDER BY withdrawn"
            ),
            [(0, 1), (1, 1)],
        )

        status, body = self.event(1, "restore")
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("EX-S14B", body)
        self.assertEqual(
            self.sql("SELECT withdrawn FROM exposure_samples WHERE id=1"), [(1,)]
        )
        status, _h, page = self.c.request("GET", "/exposure")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live samples: 1", page)
        self.assertIn("over limit: 1", page)
        self.assertIn("124.00% of limit", page)

        # Control: with the copy withdrawn, the restore stands.
        status, _ = self.event(2, "withdraw")
        self.assertTrue(status.startswith(("200", "303")), status)
        status, _ = self.event(1, "restore")
        self.assertTrue(status.startswith(("200", "303")), status)
        self.assertEqual(
            self.sql(
                "SELECT withdrawn, COUNT(*) FROM exposure_samples "
                "GROUP BY withdrawn ORDER BY withdrawn"
            ),
            [(0, 1), (1, 1)],
        )
        self.assertEqual(
            self.sql("SELECT withdrawn FROM exposure_samples WHERE id=1"), [(0,)]
        )


if __name__ == "__main__":
    unittest.main()
