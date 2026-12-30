"""A closed establishment takes no new assignments: moving a worker
onto it by edit, or issuing/importing a permit that starts after its
closure, is refused by name and saves nothing — the same lifecycle
guard roster import, hours, plan items, inspections and actions
already apply. Editing a worker who already sits on the closed site
without moving them still works, and a permit that started before
the closure can still be recorded. Renaming a site carries the
permits (and shared-log references) that name it as text to the new
spelling instead of leaving a ghost."""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ClosedSite564Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        # The fixture world is 2037; judge recorded-date horizons
        # from there, not the wall clock.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2037, 5, 1)))
        self.c.request("GET", "/")  # first request creates the schema
        conn = sqlite3.connect(self.db)
        conn.execute("INSERT INTO sites(name) VALUES('Quay564')")
        conn.execute(
            "INSERT INTO sites(name,closed_date,closure_reason) "
            "VALUES('Yard564','2037-06-01','work finished')"
        )
        conn.execute(
            "INSERT INTO sites(name,log_arrangement,shared_log_with) "
            "VALUES('Annex564','shared_log','quay564')"
        )
        self.quay, self.yard, self.annex = [
            r[0] for r in conn.execute("SELECT id FROM sites ORDER BY id")
        ]
        conn.execute("INSERT INTO companies(name,kind) VALUES('Steel564','own')")
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,site_id,"
            "employment_type) VALUES('W564-01','First564',?,"
            "'employee')",
            (self.quay,),
        )
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,site_id,"
            "employment_type) VALUES('W564-02','Second564',?,"
            "'employee')",
            (self.yard,),
        )
        conn.execute(
            "INSERT INTO permits(permit_id,type,site,location,"
            "company_id,issued_by,starts_at,ends_at,state,workers,"
            "controls) VALUES('P564','electrical','Quay564','Bay 1',"
            "'Steel564','Lead564','2037-05-20T08:00',"
            "'2037-05-20T16:00','open','W564-01','locks')"
        )
        conn.execute(
            "INSERT INTO actions(title,site_id,owner,due_date,"
            "created_date) VALUES('Fix564',?,'Lead564',"
            "'2037-07-01','2037-05-01')",
            (self.quay,),
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, q, p=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(q, p).fetchall()
        conn.close()
        return rows

    def edit_worker(self, employee_id, site_id, full_name):
        return self.c.post(
            f"/workers/{employee_id}",
            {
                "employee_id": employee_id,
                "full_name": full_name,
                "site_id": str(site_id),
                "employment_type": "employee",
            },
        )

    def test_worker_move_onto_closed_site_refused_named(self):
        status, _h, body = self.edit_worker("W564-01", self.yard, "First564")
        self.assertNotEqual(status, "303 See Other")
        self.assertIn("Yard564", body)
        self.assertIn("closed", body)
        self.assertIn("2037-06-01", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(
            self.sql("SELECT site_id FROM workers WHERE employee_id='W564-01'"),
            [(self.quay,)],
        )

    def test_worker_edit_without_move_still_works(self):
        status, _h, _b = self.edit_worker("W564-01", self.quay, "First564 Renamed")
        self.assertEqual(status, "303 See Other")
        # Already on the closed site: correcting the name without
        # moving the worker is not a new assignment.
        status, _h, _b = self.edit_worker("W564-02", self.yard, "Second564 Renamed")
        self.assertEqual(status, "303 See Other")
        self.assertEqual(
            self.sql(
                "SELECT full_name,site_id FROM workers WHERE employee_id='W564-02'"
            ),
            [("Second564 Renamed", self.yard)],
        )

    def test_action_move_onto_closed_site_refused_named(self):
        action_id = self.sql("SELECT id FROM actions")[0][0]
        status, _h, body = self.c.post(
            f"/actions/{action_id}/edit",
            {
                "title": "Fix564",
                "owner": "Lead564",
                "due_date": "2037-07-01",
                "site_id": str(self.yard),
            },
        )
        self.assertNotEqual(status, "303 See Other")
        self.assertIn("Yard564", body)
        self.assertIn("2037-06-01", body)
        self.assertEqual(
            self.sql("SELECT site_id FROM actions WHERE id=?", (action_id,)),
            [(self.quay,)],
        )

    def permit_fields(self, permit_id, site, starts, ends):
        return {
            "permit_id": permit_id,
            "type": "electrical",
            "site": site,
            "location": "Bay 2",
            "company_id": "Steel564",
            "issued_by": "Lead564",
            "starts_at": starts,
            "ends_at": ends,
            "workers": "W564-01",
            "controls": "locks",
        }

    def test_permit_starting_after_closure_refused_named(self):
        status, _h, body = self.c.post(
            "/permits",
            self.permit_fields(
                "P564C", "Yard564", "2037-06-02T08:00", "2037-06-02T16:00"
            ),
        )
        self.assertNotEqual(status, "303 See Other")
        self.assertIn("Yard564", body)
        self.assertIn("closed", body)
        self.assertIn("2037-06-01", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE permit_id='P564C'"), [(0,)]
        )

    def test_permit_starting_before_closure_recorded(self):
        status, _h, _b = self.c.post(
            "/permits",
            self.permit_fields(
                "P564B", "Yard564", "2037-05-31T08:00", "2037-05-31T16:00"
            ),
        )
        self.assertEqual(status, "303 See Other")
        self.assertEqual(
            self.sql("SELECT site,state FROM permits WHERE permit_id='P564B'"),
            [("Yard564", "open")],
        )

    def test_permit_import_after_closure_zero_imported(self):
        text = (
            "permit_id,type,site,location,company_id,issued_by,"
            "starts_at,ends_at,state,workers,controls,closed_at,"
            "close_note\n"
            "P564I,electrical,Yard564,Bay 3,Steel564,Lead564,"
            "2037-06-03T08:00,2037-06-03T16:00,open,W564-01,"
            "locks,,\n"
        )
        _status, _h, body = self.c.post(
            "/permits/import",
            {"encoding": "utf-8"},
            files={"file": ("permits564.csv", text.encode())},
        )
        self.assertIn("0 imported", body)
        self.assertIn("Yard564", body)
        self.assertIn("2037-06-01", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE permit_id='P564I'"), [(0,)]
        )

    def test_site_rename_carries_permit_and_shared_log(self):
        status, _h, _b = self.c.post(
            f"/sites/{self.quay}",
            {
                "name": "Quay564R",
                "is_establishment": "1",
                "opened_date": "2037-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
            },
        )
        self.assertEqual(status, "303 See Other")
        self.assertEqual(
            self.sql("SELECT site FROM permits WHERE permit_id='P564'"), [("Quay564R",)]
        )
        self.assertEqual(
            self.sql("SELECT shared_log_with FROM sites WHERE id=?", (self.annex,)),
            [("Quay564R",)],
        )


if __name__ == "__main__":
    unittest.main()
