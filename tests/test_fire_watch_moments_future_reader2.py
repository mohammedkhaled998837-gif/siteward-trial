"""Fire watch moments after today are refused.

Hand expectation first (today 2027-04-15, month closing): hot work
typed as ended tomorrow 2027-04-16 10:00 -- the usual one-day typo
-- has not ended yet, so no watch is logged: refused naming
work_ended_at and today, fire_watches exactly 0. The same log
ended today 2027-04-15 10:00 with a manager-entered 60 minutes
records once, watch until 11:00. Correcting work_ended_at to
tomorrow is refused and the stored moment stays 2027-04-15 10:00.
A check typed 2027-04-16 10:15 is refused naming checked_at and
today, checks exactly 0; a clear check today 10:15 records,
standing checks 1. Sign-off typed 2027-04-16 11:05 is refused
naming completed_at and today and the watch stays unsigned;
sign-off today 11:05 records, completed exactly that moment.
"""

from tests.test_fire_watch2982 import FireWatch2982Tests


class FireWatchMomentsFutureReader2Tests(FireWatch2982Tests):
    def test_tomorrow_moments_refused_today_accepted(self) -> None:
        self.post_ok(
            "/companies",
            {
                "name": "OWN2982",
                "kind": "own",
                "contact": "c-reader2",
                "scope": "site work",
            },
        )
        self.issue("HW1-READER2", "hot_work", "2027-04-15T10:00")
        watch = {
            "permit_id": "HW1-READER2",
            "watcher": "MonaReader2",
            "watch_minutes": "60",
        }
        self.post_refused(
            "/fire-watch",
            dict(watch, work_ended_at="2027-04-16 10:00"),
            "work_ended_at 2027-04-16 is after today (2027-04-15)",
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM fire_watches"), [(0,)])

        self.post_ok("/fire-watch", dict(watch, work_ended_at="2027-04-15 10:00"))
        fw = self.sql("SELECT id FROM fire_watches")[0][0]
        detail = f"/fire-watch/{fw}"
        self.assertIn("2027-04-15 11:00", self.get_ok(detail))

        self.post_refused(
            detail,
            {
                "form": "correct",
                "watcher": "MonaReader2",
                "work_ended_at": "2027-04-16 10:00",
                "watch_minutes": "60",
                "reason": "typed a day late",
                "actor": "LaylaReader2",
                "event_date": "2027-04-15",
            },
            "work_ended_at 2027-04-16 is after today (2027-04-15)",
        )
        self.assertEqual(
            self.sql("SELECT work_ended_at FROM fire_watches"),
            [("2027-04-15 10:00",)],
        )

        check = {
            "form": "record_check",
            "checked_by": "MonaReader2",
            "result": "clear",
            "note": "",
        }
        self.post_refused(
            detail,
            dict(check, checked_at="2027-04-16 10:15"),
            "checked_at 2027-04-16 is after today (2027-04-15)",
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM fire_watch_checks"), [(0,)])
        self.post_ok(detail, dict(check, checked_at="2027-04-15 10:15"))
        self.assertIn("standing checks: 1", self.get_ok(detail))

        complete = {"form": "complete", "completed_by": "MonaReader2"}
        self.post_refused(
            detail,
            dict(complete, completed_at="2027-04-16 11:05"),
            "completed_at 2027-04-16 is after today (2027-04-15)",
        )
        self.assertEqual(self.sql("SELECT completed_at FROM fire_watches"), [("",)])
        self.post_ok(detail, dict(complete, completed_at="2027-04-15 11:05"))
        self.assertEqual(
            self.sql("SELECT completed_at FROM fire_watches"),
            [("2027-04-15 11:05",)],
        )
