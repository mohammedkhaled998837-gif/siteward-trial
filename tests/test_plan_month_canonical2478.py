"""Plan month in Arabic-Indic digits views the same month, not zero."""

from tests.test_inspection_plan import PlanBase


class PlanMonthCanonical(PlanBase):
    def test_arabic_indic_month_generates_and_views_same_month(self):
        # Hand calc: weekly Mondays in Feb 2027 = 1, 8, 15, 22 -> 4.
        self.assertTrue(self.item()[0].startswith("303"))
        _s, _h, body = self.c.post("/plan/generate", {"month": "٢٠٢٧-٠٢"})
        self.assertIn("4 generated", body)
        _s, _h, body = self.c.request("GET", "/plan?month=٢٠٢٧-٠٢&as_of=2027-02-28")
        self.assertIn("2027-02 as of 2027-02-28", body)
        self.assertIn("Planned 4", body)
        _s, _h, body = self.c.request("GET", "/plan?month=2027-02&as_of=2027-02-28")
        self.assertIn("Planned 4", body)

    def test_malformed_month_refused_by_name_generates_nothing(self):
        self.assertTrue(self.item()[0].startswith("303"))
        for bad in ("2027-2", "next", "2027-13"):
            _s, _h, body = self.c.post("/plan/generate", {"month": bad})
            self.assertIn(bad, body)
            self.assertIn("Nothing was saved", body)
        _s, _h, body = self.c.post("/plan/generate", {"month": "2027-02"})
        self.assertIn("4 generated", body)
