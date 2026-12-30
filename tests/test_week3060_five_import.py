"""Agreed five together: CSV imports, corrected reimport, screen.

Hand calculation first (site North Yard3060, today 2027-01-11):
- Hazards import NM-3060 + HZ-3060: live 2. Same file again: 0
  imported, live 2. Corrected file case-variant nm-3060 + new
  HZ-3061: same identity, 0 imported, HZ-3061 not half-imported,
  live 2. HZ-3061 alone: live 3. Screen create nm-3060: refused.
- Equipment H-3060 + L-3060: items 2. Case-variant h-3060 + new
  G-3060: 0 imported, items 2. Blank-interval file: 0. Corrected
  G-3060 alone: items 3.
- Chemicals Solvent3060 + Paint3060, no SDS files: present 2,
  missing 2. Case-variant solvent3060 + Glue3060: 0, present 2.
  Glue3060 alone: present 3, missing 3.
- Toolbox: expected 4, present 3, missing 1, 75.00%.
- JHA-3060: 2 steps, reviewed and signed.
No reimport doubles any count.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

HAZ_HEADER = (
    "report_id,kind,site,reported_date,reporter,location,description,immediate_action\n"
)
HAZ2 = HAZ_HEADER + (
    "NM-3060,near_miss,North Yard3060,2027-01-05,,Bay 3,Load swung,Taped off\n"
    "HZ-3060,hazard,North Yard3060,2027-01-06,,Bay 4,Guard missing,Tagged\n"
)
HAZ_CASE = HAZ_HEADER + (
    "nm-3060,near_miss,North Yard3060,2027-01-05,,Bay 3,Load swung,Taped off\n"
    "HZ-3061,hazard,North Yard3060,2027-01-07,,Bay 5,Debris, Swept\n".replace(
        ", Swept", ",Swept"
    )
)
HAZ_NEW = HAZ_HEADER + (
    "HZ-3061,hazard,North Yard3060,2027-01-07,,Bay 5,Debris,Swept\n"
)
EQ_HEADER = "item_id,kind,description,site,basis,interval_days\n"
EQ2 = EQ_HEADER + (
    "H-3060,harness,Full body,North Yard3060,each_use,\n"
    "L-3060,ladder,Extension,North Yard3060,days,7\n"
)
EQ_CASE = EQ_HEADER + (
    "h-3060,harness,Full body,North Yard3060,each_use,\n"
    "G-3060,grinder,Angle,North Yard3060,days,30\n"
)
EQ_DIRTY = EQ_HEADER + "G-3060,grinder,Angle,North Yard3060,days,\n"
EQ_NEW = EQ_HEADER + "G-3060,grinder,Angle,North Yard3060,days,30\n"
CHEM_HEADER = (
    "site,product_identifier,manufacturer,hazard_wording,work_area,"
    "quantity,unit,sds_revision_date,sds_accessible_at\n"
)
CHEM2 = CHEM_HEADER + (
    "North Yard3060,Solvent3060,Acme,Flammable,Store A,20,L,2025-03-01,Office\n"
    "North Yard3060,Paint3060,Acme,Drowsiness,Store A,40,L,2025-05-02,Office\n"
)
CHEM_CASE = CHEM_HEADER + (
    "North Yard3060,solvent3060,Acme,Flammable,Store A,20,L,2025-03-01,Office\n"
    "North Yard3060,Glue3060,Bond,Irritation,Store B,6,kg,2024-11-20,Cabinet\n"
)
CHEM_NEW = CHEM_HEADER + (
    "North Yard3060,Glue3060,Bond,Irritation,Store B,6,kg,2024-11-20,Cabinet\n"
)


class Week3060FiveImportTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/settings")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) "
            "VALUES(1,'North Yard3060','2027-01-01')"
        )
        conn.executemany(
            "INSERT INTO workers(id,employee_id,full_name,site_id,hire_date) "
            "VALUES(?,?,?,?,?)",
            [
                (1, "A3060", "Ann3060", 1, "2026-06-01"),
                (2, "B3060", "Bob3060", 1, "2026-06-01"),
                (3, "C3060", "Cat3060", 1, "2026-06-01"),
                (4, "D3060", "Dan3060", 1, "2026-06-01"),
            ],
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[object, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def upload(self, path: str, text: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            path,
            {"encoding": "utf-8"},
            files={"file": ("import.csv", text.encode())},
        )
        return status, body

    def test_five_imports_corrected_reimport_no_double(self) -> None:
        # Hazards: import, same again, case-variant corrected file.
        status, body = self.upload("/hazards/import", HAZ2)
        self.assertTrue(status.startswith("200"), body[-300:])
        self.assertIn("2 imported", body)
        status, body = self.upload("/hazards/import", HAZ2)
        self.assertTrue(status.startswith("400"), body[-300:])
        self.assertIn("0 imported", body)
        status, body = self.upload("/hazards/import", HAZ_CASE)
        self.assertTrue(status.startswith("400"), body[-300:])
        self.assertIn("0 imported", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM hazard_reports WHERE withdrawn=0"),
            [(2,)],
        )
        status, body = self.upload("/hazards/import", HAZ_NEW)
        self.assertTrue(status.startswith("200"), body[-300:])
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM hazard_reports WHERE withdrawn=0"),
            [(3,)],
        )
        status, _h, body = self.c.post(
            "/hazards",
            {
                "report_id": "nm-3060",
                "kind": "near_miss",
                "site_id": "1",
                "reported_date": "2027-01-08",
                "reporter": "",
                "location": "Bay 3",
                "description": "Load swung again",
                "immediate_action": "Taped off",
            },
        )
        self.assertIn("already recorded", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM hazard_reports WHERE withdrawn=0"),
            [(3,)],
        )

        # Equipment: same shape.
        status, body = self.upload("/equipment/import", EQ2)
        self.assertTrue(status.startswith("200"), body[-300:])
        status, body = self.upload("/equipment/import", EQ_CASE)
        self.assertTrue(status.startswith("400"), body[-300:])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_items"), [(2,)])
        status, body = self.upload("/equipment/import", EQ_DIRTY)
        self.assertTrue(status.startswith("400"), body[-300:])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_items"), [(2,)])
        status, body = self.upload("/equipment/import", EQ_NEW)
        self.assertTrue(status.startswith("200"), body[-300:])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_items"), [(3,)])

        # Chemicals: same shape; SDS missing counts by hand.
        status, body = self.upload("/chemicals/import", CHEM2)
        self.assertTrue(status.startswith(("200", "303")), body[-300:])
        status, body = self.upload("/chemicals/import", CHEM_CASE)
        self.assertTrue(status.startswith("400"), body[-300:])
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*), SUM(sds_data IS NULL) FROM chemicals "
                "WHERE status='present'"
            ),
            [(2, 2)],
        )
        status, body = self.upload("/chemicals/import", CHEM_NEW)
        self.assertTrue(status.startswith(("200", "303")), body[-300:])
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*), SUM(sds_data IS NULL) FROM chemicals "
                "WHERE status='present'"
            ),
            [(3, 3)],
        )

        # Toolbox from the screen: 3 of 4 present, Dan missing.
        status, _h, body = self.c.post(
            "/toolbox",
            {
                "site_id": "1",
                "talk_date": "2027-01-06",
                "topic": "Ladder safety3060",
                "presenter": "Nadia3060",
                "notes": "Three points",
                "attendee_1": "1",
                "attendee_2": "1",
                "attendee_3": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), body[-300:])
        status, _h, body = self.c.request("GET", "/toolbox")
        self.assertIn("Present 3 of 4 (75.00%); missing 1", body)
        talk_pk = int(str(self.sql("SELECT id FROM toolbox_talks")[0][0]))
        status, _h, body = self.c.request("GET", f"/toolbox/{talk_pk}")
        self.assertIn("Dan3060", body)

        # JHA from the screen: 2 steps, review, sign.
        status, _h, body = self.c.post(
            "/jha",
            {
                "jha_id": "JHA-3060",
                "site_id": "1",
                "task": "Deck pour3060",
                "location": "Level 3",
                "prepared_by": "Dina3060",
                "prepared_date": "2027-01-04",
                "review_due_date": "2027-04-10",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), body[-300:])
        pk = int(str(self.sql("SELECT id FROM job_hazard_analyses")[0][0]))
        for step, hazard, kind in (
            ("Work at edge", "Fall", "engineering"),
            ("Screed", "Skin contact", "ppe"),
        ):
            status, _h, body = self.c.post(
                f"/jha/{pk}",
                {
                    "form": "add_step",
                    "step": step,
                    "hazard": hazard,
                    "control_kind": kind,
                    "controls": "Guardrail and gloves",
                    "responsible": "Foreman3060",
                },
            )
            self.assertTrue(status.startswith(("200", "303")), body[-300:])
        for fields in (
            {
                "form": "review",
                "reviewer": "Rana3060",
                "review_date": "2027-01-06",
                "review_notes": "Walked it",
            },
            {"form": "sign", "signer": "Omar3060", "sign_date": "2027-01-07"},
        ):
            status, _h, body = self.c.post(f"/jha/{pk}", fields)
            self.assertTrue(status.startswith(("200", "303")), body[-300:])
        self.assertEqual(
            self.sql("SELECT status FROM job_hazard_analyses"), [("signed",)]
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM jha_steps"), [(2,)])
