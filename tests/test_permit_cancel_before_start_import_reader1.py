"""A permit cancelled before its start imports like it cancels.

Hand expectation: P-R70 starts 2027-05-03T08:00 and rain
called the work off at 2027-05-03T07:30, half an hour before
the start — the screen cancel records exactly that, so the
same row imported from another program records too: 1
imported, state cancelled, closed_at 2027-05-03T07:30. A
permit *closed* at 07:30, before it starts, is still refused
naming closed_at and starts_at, and nothing is stored.
"""

from tests.test_training_permits import TrainingPermitsBase

HEADER = (
    "permit_id,type,site,location,company_id,issued_by,starts_at,"
    "ends_at,state,workers,controls,closed_at,close_note\n"
)


def _row(pid: str, state: str, closed_at: str) -> str:
    return (
        f"{pid},electrical,Riverside Tower,Panel DB-9,OWN,Mina,"
        f"2027-05-03T08:00,2027-05-03T16:00,{state},W08,"
        f"lock L-9 applied,{closed_at},rain called the work off\n"
    )


class PermitCancelBeforeStartImportReader1Tests(TrainingPermitsBase):
    def _import(self, *rows: str) -> str:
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
            "/permits/import",
            {"encoding": "utf-8"},
            files={"file": ("p.csv", (HEADER + "".join(rows)).encode())},
        )
        return body

    def test_cancelled_before_start_imports_closed_before_start_refused(
        self,
    ) -> None:
        body = self._import(_row("P-R70", "cancelled", "2027-05-03T07:30"))
        self.assertIn("1 imported", body)
        self.assertEqual(
            self.sql("SELECT state,closed_at FROM permits WHERE permit_id='P-R70'"),
            [("cancelled", "2027-05-03T07:30")],
        )
        body = self._import(_row("P-R71", "closed", "2027-05-03T07:30"))
        self.assertIn("0 imported", body)
        self.assertIn("closed_at", body)
        self.assertIn("starts_at", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE permit_id='P-R71'"),
            [(0,)],
        )
