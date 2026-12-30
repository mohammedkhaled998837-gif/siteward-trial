"""Permit issue trailing control characters refused by name.

Hand calc: permit_id ending VT, location ending FF, issued_by
starting NEL, workers ending VT and controls ending NEL are each
refused naming the field and the U+ code, permits stay 0. A clean
permit (Arabic location, tab in issued-by, two-line controls)
issues, permits 1, stored whole.
"""

from tests.test_training_permits import TrainingPermitsBase


class PermitIssueTrailingControlCharTests(TrainingPermitsBase):
    def setUp(self) -> None:
        super().setUp()
        # Permits name companies that must already exist.
        status, _h, body = self.c.post(
            "/companies",
            {
                "name": "OWN",
                "kind": "own",
                "contact": "OWN contact",
                "scope": "own work",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))

    def issue(self, **over: str) -> tuple[str, str]:
        form = {
            "permit_id": "P2404",
            "type": "electrical",
            "site": "Riverside Tower",
            "location": "Panel DB-9",
            "company_id": "OWN",
            "issued_by": "Mina",
            "starts_at": "2027-05-03T08:00",
            "ends_at": "2027-05-03T16:00",
            "workers": "W08",
            "controls": "lock L-9 applied",
        }
        form.update(over)
        status, _h, body = self.c.post("/permits", form)
        return status, body

    def rows(self) -> list[tuple[str, str, str, str]]:
        found = self.sql("SELECT permit_id, location, issued_by, controls FROM permits")
        return [(str(a), str(b), str(c), str(d)) for a, b, c, d in found]

    def test_trailing_control_characters_refused_nothing_saved(
        self,
    ) -> None:
        for over, field, code in (
            ({"permit_id": "P2404\x0b"}, "permit_id", "U+000B"),
            ({"location": "Panel2404\x0c"}, "location", "U+000C"),
            ({"issued_by": "\x85Mina2404"}, "issued_by", "U+0085"),
            ({"workers": "W08\x0b"}, "workers", "U+000B"),
            ({"controls": "lock2404\x85"}, "controls", "U+0085"),
        ):
            status, body = self.issue(**over)
            self.assertTrue(status.startswith("200"), status)
            self.assertIn(field, body)
            self.assertIn(code, body)
            self.assertEqual(self.rows(), [])

    def test_clean_permit_issues_whole(self) -> None:
        status, _body = self.issue(
            location="لوحة DB-9",
            issued_by="Mina\tHaddad",
            controls="lock L-9 applied\ntag on panel",
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.rows(),
            [("P2404", "لوحة DB-9", "Mina\tHaddad", "lock L-9 applied\ntag on panel")],
        )


if __name__ == "__main__":
    import unittest

    unittest.main()
