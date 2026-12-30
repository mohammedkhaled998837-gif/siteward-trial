"""Breaker377 permit defects (task 426): permit_id identity
variants, ghost site/company/workers, timezone-aware date-times
500ing, state/closed_at disagreement, close before start.

Scenario dates moved 2032 -> 2027: the actual close/cancel time
now obeys the 366-day recorded-date horizon (today 2027-04-15),
so a simulated 2032 finish is refused as a likely wrong year;
the assertions are unchanged."""

from tests.test_training_permits import TrainingPermitsBase

ZW = "\u200b"
HEADER = (
    "permit_id,type,site,location,company_id,issued_by,"
    "starts_at,ends_at,state,workers,controls,closed_at,"
    "close_note\n"
)


def row(
    pid,
    type_="electrical",
    site="Riverside Tower",
    company="OWN426",
    starts="2027-06-02T08:00",
    ends="2027-06-02T16:00",
    state="open",
    workers="W01",
    controls="lock L-426 applied",
    closed="",
    note="",
):
    return (
        f"{pid},{type_},{site},Panel 426,{company},Mina426,"
        f"{starts},{ends},{state},{workers},{controls},"
        f"{closed},{note}\n"
    )


class Permit377FixTests(TrainingPermitsBase):
    def setUp(self):
        super().setUp()
        # The user chose a 366-day future-date horizon in Settings.
        self.c.post("/settings", {"future_date_horizon_days": "366"})
        status, _h, body = self.c.post(
            "/companies",
            {
                "name": "OWN426",
                "kind": "own",
                "contact": "Layla426",
                "scope": "site work",
            },
        )
        self.assertTrue(status.startswith("303"), body)

    def count(self):
        return self.sql("SELECT COUNT(*) FROM permits")[0][0]

    def upload_permits(self, *rows):
        return self.c.post(
            "/permits/import",
            {"encoding": "utf-8"},
            files={"file": ("p.csv", (HEADER + "".join(rows)).encode())},
        )

    def issue(self, pid, **over):
        form = {
            "permit_id": pid,
            "type": "electrical",
            "site": "Riverside Tower",
            "location": "Panel 426",
            "company_id": "OWN426",
            "issued_by": "Mina426",
            "starts_at": "2027-06-02T08:00",
            "ends_at": "2027-06-02T16:00",
            "workers": "W01",
            "controls": "lock L-426 applied",
        }
        form.update(over)
        return self.c.post("/permits", form)

    def test_permit_id_case_zwsp_variants_refused_named(self):
        status, _h, _b = self.issue("P426")
        self.assertTrue(status.startswith("303"), status)
        for variant in ("p426", "P" + ZW + "426"):
            _s, _h, body = self.issue(variant)
            self.assertIn("P426", body, variant)
            self.assertEqual(self.count(), 1)
        # Variant pair inside one import file: 0 imported, line named.
        _s, _h, body = self.upload_permits(row("P426-A"), row("p426-a", workers="W02"))
        self.assertIn("0 imported", body)
        self.assertIn("Line 3:", body)
        self.assertEqual(self.count(), 1)

    def test_ghost_site_company_workers_refused_named(self):
        _s, _h, body = self.issue(
            "P426-GHOST",
            site="NoSuchSite426",
            company_id="NoSuchCompany426",
            workers="W426-99;Nobody426",
        )
        for ghost in ("NoSuchSite426", "NoSuchCompany426", "W426-99", "Nobody426"):
            self.assertIn(ghost, body)
        self.assertEqual(self.count(), 0)
        # Same on import, with the line number.
        _s, _h, body = self.upload_permits(row("P426-GHOST2", site="NoSuchSite426"))
        self.assertIn("0 imported", body)
        self.assertIn("Line 2:", body)
        self.assertIn("NoSuchSite426", body)
        self.assertEqual(self.count(), 0)
        # Identity variants of real site/company/worker resolve to
        # the stored spellings, never a second ghost row.
        status, _h, body = self.issue(
            "P426-OK",
            site="riverside" + ZW + " tower",
            company_id="own426",
            workers="w01",
        )
        self.assertTrue(status.startswith("303"), body)
        self.assertEqual(
            self.sql("SELECT site, company_id, workers FROM permits"),
            [("Riverside Tower", "OWN426", "W01")],
        )

    def test_timezone_aware_datetimes_refused_named_not_500(self):
        _s, _h, body = self.upload_permits(
            row("P426-TZ", ends="2027-06-02T16:00+02:00")
        )
        self.assertIn("0 imported", body)
        self.assertIn("ends_at", body)
        self.assertEqual(self.count(), 0)
        status, _h, body = self.issue("P426-TZ2", starts_at="2027-06-02T08:00+02:00")
        self.assertFalse(status.startswith("5"), status)
        self.assertIn("starts_at", body)
        self.assertEqual(self.count(), 0)

    def test_state_closed_at_must_agree_on_import(self):
        cases = [
            # closed with no closed_at
            row("P426-C1", state="closed", note="done"),
            # open carrying a closed_at
            row("P426-C2", state="open", closed="2027-06-02T15:00", note="done"),
            # closed before it starts
            row("P426-C3", state="closed", closed="2027-06-01T15:00", note="done"),
            # closed_at not a date-time at all
            row("P426-C4", state="closed", closed="garbage426", note="done"),
        ]
        for text in cases:
            _s, _h, body = self.upload_permits(text)
            self.assertIn("0 imported", body, text)
            self.assertIn("closed_at", body, text)
            self.assertEqual(self.count(), 0)
        # A consistent closed permit imports.
        _s, _h, body = self.upload_permits(
            row("P426-C5", state="closed", closed="2027-06-02T15:00", note="done")
        )
        self.assertIn("1 imported", body)
        self.assertEqual(self.count(), 1)

    def test_screen_close_before_start_refused_cancel_before_ok(self):
        status, _h, _b = self.issue("P426-S1")
        self.assertTrue(status.startswith("303"), status)
        pid = self.sql("SELECT id FROM permits WHERE permit_id='P426-S1'")[0][0]
        _s, _h, body = self.c.post(
            f"/permits/{pid}/close", {"reason": "done", "closed_at": "2027-06-01T15:00"}
        )
        self.assertIn("2027-06-02T08:00", body)
        self.assertEqual(
            self.sql("SELECT state, closed_at FROM permits"), [("open", "")]
        )
        # Tz-aware close is named, never a 500, permit stays open.
        status, _h, body = self.c.post(
            f"/permits/{pid}/close",
            {"reason": "done", "closed_at": "2027-06-02T15:00+02:00"},
        )
        self.assertFalse(status.startswith("5"), status)
        self.assertIn("closed_at", body)
        self.assertEqual(self.sql("SELECT state FROM permits"), [("open",)])
        # Cancelling before the start is legitimate (rain).
        status, _h, _b = self.c.post(
            f"/permits/{pid}/cancel",
            {
                "reason": "cancelled before start, rain",
                "cancelled_at": "2027-06-02T07:30",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT state FROM permits"), [("cancelled",)])

    def test_hot_work_tz_close_and_work_ended_named_not_500(self):
        self.c.post("/settings", {"hot_work_fire_watch_minutes": "30"})
        status, _h, body = self.issue(
            "P426-HW",
            type="hot_work",
            workers="W03",
            controls="fire watch W01",
            work_ended_at="2027-06-02T16:05+02:00",
        )
        self.assertFalse(status.startswith("5"), status)
        self.assertIn("work_ended_at", body)
        self.assertEqual(self.count(), 0)
        status, _h, _b = self.issue(
            "P426-HW",
            type="hot_work",
            workers="W03",
            controls="fire watch W01",
            work_ended_at="2027-06-02T16:05",
        )
        self.assertTrue(status.startswith("303"), status)
        pid = self.sql("SELECT id FROM permits WHERE permit_id='P426-HW'")[0][0]
        status, _h, body = self.c.post(
            f"/permits/{pid}/close",
            {"reason": "done", "closed_at": "2027-06-02T17:00+02:00"},
        )
        self.assertFalse(status.startswith("5"), status)
        self.assertIn("closed_at", body)
        self.assertEqual(self.sql("SELECT state FROM permits"), [("open",)])
        # Naive close after the fire watch (16:05 + 30m) works.
        status, _h, _b = self.c.post(
            f"/permits/{pid}/close", {"reason": "done", "closed_at": "2027-06-02T16:40"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT state FROM permits"), [("closed",)])
