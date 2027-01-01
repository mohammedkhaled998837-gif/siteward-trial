"""Case 15: a draft is not counted.

Hand: Nov 10000 hours, 1 case, TRIR 20.00 on monthly/quarterly/
annual reports and dashboard. Creating a draft JHA (unconfirmed
document) changes no report number; withdrawing it leaves the same
numbers. The JHA list itself names the draft by status, which is
the document register, not a report figure.
"""

import sqlite3
import unittest

from tests.test_case17_cancel_reenter import Case17Tests, sans


class Case15Tests(Case17Tests):
    test_case17 = unittest.skip("inherited setup only")(lambda self: None)

    def snapshot(self):
        pages = [
            "/",
            f"/reports?site={self.site_id}&start=2026-11-01&end=2026-11-30",
            "/reports/quarter?year=2026&quarter=4",
            "/reports/annual?year=2026",
            "/case-board",
        ]
        return {p: sans(self.get(p)) for p in pages}

    def test_case15(self):
        s, _h, b = self.incident()
        self.assertTrue(s.startswith("303"), (s, b[:800]))
        before = self.snapshot()
        self.assertIn(
            "20.00",
            before[f"/reports?site={self.site_id}&start=2026-11-01&end=2026-11-30"],
        )

        self.post(
            "/jha",
            {
                "jha_id": "JHA15",
                "site_id": str(self.site_id),
                "task": "TASK15",
                "location": "LOC15",
                "prepared_by": "A17",
                "prepared_date": "2026-12-11",
                "review_due_date": "2027-06-01",
            },
        )
        conn = sqlite3.connect(self.db)
        jid, status = conn.execute(
            "SELECT id, status FROM job_hazard_analyses"
        ).fetchone()
        conn.close()
        self.assertEqual(status, "draft")
        self.assertIn("live analyses: 0", self.get("/jha-board"))
        self.assertIn("live: 0", self.get("/preparer-board"))
        during = self.snapshot()
        for page in before:
            self.assertEqual(before[page], during[page], page)

        self.post(
            f"/jha/{jid}",
            {
                "form": "withdraw",
                "reason": "draft cancelled",
                "actor": "A17",
                "event_date": "2026-12-11",
            },
        )
        after = self.snapshot()
        for page in before:
            self.assertEqual(before[page], after[page], page)


if __name__ == "__main__":
    unittest.main()
