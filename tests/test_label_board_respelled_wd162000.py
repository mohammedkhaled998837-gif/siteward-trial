"""Label board counts a respelled work area once.

Hand calculation first (today 2027-01-11): Site A162000, area
"Store 162000" Solvent162000 wording entered; same area respelled
"store  162000" Paint162000 wording missing; area "Yard162000"
Glue162000 wording entered. Present 3, entered 2, missing 1,
share 66.67%, work areas 2; Store present 2, entered 1, missing 1,
share 50.00%. CSV header + 2 rows, present sum 3, first spelling
once. Correcting Paint162000 wording: entered 3, missing 0,
100.00%, areas still 2.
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
from tests.test_label_board3320 import SITE


class LabelBoardRespelledWd162000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post("/sites", {"name": "Site A162000", **SITE})
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.add("Solvent162000", "Store 162000", "Flammable liquid")
        self.add("Paint162000", "store  162000", "")
        self.add("Glue162000", "Yard162000", "Flammable liquid")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def add(self, product: str, area: str, wording: str) -> None:
        status, _h, body = self.c.post(
            "/chemicals",
            {
                "site_id": "1",
                "product_identifier": product,
                "manufacturer": "Acme162000",
                "hazard_wording": wording,
                "work_area": area,
                "quantity": "1",
                "unit": "L",
                "sds_revision_date": "",
                "sds_accessible_at": "",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_respelled_area_counted_once(self) -> None:
        body = self.get_ok("/label-board")
        self.assertIn("Present: 3", body)
        self.assertIn("hazard wording entered: 2", body)
        self.assertIn("hazard wording missing: 1", body)
        self.assertIn("66.67%", body)
        self.assertIn("work areas: 2", body)
        self.assertIn("Store 162000 (2 present", body)
        self.assertIn("50.00%", body)
        self.assertEqual(body.count("Store 162000"), 1)

        rows = list(csv.reader(io.StringIO(self.get_ok("/label-board.csv"))))
        self.assertEqual(len(rows), 3)  # header + 2 work areas
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        self.assertEqual([r[1] for r in rows[1:]].count("Store 162000"), 1)

        conn = sqlite3.connect(self.db)
        paint = conn.execute(
            "SELECT id FROM chemicals WHERE product_identifier='Paint162000'"
        ).fetchone()[0]
        conn.close()
        status, _h, resp = self.c.post(
            f"/chemicals/{paint}/correct",
            {
                "product_identifier": "Paint162000",
                "manufacturer": "Acme162000",
                "hazard_wording": "May cause drowsiness",
                "work_area": "store  162000",
                "quantity": "1",
                "unit": "L",
                "sds_accessible_at": "",
                "reason": "Label wording copied162000",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, resp[-300:]))
        body = self.get_ok("/label-board")
        self.assertIn("hazard wording entered: 3", body)
        self.assertIn("hazard wording missing: 0", body)
        self.assertIn("100.00%", body)
        self.assertIn("work areas: 2", body)
