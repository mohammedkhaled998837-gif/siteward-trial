"""Permit window typo guard: ends 2099 must not read valid for decades.

Hand calc: 2026-01-05 -> 2099-01-05 is 73 years, refused by name;
2026-01-05 -> 2028-01-05 is 2 years, accepted; a start in 2099 is
more than ten years ahead of 2027-04-15, refused by name.
"""

from datetime import date

from siteward.importing import parse_permits
from tests.test_training_permits import TrainingPermitsBase

HEADER = (
    "permit_id,type,site,location,company_id,issued_by,starts_at,"
    "ends_at,state,workers,controls,closed_at,close_note\n"
)


def _row(pid, starts, ends):
    return (
        f"{pid},electrical,Riverside Tower,Panel DB-9,OWN,Mina,"
        f"{starts},{ends},open,W08,lock L-9 applied,,\n"
    )


def _parse(*rows):
    return parse_permits(
        HEADER + "".join(rows),
        existing_ids=[],
        crane_expiry={},
        site_names=["Riverside Tower"],
        company_refs={"OWN": "OWN"},
        worker_ids=["W08"],
        today=date(2027, 4, 15),
    )


class PermitHorizonTests(TrainingPermitsBase):
    def test_window_over_ten_years_refused_by_name(self):
        rows, errors, _d = _parse(
            _row("P2081A", "2026-01-05T08:00", "2099-01-05T16:00")
        )
        self.assertEqual(rows, [])
        self.assertTrue(
            any("ends_at" in e and "ten years" in e for e in errors), errors
        )

    def test_two_year_window_accepted(self):
        rows, errors, _d = _parse(
            _row("P2081B", "2026-01-05T08:00", "2028-01-05T16:00")
        )
        self.assertEqual(errors, [])
        self.assertEqual(len(rows), 1)

    def test_start_more_than_ten_years_ahead_refused_by_name(self):
        rows, errors, _d = _parse(
            _row("P2081C", "2099-01-05T08:00", "2099-01-05T16:00")
        )
        self.assertEqual(rows, [])
        self.assertTrue(
            any("starts_at" in e and "ten years" in e for e in errors), errors
        )

    def test_screen_issue_wrong_year_stores_nothing(self):
        self.c.post(
            "/companies",
            {
                "name": "OWN",
                "kind": "own",
                "contact": "OWN contact",
                "scope": "site work",
            },
        )
        _s, _h, body = self.c.post(
            "/permits",
            {
                "permit_id": "P2081D",
                "type": "electrical",
                "site": "Riverside Tower",
                "location": "Panel DB-9",
                "company_id": "OWN",
                "issued_by": "Mina",
                "starts_at": "2027-05-03T08:00",
                "ends_at": "2099-05-03T16:00",
                "workers": "W08",
                "controls": "lock L-9 applied",
            },
        )
        self.assertIn("ten years", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE permit_id='P2081D'"),
            [(0,)],
        )

    def test_horizon_uses_app_today_not_wall_clock(self):
        # App today is 2027-04-15 (QuarterBase), so a start on
        # 2037-03-01 is inside the ten-year horizon and records,
        # on screen and on import alike.
        self.c.post(
            "/companies",
            {
                "name": "OWN",
                "kind": "own",
                "contact": "OWN contact",
                "scope": "site work",
            },
        )
        _s, _h, body = self.c.post(
            "/permits",
            {
                "permit_id": "P2081E",
                "type": "electrical",
                "site": "Riverside Tower",
                "location": "Panel DB-9",
                "company_id": "OWN",
                "issued_by": "Mina",
                "starts_at": "2037-03-01T08:00",
                "ends_at": "2037-03-01T16:00",
                "workers": "W08",
                "controls": "lock L-9 applied",
            },
        )
        self.assertNotIn("ten years", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE permit_id='P2081E'"),
            [(1,)],
        )
        _s, _h, body = self.c.post(
            "/permits/import",
            {"encoding": "utf-8"},
            files={
                "file": (
                    "p.csv",
                    (
                        HEADER
                        + _row(
                            "P2081F", "2037-03-01T08:00", "2037-03-01T16:00"
                        ).replace("Panel DB-9", "Panel DB-10")
                    ).encode(),
                )
            },
        )
        self.assertIn("1 imported", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE permit_id='P2081F'"),
            [(1,)],
        )
