"""A present chemical cannot stand with quantity zero.

Hand numbers first (today 2027-01-11, site opened 2026-12-01):
- Solvent-1540S2 registered quantity 20 L: present rows 1.
- Correcting its quantity 20 -> 0 because the last drum was
  emptied must be refused naming quantity 0 and the Remove
  action; the stored row stays 20 L present, because nothing of
  it is on site any more and the register must not keep counting
  it present (or chasing its SDS) or block a new drum of the
  same product as "already present".
- Registering Paint-1540S2 quantity 0.00 L is refused naming 0;
  present rows stay 1. A CSV row with quantity 0 is refused by
  line and imports 0 rows.
- A removed chemical corrected to quantity 0 while removed
  stands (that is the history of what left), but restoring it
  is refused naming 0 and it stays removed; correcting it back
  to 5 L while removed, then restoring, stands present 5 L.
- Blank quantity (unknown, the standing behaviour) and 0.5 L
  both stand present.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ChemicalZeroQuantityWatchdog1540s2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Chem Site1540S2",
                "street_address": "1 Dock Rd",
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
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def fields(self, **over: str) -> dict[str, str]:
        base = {
            "product_identifier": "Solvent-1540S2",
            "manufacturer": "Acme1540S2",
            "hazard_wording": "Flammable1540S2",
            "work_area": "Store A1540S2",
            "quantity": "20",
            "unit": "L",
            "sds_revision_date": "2026-12-01",
            "sds_accessible_at": "Store office1540S2",
            "container_expiry_date": "",
            "reason": "checked against the SDS1540S2",
        }
        base.update(over)
        return base

    def row(self, product: str) -> tuple[str, str]:
        conn = sqlite3.connect(self.db)
        found = conn.execute(
            "SELECT quantity, status FROM chemicals WHERE product_identifier=?",
            (product,),
        ).fetchone()
        conn.close()
        return (str(found[0]), str(found[1])) if found else ("", "absent")

    def present_count(self) -> int:
        conn = sqlite3.connect(self.db)
        count = conn.execute(
            "SELECT COUNT(*) FROM chemicals WHERE status='present'"
        ).fetchone()[0]
        conn.close()
        return int(count)

    def test_zero_quantity_never_stands_present(self) -> None:
        status, _h, body = self.c.post("/chemicals", {"site_id": "1", **self.fields()})
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.assertEqual(self.present_count(), 1)
        conn = sqlite3.connect(self.db)
        chem_id = conn.execute("SELECT id FROM chemicals").fetchone()[0]
        conn.close()

        # Correct present 20 -> 0: refused, stored stays 20 present.
        status, _h, body = self.c.post(
            f"/chemicals/{chem_id}/correct",
            self.fields(quantity="0", reason="last drum emptied1540S2"),
        )
        self.assertTrue(status.startswith("400"), (status, body[-300:]))
        self.assertIn("quantity 0", str(body))
        self.assertIn("Remove", str(body))
        self.assertEqual(self.row("Solvent-1540S2"), ("20", "present"))

        # Register quantity 0.00: refused, nothing saved.
        status, _h, body = self.c.post(
            "/chemicals",
            {
                "site_id": "1",
                **self.fields(product_identifier="Paint-1540S2", quantity="0.00"),
            },
        )
        self.assertTrue(status.startswith("400"), (status, body[-300:]))
        self.assertIn("quantity 0.00", str(body))
        self.assertEqual(self.row("Paint-1540S2"), ("", "absent"))
        self.assertEqual(self.present_count(), 1)

        # CSV row quantity 0: refused by line, 0 imported.
        csv_text = (
            "site,product_identifier,manufacturer,hazard_wording,"
            "work_area,quantity,unit,sds_revision_date,sds_accessible_at\n"
            "Chem Site1540S2,Glue-1540S2,Acme1540S2,Flammable1540S2,"
            "Store A1540S2,0,L,2026-12-01,Store office1540S2\n"
        )
        status, _h, body = self.c.post(
            "/chemicals/import",
            {"encoding": "utf-8"},
            files={"file": ("zero1540s2.csv", csv_text.encode())},
        )
        self.assertTrue(status.startswith("400"), (status, body[-300:]))
        self.assertIn("quantity 0", str(body))
        self.assertEqual(self.row("Glue-1540S2"), ("", "absent"))

        # Remove, correct to 0 while removed stands, restore refused.
        status, _h, body = self.c.post(
            f"/chemicals/{chem_id}/remove",
            {"removed_date": "2027-01-10", "reason": "used up1540S2"},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        status, _h, body = self.c.post(
            f"/chemicals/{chem_id}/correct",
            self.fields(quantity="0", reason="emptied before removal1540S2"),
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.assertEqual(self.row("Solvent-1540S2"), ("0", "removed"))
        status, _h, body = self.c.post(f"/chemicals/{chem_id}/restore", {})
        self.assertTrue(status.startswith("400"), (status, body[-300:]))
        self.assertIn("quantity 0", str(body))
        self.assertEqual(self.row("Solvent-1540S2"), ("0", "removed"))

        # Correct back to 5 while removed, restore stands present.
        status, _h, body = self.c.post(
            f"/chemicals/{chem_id}/correct",
            self.fields(quantity="5", reason="new drum arrived1540S2"),
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        status, _h, body = self.c.post(f"/chemicals/{chem_id}/restore", {})
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.assertEqual(self.row("Solvent-1540S2"), ("5", "present"))

        # Blank quantity and 0.5 L stand present.
        for product, quantity, unit in (
            ("Resin-1540S2", "", ""),
            ("Primer-1540S2", "0.5", "L"),
        ):
            status, _h, body = self.c.post(
                "/chemicals",
                {
                    "site_id": "1",
                    **self.fields(
                        product_identifier=product,
                        quantity=quantity,
                        unit=unit,
                    ),
                },
            )
            self.assertTrue(
                status.startswith(("200", "303")), (product, status, body[-300:])
            )
            self.assertEqual(self.row(product)[1], "present")
        self.assertEqual(self.present_count(), 3)


if __name__ == "__main__":
    unittest.main()
