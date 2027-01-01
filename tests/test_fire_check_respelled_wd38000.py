"""Respelling the checker does not record a fire-watch round twice.

Hand calculation first (today 2027-04-15): work ended 10:00,
watch 60 minutes until 11:00. A clear check at 10:15 by
Mona 38000 stands: standing 1, clear 1. The same moment by
"mona  38000" is the same round and is refused naming
Mona 38000; standing stays 1. Omar38000 at the same moment is a
different checker: standing 2, clear 2, and correcting his name
to "MONA  38000" is refused. Withdrawing the first check leaves
standing 1; re-recording the respelled round stands (withdrawn
does not block): standing 2, withdrawn 1. Restoring the original
is refused naming the standing respelled check; standing stays 2.
"""

from tests.test_fire_watch2982 import FireWatch2982Tests


class FireCheckRespelledWd38000Tests(FireWatch2982Tests):
    def test_respelled_checker_same_round_refused(self) -> None:
        self.post_ok(
            "/companies",
            {
                "name": "OWN2982",
                "kind": "own",
                "contact": "c38000",
                "scope": "site work",
            },
        )
        self.issue("HW1-38000", "hot_work", "2027-04-15T10:00")
        self.post_ok(
            "/fire-watch",
            {
                "permit_id": "HW1-38000",
                "watcher": "Mona 38000",
                "work_ended_at": "2027-04-15 10:00",
                "watch_minutes": "60",
            },
        )
        fw = self.sql("SELECT id FROM fire_watches")[0][0]
        detail = f"/fire-watch/{fw}"

        def check(by: str) -> dict[str, str]:
            return {
                "form": "record_check",
                "checked_at": "2027-04-15 10:15",
                "checked_by": by,
                "result": "clear",
                "note": "",
            }

        self.post_ok(detail, check("Mona 38000"))
        body = self.get_ok(detail)
        self.assertIn("standing checks: 1", body)
        self.assertIn("clear: 1", body)

        self.post_refused(detail, check("mona  38000"), "Mona 38000")
        body = self.get_ok(detail)
        self.assertIn("standing checks: 1", body)

        self.post_ok(detail, check("Omar38000"))
        body = self.get_ok(detail)
        self.assertIn("standing checks: 2", body)
        self.assertIn("clear: 2", body)

        omar = self.sql(
            "SELECT id FROM fire_watch_checks WHERE checked_by='Omar38000'"
        )[0][0]
        self.post_refused(
            detail,
            {
                "form": "correct_check",
                "check_id": str(omar),
                "checked_at": "2027-04-15 10:15",
                "checked_by": "MONA  38000",
                "result": "clear",
                "note": "",
                "reason": "name38000",
                "actor": "Layla38000",
                "event_date": "2027-04-15",
            },
            "Mona 38000",
        )
        self.assertEqual(
            self.sql("SELECT checked_by FROM fire_watch_checks WHERE id=?", (omar,)),
            [("Omar38000",)],
        )

        first = self.sql(
            "SELECT id FROM fire_watch_checks WHERE checked_by='Mona 38000'"
        )[0][0]
        reason = {
            "check_id": str(first),
            "reason": "entered twice38000",
            "actor": "Layla38000",
            "event_date": "2027-04-15",
        }
        self.post_ok(detail, {"form": "withdraw_check", **reason})
        body = self.get_ok(detail)
        self.assertIn("standing checks: 1", body)

        self.post_ok(detail, check("mona  38000"))
        body = self.get_ok(detail)
        self.assertIn("standing checks: 2", body)

        self.post_refused(detail, {"form": "restore_check", **reason}, "mona  38000")
        body = self.get_ok(detail)
        self.assertIn("standing checks: 2", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM fire_watch_checks WHERE withdrawn=1"),
            [(1,)],
        )
