"""Deleting a worker who still carries other registers.

Hand expectation: W1 has one lone-worker shift, so deleting W1 is
refused by name ("1 lone-worker shift(s)"), no 500, worker and
shift remain. W2 has one PPE issue, one toolbox attendance row
and one equipment assignment, all naming the employee ID as
text, so deleting W2 is refused naming each count and nothing
is orphaned. Correcting W2's ID to W2X moves those three text
registers with the worker.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WorkerDeleteRegistersReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2026, 12, 30)))
        self.c.request("GET", "/settings")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES(1,'Alpha','2026-01-01')"
        )
        conn.executemany(
            "INSERT INTO workers(id,employee_id,full_name,site_id,hire_date) "
            "VALUES(?,?,?,?,?)",
            [
                (1, "W1", "Mona Reader", 1, "2026-06-01"),
                (2, "W2", "Sara Reader", 1, "2026-06-01"),
            ],
        )
        conn.execute(
            "INSERT INTO ppe_issues(issue_id,employee_id,item,issued_date,"
            "issued_by,replacement_interval_days) "
            "VALUES('P1','W2','Helmet','2026-12-01','Boss',90)"
        )
        conn.execute(
            "INSERT INTO toolbox_talks(id,site_id,talk_date,topic,presenter,"
            "created_date) VALUES(1,1,'2026-12-01','Ladders','Boss','2026-12-01')"
        )
        conn.execute(
            "INSERT INTO toolbox_attendance(talk_id,employee_id,full_name,present) "
            "VALUES(1,'W2','Sara Reader',1)"
        )
        conn.execute(
            "INSERT INTO equipment_items(id,item_id,kind,description,site,basis) "
            "VALUES(1,'E1','drill','Drill','Alpha','maker')"
        )
        conn.execute(
            "INSERT INTO equipment_assignments(item_id,employee_id,assigned_date) "
            "VALUES(1,'W2','2026-12-01')"
        )
        conn.commit()
        conn.close()
        status, _h, body = self.c.post(
            "/lone-workers",
            {
                "worker_id": "1",
                "site_id": "1",
                "work_date": "2026-12-29",
                "start_time": "08:00",
                "end_time": "12:00",
                "interval_minutes": "60",
                "contact_name": "Nadia",
                "location": "Gate",
                "task": "Watch",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-300:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[object, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def test_delete_refused_and_id_correction_moves_registers(self) -> None:
        status, _h, body = self.c.post("/workers/W1/delete", {})
        self.assertFalse(status.startswith("500"), (status, body[-300:]))
        self.assertIn("1 lone-worker shift(s)", body)
        self.assertIn("cannot be deleted", body)
        status, _h, body = self.c.post("/workers/W2/delete", {})
        self.assertFalse(status.startswith("500"), (status, body[-300:]))
        self.assertIn("1 PPE issue(s)", body)
        self.assertIn("1 toolbox attendance row(s)", body)
        self.assertIn("1 equipment assignment(s)", body)
        self.assertEqual(
            self.sql("SELECT employee_id FROM workers ORDER BY id"),
            [("W1",), ("W2",)],
        )
        self.assertEqual(self.sql("SELECT worker_id FROM lone_worker_shifts"), [(1,)])
        # Correcting the ID moves the text registers with the worker.
        status, _h, body = self.c.post(
            "/workers/W2",
            {
                "employee_id": "W2X",
                "full_name": "Sara Reader",
                "job_title": "",
                "site_id": "1",
                "hire_date": "2026-06-01",
                "employment_type": "employee",
                "date_of_birth": "",
                "sex": "",
                "address": "",
                "day_to_day_supervised": "",
                "company_id": "",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-300:]))
        self.assertEqual(self.sql("SELECT employee_id FROM ppe_issues"), [("W2X",)])
        self.assertEqual(
            self.sql("SELECT employee_id FROM toolbox_attendance"), [("W2X",)]
        )
        self.assertEqual(
            self.sql("SELECT employee_id FROM equipment_assignments"), [("W2X",)]
        )


if __name__ == "__main__":
    unittest.main()
