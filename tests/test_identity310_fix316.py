"""Task 316: breaker310 defects, fixed test-first.

Hand example: employee_id 'W316-É' (NFC), its NFD spelling and its
lowercase spelling are one person. Roster variants must not create
three workers; March hours 160 imported once must stay 160 (not
3 x 160) when the same period arrives under a variant spelling, and
a later period under a variant lands on the stored ID. Ghost
observation edit/withdraw/restore/reopen must be a named 404, never
a silent 303.
"""

import unicodedata

from tests.test_quarter_month import QuarterBase

NFC = unicodedata.normalize("NFC", "W316-É")
NFD = unicodedata.normalize("NFD", "W316-É")
LOWER = NFC.lower()
HEADER = (
    "employee_id,full_name,job_title,site,hire_date,"
    "employment_type,day_to_day_supervised\n"
)


def roster(emp, name="Same Person316"):
    return HEADER + f"{emp},{name},Carpenter,Yard316,2027-01-01,employee,no\n"


def hours(emp, start, end, amount="160"):
    return (
        "employee_id,site,period_start,period_end,hours_worked\n"
        f"{emp},Yard316,{start},{end},{amount}\n"
    )


class Identity310Tests(QuarterBase):
    def setUp(self):
        super().setUp()
        self.make_site("Yard316")

    def upload(self, kind, text):
        return self.c.post(
            f"/import/{kind}",
            {"encoding": "utf-8"},
            files={"file": (f"{kind}316.csv", text.encode("utf-8"))},
        )

    def test_roster_variants_one_worker(self):
        _s, _h, body = self.upload("roster", roster(NFC))
        self.assertIn("1 added", body)
        for variant in (NFD, LOWER):
            _s, _h, body = self.upload("roster", roster(variant))
            self.assertIn("0 added", body, variant)
        self.assertEqual(self.sql("SELECT employee_id FROM workers"), [(NFC,)])

    def test_roster_variants_in_one_file_duplicate_named(self):
        text = (
            HEADER + f"{NFC},Same Person316,Carpenter,Yard316,2027-01-01,"
            "employee,no\n" + f"{NFD},Same Person316,Carpenter,Yard316,2027-01-01,"
            "employee,no\n" + f"{LOWER},Same Person316,Carpenter,Yard316,2027-01-01,"
            "employee,no\n"
        )
        _s, _h, body = self.upload("roster", text)
        self.assertIn("0 imported", body)
        self.assertIn("duplicated", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(0,)])

    def test_hours_variant_not_triple_counted(self):
        self.upload("roster", roster(NFC))
        _s, _h, body = self.upload("hours", hours(NFC, "2027-03-01", "2027-03-31"))
        self.assertIn("1 row", body)
        for variant in (NFD, LOWER):
            _s, _h, body = self.upload(
                "hours", hours(variant, "2027-03-01", "2027-03-31")
            )
            self.assertIn("0 imported", body, variant)
        self.assertEqual(
            self.sql("SELECT employee_id, hours FROM hours_entries"), [(NFC, "160")]
        )
        # A new period under a variant lands on the stored ID.
        _s, _h, body = self.upload("hours", hours(LOWER, "2027-04-01", "2027-04-30"))
        self.assertIn("1 row", body)
        self.assertEqual(
            self.sql(
                "SELECT employee_id, hours FROM hours_entries ORDER BY period_start"
            ),
            [(NFC, "160"), (NFC, "160")],
        )

    def test_worker_rename_to_variant_of_another_refused(self):
        self.upload("roster", roster(NFC))
        self.upload("roster", roster("W316-02", "Other Person316"))
        site = self.site_id("Yard316")
        status, _h, body = self.c.post(
            "/workers/W316-02",
            {
                "employee_id": LOWER,
                "full_name": "Other Person316",
                "job_title": "Carpenter",
                "site_id": str(site),
                "hire_date": "2027-01-01",
                "employment_type": "employee",
                "day_to_day_supervised": "no",
            },
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("already belongs", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(2,)])

    def test_ghost_observation_named_404(self):
        for verb in ("edit", "withdraw", "restore", "reopen"):
            status, _h, body = self.c.post(
                f"/observations/99999/{verb}",
                {"description": "x", "observed_date": "2027-03-01", "reason": "x"},
            )
            self.assertTrue(status.startswith("404"), (verb, status))
            self.assertIn("not found", body.lower(), verb)
            self.assertIn("99999", body, verb)
