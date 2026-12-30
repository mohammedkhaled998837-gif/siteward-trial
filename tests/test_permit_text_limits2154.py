"""Permit text limits: screen issue and CSV import share one guard.

Hand calc: permit_id/location/issued_by limit 300 (301 refused,
300 records); workers/controls/close_note limit 10000 (10001
refused, 10000 records). Stored permits at the end = boundary +
ordinary = 2; every over-limit row stores 0.
"""

from datetime import date

from siteward.importing import parse_permits
from tests.test_training_permits import TrainingPermitsBase

HEADER = (
    "permit_id,type,site,location,company_id,issued_by,starts_at,"
    "ends_at,state,workers,controls,closed_at,close_note\n"
)


def _row(
    pid="P2154A",
    location="Panel DB-9",
    issued_by="Mina",
    workers="W08",
    controls="lock L-9 applied",
    state="open",
    closed_at="",
    close_note="",
):
    return (
        f"{pid},electrical,Riverside Tower,{location},OWN,{issued_by},"
        f"2027-05-03T08:00,2027-05-03T16:00,{state},{workers},"
        f"{controls},{closed_at},{close_note}\n"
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


class PermitTextLimitTests(TrainingPermitsBase):
    def test_over_limit_fields_refused_by_line(self):
        cases = [
            (_row(pid="P" * 301), "permit_id", "301", "300"),
            (_row(location="L" * 301), "location", "301", "300"),
            (_row(issued_by="I" * 301), "issued_by", "301", "300"),
            (_row(workers="W" * 10001), "workers", "10001", "10000"),
            (_row(controls="C" * 10001), "controls", "10001", "10000"),
            (
                _row(
                    state="closed",
                    closed_at="2027-05-03T17:00",
                    close_note="N" * 10001,
                ),
                "close_note",
                "10001",
                "10000",
            ),
        ]
        for row, field, length, limit in cases:
            with self.subTest(field=field):
                rows, errors, _d = _parse(row)
                self.assertEqual(rows, [])
                self.assertTrue(
                    any(field in e and length in e and limit in e for e in errors),
                    errors,
                )

    def test_boundary_and_ordinary_rows_import_whole(self):
        rows, errors, _d = _parse(
            _row(
                pid="P" * 300,
                location="L" * 300,
                issued_by="I" * 300,
                controls="C" * 10000,
            ),
            _row(pid="P2154B"),
        )
        self.assertEqual(errors, [])
        self.assertEqual(len(rows), 2)
        self.assertEqual(len(rows[0]["permit_id"]), 300)
        self.assertEqual(len(rows[0]["location"]), 300)
        self.assertEqual(len(rows[0]["issued_by"]), 300)
        self.assertEqual(len(rows[0]["controls"]), 10000)

    def test_screen_issue_over_limit_controls_stores_nothing(self):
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
                "permit_id": "P2154C",
                "type": "electrical",
                "site": "Riverside Tower",
                "location": "Panel DB-9",
                "company_id": "OWN",
                "issued_by": "Mina",
                "starts_at": "2027-05-03T08:00",
                "ends_at": "2027-05-03T16:00",
                "workers": "W08",
                "controls": "C" * 10001,
            },
        )
        self.assertIn("controls", body)
        self.assertIn("10001", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE permit_id='P2154C'"),
            [(0,)],
        )
