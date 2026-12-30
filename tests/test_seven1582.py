"""Seven recurring errors hunted by experiment (RULES 2026-12-29).

Found in Siteward and fixed here, each test failing before its fix:
- moving an inspection to another site left its observations (and
  their corrective actions) recorded at the old site, and the move
  never re-checked the new site's opening/closure against the date;
- one pending import per kind for all windows: a second upload
  replaced the first window's pending file, so confirming in the
  first window imported the second window's file;
- resubmitting the same rendered form recorded twice;
- lists cut at 50 (import batches, issued reports) never said so;
- a database switched to WAL kept its -wal beside the file, so a
  copied-back restore could be silently taken over by the stale wal;
- the fixtures walkthrough never said to use its own database, so
  following it after the README quick start polluted the real one.
"""

import contextlib
import os
import re
import shutil
import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path

from siteward import store
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ROOT = Path(__file__).resolve().parents[1]
ROSTER = "employee_id,full_name,job_title,site,hire_date,employment_type\n"


class SevenTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        os.unlink(self.db)
        self.client = Client(SitewardApp(self.db, today_fn=lambda: date(2046, 11, 1)))
        self.client.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Seven Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "safety_manager_name": "Dina",
                "safety_manager_since": "2046-01-01",
            },
        )
        for name in ("Quay Yard", "Basin Yard"):
            self.client.post(
                "/sites",
                {
                    "name": name,
                    "opened_date": "2046-01-01",
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )

    def tearDown(self):
        for suffix in ("", "-wal", "-shm", "-journal"):
            with contextlib.suppress(FileNotFoundError):
                os.unlink(self.db + suffix)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        try:
            return conn.execute(query, params).fetchall()
        finally:
            conn.close()

    def test_inspection_move_carries_observations_and_actions(self):
        self.client.post(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": "2046-06-10",
                "inspector": "Dina",
                "area": "Deck",
                "status": "done",
                "notes": "",
            },
        )
        insp = self.sql("SELECT max(id) FROM inspections")[0][0]
        self.client.post(
            f"/inspections/{insp}",
            {
                "form": "observation",
                "observed_date": "2046-06-10",
                "observer": "Dina",
                "location": "Deck",
                "severity": "high",
                "description": "guard missing",
            },
        )
        obs = self.sql("SELECT id FROM observations")[0][0]
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO actions(title,site_id,owner,due_date,observation_id,"
            "created_date) VALUES('Fix guard',1,'Karim','2046-07-01',?,"
            "'2046-06-10')",
            (obs,),
        )
        conn.commit()
        conn.close()
        status, _h, _b = self.client.post(
            f"/inspections/{insp}/edit",
            {
                "site_id": "2",
                "inspection_date": "2046-06-10",
                "inspector": "Dina",
                "area": "Deck",
                "status": "done",
                "notes": "",
            },
        )
        self.assertIn("303", status)
        self.assertEqual(
            self.sql("SELECT site_id FROM inspections WHERE id=?", (insp,)),
            [(2,)],
        )
        self.assertEqual(
            self.sql("SELECT site_id FROM observations WHERE id=?", (obs,)),
            [(2,)],
            "observation stayed at the old site after the move",
        )
        self.assertEqual(
            self.sql("SELECT site_id FROM actions WHERE observation_id=?", (obs,)),
            [(2,)],
            "corrective action stayed at the old site after the move",
        )

    def test_inspection_move_rechecks_site_lifecycle(self):
        self.client.post(
            "/sites/2/close",
            {"closed_date": "2046-01-31", "closure_reason": "done"},
        )
        self.client.post(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": "2046-06-10",
                "inspector": "Dina",
                "area": "Deck",
                "status": "done",
                "notes": "",
            },
        )
        insp = self.sql("SELECT max(id) FROM inspections")[0][0]
        _s, _h, body = self.client.post(
            f"/inspections/{insp}/edit",
            {
                "site_id": "2",
                "inspection_date": "2046-06-10",
                "inspector": "Dina",
                "area": "Deck",
                "status": "done",
                "notes": "",
            },
        )
        self.assertEqual(
            self.sql("SELECT site_id FROM inspections WHERE id=?", (insp,)),
            [(1,)],
            "inspection moved to a site closed before its date",
        )
        self.assertIn("closed", body)

    def _pending_roster(self, emp):
        _s, _h, body = self.client.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={
                "file": (
                    f"{emp}.csv",
                    (
                        ROSTER
                        + f"{emp},Good,Fitter,Quay Yard,2040-03-03,employee\n"
                        + "BAD,Lost,Fitter,Nowhere,2040-03-03,employee\n"
                    ).encode(),
                )
            },
        )
        m = re.search(r"/import/confirm/(\d+)", body)
        self.assertIsNotNone(m, body[-400:])
        return m.group(1)

    def test_two_pending_imports_both_confirmable(self):
        first = self._pending_roster("W-A")
        second = self._pending_roster("W-B")
        self.assertNotEqual(first, second)
        self.client.post(f"/import/confirm/{first}", {})
        self.client.post(f"/import/confirm/{second}", {})
        self.assertEqual(
            self.sql("SELECT employee_id FROM workers ORDER BY employee_id"),
            [("W-A",), ("W-B",)],
        )
        # Confirming the same pending file again imports nothing more.
        self.client.post(f"/import/confirm/{first}", {})
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(2,)])

    def test_resubmitted_form_records_once(self):
        _s, _h, body = self.client.request("GET", "/inspections")
        form = re.search(
            r"<form[^>]*>(?:(?!</form>).)*Start / plan.*?</form>", body, re.S
        )
        self.assertIsNotNone(form)
        hidden = dict(
            re.findall(
                r'name=["\'](\w+)["\'][^>]*value=["\']([^"\']*)["\']',
                form.group(0),
            )
        )
        fields = dict(
            hidden,
            site_id="1",
            inspection_date="2046-07-01",
            inspector="Resubmit",
            area="Deck",
            status="done",
            notes="",
        )
        self.client.post("/inspections", fields)
        _s, _h, body = self.client.post("/inspections", fields)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM inspections WHERE inspector='Resubmit'"),
            [(1,)],
            "the same rendered form submitted twice recorded twice",
        )
        self.assertIn("already submitted", body)

    def test_truncated_list_says_so(self):
        conn = sqlite3.connect(self.db)
        for i in range(55):
            conn.execute(
                "INSERT INTO applied_files(kind,filename,content_hash,"
                "applied_date,rows_imported) VALUES('roster',?,?,'2046-01-01',1)",
                (f"batch-{i}.csv", f"hash-{i}"),
            )
        conn.commit()
        conn.close()
        total = self.sql("SELECT COUNT(*) FROM applied_files")[0][0]
        _s, _h, body = self.client.request("GET", "/import")
        self.assertRegex(
            body,
            rf"(?i)(latest|showing|first)\s+50\s+of\s+{total}",
        )

    def test_connect_leaves_no_wal_behind(self):
        fd, path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        os.unlink(path)
        try:
            conn = sqlite3.connect(path)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("CREATE TABLE t(x)")
            conn.execute("INSERT INTO t VALUES('kept')")
            conn.commit()
            # A clean close removes the -wal; a crash (or a restore
            # that left one behind) does not. Simulate the stale
            # file sitting beside the database.
            shutil.copyfile(path + "-wal", path + "-wal.saved")
            conn.close()
            shutil.copyfile(path + "-wal.saved", path + "-wal")
            os.unlink(path + "-wal.saved")
            self.assertTrue(os.path.exists(path + "-wal"))
            with self.assertRaises(ValueError) as caught:
                store.connect(path)
            self.assertIn("-wal", str(caught.exception))
            self.assertTrue(
                os.path.exists(path + "-wal"),
                "the refusal must touch nothing, wal included",
            )
            os.unlink(path + "-wal")
            conn = store.connect(path)
            mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
            conn.close()
            self.assertNotEqual(mode.lower(), "wal")
            self.assertFalse(os.path.exists(path + "-wal"))
            conn = sqlite3.connect(path)
            self.assertEqual(conn.execute("SELECT x FROM t").fetchall(), [("kept",)])
            conn.close()
        finally:
            for suffix in ("", "-wal", "-shm", "-journal"):
                with contextlib.suppress(FileNotFoundError):
                    os.unlink(path + suffix)

    def test_fixtures_walkthrough_uses_its_own_database(self):
        fixtures = (ROOT / "fixtures/README.md").read_text(encoding="utf-8")
        self.assertIn("SITEWARD_DB", fixtures)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertRegex(
            readme,
            r"(?is)fixtures.{0,300}(separate|own) database",
        )
        self.assertIn("-wal", readme)


if __name__ == "__main__":
    unittest.main()
