"""Day counts are plain whole numbers, like every other count.

int() accepts "1_0" and "+3" and stores 10 and 3, so the incident
form accepted alternate spellings that the site, settings and time
fields already refuse by name. Both day fields must go through the
one canonical whole-number guard: digits only, Arabic-Indic digits
read and stored canonically, anything else refused by name with
nothing saved.
"""

from tests.test_quarter_month import QuarterBase
from tests.test_superscript_whole_numbers import SETTINGS


class DaysAwayPlainNumber(QuarterBase):
    def setUp(self):
        super().setUp()
        self.c.post("/settings", SETTINGS)
        self.make_site("Plain Days Site")

    def incident(self, description, **extra):
        fields = {
            "employee_name": "Worker Plain",
            "site_id": "1",
            "incident_date": "2027-03-10",
            "learned_date": "2027-03-11",
            "description": description,
            "new_case": "1",
            "work_related": "1",
            "days_away": "3",
            "restriction_days": "0",
            "case_type": "injury",
            "medical_beyond_first_aid": "1",
        }
        fields.update(extra)
        return self.c.post("/incidents/new", fields)

    def test_alternate_spellings_refused_named_nothing_saved(self):
        for field, label in (
            ("days_away", "Days away"),
            ("restriction_days", "Restriction days"),
        ):
            for raw in ("1_0", "+3", "²", "-1", "1.5", "1e1"):
                status, _h, body = self.incident(f"plain {field} {raw}", **{field: raw})
                self.assertFalse(status.startswith("500"), (field, raw, status))
                self.assertTrue(status.startswith("200"), (field, raw, status))
                self.assertIn(label, body)
                self.assertIn(raw, body)
                self.assertIn("whole number", body)
                self.assertIn("nothing was saved", body.lower())
        self.assertEqual(self.sql("SELECT count(*) FROM incidents"), [(0,)])

    def test_arabic_digits_stored_canonical(self):
        status, _h, _b = self.incident(
            "arabic day counts", days_away="١٠", restricted="1", restriction_days="٣"
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT days_away, restriction_days FROM incidents"), [(10, 3)]
        )

    def test_plain_digits_still_saved(self):
        status, _h, _b = self.incident(
            "plain day counts", days_away="0", restriction_days="0"
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT days_away, restriction_days FROM incidents"), [(0, 0)]
        )
