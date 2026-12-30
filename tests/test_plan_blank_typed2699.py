"""Blank/control plan month/as-of in the address is refused by name.

A present-but-blank typed value must not be silently replaced by
today, and a whitespace control character must not be trimmed
into the clean month: the manager would read a summary for a
month/date they never chose. Absent values keep the old opening
behaviour, and a named month/date shows as before.
"""

from urllib.parse import quote

from tests.test_inspection_plan import PlanBase


class PlanBlankTypedTests(PlanBase):
    def setUp(self) -> None:
        super().setUp()
        # Hand calc: weekly Mondays in Feb 2027 = 1, 8, 15, 22 -> 4.
        # Today is fixed 2027-04-15 by the base fixture, so a
        # substituted as-of would read 2027-04-15.
        self.assertTrue(self.item()[0].startswith("303"))
        _s, _h, body = self.c.post("/plan/generate", {"month": "2027-02"})
        self.assertIn("4 generated", body)

    def test_blank_month_or_as_of_refused_by_name(self) -> None:
        _s, _h, body = self.c.request("GET", "/plan?month=2027-02&as_of=")
        self.assertIn("As-of date &#x27;&#x27; is blank", body)
        self.assertNotIn("2027-02 as of 2027-04-15", body)
        self.assertNotIn("Planned 4", body)

        _s, _h, body = self.c.request("GET", "/plan?month=&as_of=2027-02-28")
        self.assertIn("Month &#x27;&#x27; is blank", body)
        self.assertNotIn("2027-02 as of 2027-02-28", body)
        self.assertNotIn("Planned 4", body)

        _s, _h, body = self.c.request("GET", "/plan?month=&as_of=")
        self.assertIn("Month &#x27;&#x27; is blank", body)
        self.assertIn("As-of date &#x27;&#x27; is blank", body)
        self.assertNotIn("Planned 4", body)

    def test_control_month_or_as_of_refused_naming_code(self) -> None:
        cases = (
            (
                f"/plan?month={quote(chr(0x0B) + '2027-02')}&as_of=2027-02-28",
                "Month",
                "U+000B",
            ),
            (
                f"/plan?month={quote('2027-02' + chr(0x85))}&as_of=2027-02-28",
                "Month",
                "U+0085",
            ),
            (
                f"/plan?month=2027-02&as_of={quote(chr(0x0C) + '2027-02-28')}",
                "As-of date",
                "U+000C",
            ),
        )
        for path, field, code in cases:
            _s, _h, body = self.c.request("GET", path)
            self.assertIn(field, body)
            self.assertIn(code, body)
            self.assertNotIn("Planned 4", body)

    def test_absent_and_named_still_show(self) -> None:
        _s, _h, body = self.c.request("GET", "/plan")
        self.assertIn("Inspection plan", body)
        self.assertNotIn("is blank", body)
        self.assertNotIn("Planned 4", body)

        _s, _h, body = self.c.request("GET", "/plan?month=2027-02")
        self.assertIn("2027-02 as of 2027-04-15", body)
        self.assertIn("Planned 4", body)

        _s, _h, body = self.c.request("GET", "/plan?month=٢٠٢٧-٠٢&as_of=2027-02-28")
        self.assertIn("2027-02 as of 2027-02-28", body)
        self.assertIn("Planned 4", body)

        _s, _h, body = self.c.request(
            "GET", f"/plan?month={quote(' 2027-02' + chr(9))}&as_of=2027-02-28"
        )
        self.assertIn("2027-02 as of 2027-02-28", body)
        self.assertIn("Planned 4", body)
