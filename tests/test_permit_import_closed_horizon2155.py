"""Permit import closed_at wrong-year guard.

Hand calc: app today 2027-04-15, +366 days = 2028-04-15 (leap
February 2028 inside the span). A closed permit whose closed_at
is 2028-04-15 imports; 2028-04-16 and 2099-05-02 are refused by
line naming closed_at and the 366-day horizon, nothing stored;
an ordinary past closure imports. Closing on screen already
refuses the same values; import must not be the unguarded door.
"""

from datetime import date

from siteward.importing import parse_permits
from tests.test_training_permits import TrainingPermitsBase

HEADER = (
    "permit_id,type,site,location,company_id,issued_by,starts_at,"
    "ends_at,state,workers,controls,closed_at,close_note\n"
)


def _row(pid, closed_at):
    return (
        f"{pid},electrical,Riverside Tower,Panel DB-9,OWN,Mina,"
        f"2027-04-01T08:00,2027-04-20T16:00,closed,W08,"
        f"lock L-9 applied,{closed_at},done\n"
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
        future_horizon_days=366,
    )


class PermitImportClosedHorizonTests(TrainingPermitsBase):
    def setUp(self):
        super().setUp()
        # The user chose a 366-day future-date horizon in Settings.
        self.c.post("/settings", {"future_date_horizon_days": "366"})

    def test_closed_at_beyond_horizon_refused_by_line(self):
        for pid, closed_at in (
            ("P2155A", "2028-04-16T16:00"),
            ("P2155B", "2099-05-02T16:00"),
        ):
            rows, errors, _d = _parse(_row(pid, closed_at))
            self.assertEqual(rows, [], closed_at)
            self.assertTrue(
                any("Line 2" in e and "closed_at" in e and "366" in e for e in errors),
                errors,
            )

    def test_boundary_and_ordinary_closure_import(self):
        rows, errors, _d = _parse(
            _row("P2155C", "2028-04-15T16:00"),
            _row("P2155D", "2027-04-10T16:00"),
        )
        self.assertEqual(errors, [])
        self.assertEqual(len(rows), 2)

    def test_mixed_file_imports_nothing_over_http(self):
        self.c.post(
            "/companies",
            {
                "name": "OWN",
                "kind": "own",
                "contact": "OWN contact",
                "scope": "site work",
            },
        )
        text = (
            HEADER
            + _row("P2155E", "2027-04-10T16:00")
            + _row("P2155F", "2099-05-02T16:00")
        )
        _s, _h, body = self.c.post(
            "/permits/import",
            {"encoding": "utf-8"},
            files={"file": ("p.csv", text.encode())},
        )
        self.assertIn("0 imported", body)
        self.assertIn("closed_at", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE permit_id LIKE 'P2155%'"),
            [(0,)],
        )
