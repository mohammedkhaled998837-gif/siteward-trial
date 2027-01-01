"""PPE recorded to the wrong worker, corrected from screen.

Hand first (today 2027-01-11): PPE-2424 hard hat issued
2027-01-04, interval 7 -> due 2027-01-11, due today, recorded
to Sara2424 but handed to Omar2424. Correct worker: live 1,
overdue 0, due unchanged, Omar named list/detail/CSV, Sara in
correction note. Same/no-reason/unknown refused. Omar already
holding a live hard hat (PPE-2424B) -> correction refused.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PpeWrongWorker2424Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/ppe")
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO workers(employee_id,full_name) VALUES(?,?)",
            [("E2424-A", "Sara2424"), ("E2424-B", "Omar2424")],
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, q: str, p: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(q, p).fetchall()
        conn.close()
        return rows

    def post(self, path: str, fields: dict[str, str]) -> tuple[str, str]:
        status, _h, body = self.c.post(path, fields)
        return str(status), str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status))
        return str(body)

    def issue(self, issue_id: str, employee: str) -> None:
        status, body = self.post(
            "/ppe",
            {
                "issue_id": issue_id,
                "employee_id": employee,
                "item": "Hard hat",
                "specification": "Type I",
                "issued_date": "2027-01-04",
                "issued_by": "Store2424",
                "replacement_interval_days": "7",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-300:]))

    def correct(self, pk: int, **over: str) -> tuple[str, str]:
        fields = {
            "form": "correct_worker",
            "employee_id": "E2424-B",
            "reason": "handed to Omar2424, recorded to Sara2424",
            "actor": "Manager2424",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return self.post(f"/ppe/{pk}", fields)

    def test_wrong_worker_corrected_counts_stand(self) -> None:
        self.issue("PPE-2424", "E2424-A")
        pk = int(self.sql("SELECT id FROM ppe_issues")[0][0])
        detail = self.get_ok(f"/ppe/{pk}")
        self.assertIn("Correct worker", detail)
        self.assertIn("Sara2424", detail)
        # refusals store nothing
        for over in (
            {"employee_id": "E2424-A"},
            {"reason": ""},
            {"employee_id": "E2424-Z"},
        ):
            status, _b = self.correct(pk, **over)
            self.assertTrue(status.startswith("200"), over)
            self.assertEqual(
                self.sql("SELECT employee_id FROM ppe_issues WHERE id=?", (pk,)),
                [("E2424-A",)],
            )
        status, body = self.correct(pk)
        self.assertTrue(status.startswith("303"), (status, body[-300:]))
        body = self.get_ok("/ppe")
        self.assertIn("Live issues: 1", body)
        self.assertIn("overdue replacements: 0", body)
        self.assertIn("Omar2424 (E2424-B)", body)
        self.assertIn("2027-01-11", body)
        detail = self.get_ok(f"/ppe/{pk}")
        self.assertIn("Worker: Omar2424 (E2424-B)", detail)
        self.assertIn("Sara2424 (E2424-A) -&gt; Omar2424 (E2424-B)", detail)
        self.assertIn("handed to Omar2424", detail)
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/ppe.csv"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["employee_id"], "E2424-B")
        self.assertEqual(rows[0]["worker_name"], "Omar2424")
        self.assertEqual(rows[0]["replacement_due"], "2027-01-11")
        self.assertEqual(rows[0]["status"], "live")
        # Omar now holds it: correcting Sara's second hat to him refused
        self.issue("PPE-2424B", "E2424-A")
        pk2 = int(
            self.sql("SELECT id FROM ppe_issues WHERE issue_id='PPE-2424B'")[0][0]
        )
        status, body = self.correct(pk2)
        self.assertTrue(status.startswith("200"))
        self.assertIn("PPE-2424", body)
        self.assertEqual(
            self.sql("SELECT employee_id FROM ppe_issues WHERE id=?", (pk2,)),
            [("E2424-A",)],
        )
        self.assertIn("Live issues: 2", self.get_ok("/ppe"))


if __name__ == "__main__":
    unittest.main()
