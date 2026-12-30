"""Part 4 of 7 of the week1629 full-week scenario.

Move-only split of the former single tests/test_week1629.py:
the hand calculation stays in that module, and Week1629Tests
runs the parts in order on one database, as the single test
method did before the split.
"""


class Week1629Part4Stage:
    def run_week1629_part4(self, incident_id):
        # Same week, lone worker: W1629 alone Thu evening on the
        # manager's 60-minute interval. Hand count: due 19:00 and
        # 20:00, check-in 18:50 meets the first, so as of 20:00
        # met 1, missed 1, not yet due 0.
        worker_pk = self.sql("SELECT id FROM workers WHERE employee_id='W1629'")[0][0]
        self.post_ok(
            "/lone-workers",
            {
                "worker_id": str(worker_pk),
                "site_id": "1",
                "work_date": "2027-01-07",
                "start_time": "18:00",
                "end_time": "20:00",
                "interval_minutes": "60",
                "contact_name": "Week Contact1629",
                "location": "Night gate1629",
                "task": "Gate watch1629",
            },
        )
        lone_pk = self.sql("SELECT id FROM lone_worker_shifts")[0][0]
        self.post_ok(
            f"/lone-workers/{lone_pk}/check-in",
            {
                "checked_at": "2027-01-07T18:50",
                "method": "phone1629",
                "taken_by": "Week Contact1629",
                "note": "",
            },
        )
        status, _h, body = self.c.request("GET", "/lone-workers?as_of=2027-01-07T20:00")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Met 1, missed 1, not yet due 0", body)
        self.assertIn("2027-01-07 20:00", body)
        # Same week on the lone worker board: the shift has ended
        # with no safe return recorded, met 1 of 2 due = 50.00%.
        status, _h, body = self.c.request("GET", "/lone-board?as_of=2027-01-07T20:00")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("ended not returned: 1", body)
        self.assertIn("met 1 of 2 due (50.00%)", body)
        # Same week on the receiver board: Week Contact1629 took
        # the one 18:50 check-in as the shift's named contact, so
        # receivers 1, live 1, as named contact 1, share 100.00%.
        status, _h, body = self.c.request(
            "GET", "/receiver-board?as_of=2027-01-07T20:00"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("receivers: 1", body)
        self.assertIn("live check-ins: 1", body)
        self.assertIn("as named contact: 1", body)
        self.assertIn("100.00%", body)
        # Same week, lockout: pump locked Fri 09:00, released
        # 15:00. Hand count as of 16:00: still locked 0,
        # released 1; as of 12:00 it was still locked, age
        # 180 minutes.
        self.post_ok(
            "/loto",
            {
                "lock_id": "LO-1629",
                "site_id": "1",
                "equipment": "Pump1629",
                "energy_source": "electrical as entered1629",
                "isolation_point": "Disconnect1629",
                "device_kind": "lock",
                "applied_by": "W1629",
                "applied_at": "2027-01-08 09:00",
                "work_task": "Seal1629",
                "notes": "",
            },
        )
        loto_pk = self.sql("SELECT id FROM loto_entries")[0][0]
        status, _h, body = self.c.post(
            "/loto", {"form": "check", "as_of": "2027-01-08 12:00"}
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("still locked: 1", body)
        self.assertIn("180 minutes", body)
        self.post_ok(
            f"/loto/{loto_pk}",
            {
                "form": "release",
                "released_at": "2027-01-08 15:00",
                "released_by": "W1629",
            },
        )
        status, _h, body = self.c.post(
            "/loto", {"form": "check", "as_of": "2027-01-08 16:00"}
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("still locked: 0", body)
        self.assertIn("released: 1", body)
        # Same week on the lockout/tagout board: at 12:00 the pump
        # lock was still on, age 180 minutes, released share
        # 0.00%; at 16:00 released 1, share 100.00%.
        status, _h, body = self.c.request(
            "GET", "/loto-board?as_of=2027-01-08%2012%3A00"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("still locked: 1", body)
        self.assertIn("180 minutes", body)
        self.assertIn("0.00%", body)
        status, _h, body = self.c.request(
            "GET", "/loto-board?as_of=2027-01-08%2016%3A00"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("still locked: 0", body)
        self.assertIn("released: 1", body)
        self.assertIn("100.00%", body)
        # Same week on the lock owner board: W1629 applied
        # LO-1629, so at 12:00 owners 1, still locked 1,
        # released share 0.00%, oldest LO-1629 age 180 minutes;
        # at 16:00 released 1, share 100.00%.
        status, _h, body = self.c.request(
            "GET", "/lock-owner-board?as_of=2027-01-08%2012%3A00"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("owners: 1", body)
        self.assertIn("W1629", body)
        self.assertIn("still locked: 1", body)
        self.assertIn("released share: 0.00%", body)
        self.assertIn("LO-1629", body)
        self.assertIn("180 minutes", body)
        status, _h, body = self.c.request(
            "GET", "/lock-owner-board?as_of=2027-01-08%2016%3A00"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("released: 1", body)
        self.assertIn("released share: 100.00%", body)
        # Same week on the lock releaser board: W1629 released
        # their own LO-1629 at 15:00, so at 16:00 releasers 1,
        # live releases 1, own lock 1, own-lock share 100.00%.
        status, _h, body = self.c.request(
            "GET", "/lock-releaser-board?as_of=2027-01-08%2016%3A00"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("releasers: 1", body)
        self.assertIn("live releases: 1", body)
        self.assertIn("own lock: 1", body)
        self.assertIn("own-lock share: 100.00%", body)
        # Same week, first-aid kit checked complete on the day
        # it was placed; due again today, nothing overdue.
        self.post_ok(
            "/first-aid",
            {
                "kit_id": "FA-1629",
                "site_id": "1",
                "location": "Gate cabin1629",
                "contents": "bandages; gauze; gloves",
                "responsible": "Week Worker1629",
                "placed_date": "2027-01-04",
                "check_interval_days": "7",
                "notes": "Week kit",
            },
        )
        kit_pk = self.sql("SELECT id FROM first_aid_kits")[0][0]
        self.post_ok(
            f"/first-aid/{kit_pk}",
            {
                "form": "check",
                "checked_date": "2027-01-04",
                "checked_by": "Week Worker1629",
                "result": "complete",
                "missing_items": "",
                "notes": "",
            },
        )
        status, _h, body = self.c.request("GET", "/first-aid")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live kits: 1", body)
        self.assertIn("overdue checks: 0", body)
        self.assertIn("incomplete: 0", body)
        self.assertIn("never checked: 0", body)
        self.assertIn("2027-01-11", body)
        # First-aid board at 2027-01-08: the week's kit is the
        # only live kit, due 2027-01-11, in date, share 100%.
        status, _h, body = self.c.request("GET", "/first-aid-board?asof=2027-01-08")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("live: 1", body)
        self.assertIn("overdue: 0", body)
        self.assertIn("in date: 1", body)
        self.assertIn("not-overdue share: 100.00%", body)
        # Kit checker board at 2027-01-08: Week Worker1629
        # checked FA-1629 complete on 2027-01-04.
        status, _h, body = self.c.request("GET", "/kit-checker-board?asof=2027-01-08")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("checkers: 1", body)
        self.assertIn("live checks: 1", body)
        self.assertIn("complete share: 100.00%", body)
        # Same week, hot work: fire watch on the manager's
        # 45 minutes after work ends 15:00, until 15:45.
        self.post_ok(
            "/companies",
            {
                "name": "WeekCo1629",
                "kind": "own",
                "contact": "Week contact1629",
                "scope": "site work",
            },
        )
        self.post_ok(
            "/permits",
            {
                "permit_id": "HW-1629",
                "type": "hot_work",
                "site": "Week Site1629",
                "location": "Welding bay1629",
                "company_id": "WeekCo1629",
                "issued_by": "Nadia1629",
                "starts_at": "2027-01-07T13:00",
                "ends_at": "2027-01-07T15:00",
                "workers": "W1629",
                "controls": "attendant named1629",
                "work_ended_at": "2027-01-07T15:00",
            },
        )
        self.post_ok(
            "/fire-watch",
            {
                "permit_id": "HW-1629",
                "watcher": "Nadia1629",
                "work_ended_at": "2027-01-07 15:00",
                "watch_minutes": "45",
            },
        )
        body = self.post_ok(
            "/fire-watch", {"form": "check", "as_of": "2027-01-07 16:00"}
        )
        self.assertIn("overdue watches: 1", body)
        self.assertIn("15 minutes overdue", body)
        self.assertIn("2027-01-07 15:45", body)
        fw_pk = self.sql("SELECT id FROM fire_watches")[0][0]
        self.post_ok(
            f"/fire-watch/{fw_pk}",
            {
                "form": "record_check",
                "checked_at": "2027-01-07 15:20",
                "checked_by": "Nadia1629",
                "result": "clear",
                "note": "",
            },
        )
        status, _h, body = self.c.request("GET", f"/fire-watch/{fw_pk}")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("standing checks: 1", body)
        self.assertIn("clear: 1", body)
        self.assertIn("20 minutes after work ended", body)
        self.post_ok(
            f"/fire-watch/{fw_pk}",
            {
                "form": "complete",
                "completed_at": "2027-01-07 15:50",
                "completed_by": "Nadia1629",
            },
        )
        body = self.post_ok(
            "/fire-watch", {"form": "check", "as_of": "2027-01-07 16:00"}
        )
        self.assertIn("overdue watches: 0", body)
        self.assertIn("completed: 1", body)
        status, _h, body = self.c.request(
            "GET", "/fire-watch-board?as_of=2027-01-07T16:00"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("watches: 1", body)
        self.assertIn("overdue: 0", body)
        self.assertIn("completed share: 100.00%", body)
        # Fire-watch checker board at 2027-01-07 16:00:
        # Nadia1629 checked HW-1629 clear at 15:20.
        status, _h, body = self.c.request(
            "GET", "/fire-watch-checker-board?as_of=2027-01-07T16:00"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("checkers: 1", body)
        self.assertIn("live checks: 1", body)
        self.assertIn("clear share: 100.00%", body)
        # Same week, watcher board at 2027-01-07 16:00:
        # Nadia1629 watched HW-1629, completed 15:50, so
        # watchers 1, live 1, completed 1, share 100.00%.
        status, _h, body = self.c.request(
            "GET", "/watcher-board?as_of=2027-01-07T16:00"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("watchers: 1", body)
        self.assertIn("live watches: 1", body)
        self.assertIn("completed: 1", body)
        self.assertIn("completed share: 100.00%", body)
        self.assertIn("Nadia1629", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(7,)])
        # Same week, excavation inspected today by the
        # competent person, safe to enter.
        self.post_ok(
            "/excavations",
            {
                "excavation_id": "EX-1629",
                "site_id": "1",
                "location": "Week trench1629",
                "depth_feet": "6",
                "protective_system": "shoring",
                "system_detail": "hydraulic shores",
                "opened_date": "2027-01-08",
                "notes": "Week excavation",
            },
        )
        excavation_pk = self.sql("SELECT id FROM excavations")[0][0]
        self.post_ok(
            f"/excavations/{excavation_pk}",
            {
                "form": "inspect",
                "inspected_date": "2027-01-11",
                "competent_person": "Week Worker1629",
                "result": "safe_to_enter",
                "findings": "",
                "precautions": "",
                "notes": "",
            },
        )
        status, _h, body = self.c.request("GET", "/excavations")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live excavations: 1", body)
        self.assertIn("not inspected today: 0", body)
        self.assertIn("do-not-enter: 0", body)
        self.assertIn("never inspected: 0", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(7,)])
        # Same week, excavation board: EX-1629 was inspected
        # safe today, so the board clears it. Hand count: live
        # opened 1, cleared 1, awaiting 0, do-not-enter 0,
        # cleared share 100.00%.
        status, _h, body = self.c.request("GET", "/excavation-board")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live opened excavations: 1", body)
        self.assertIn("cleared today: 1", body)
        self.assertIn("awaiting today's inspection: 0", body)
        self.assertIn("do-not-enter: 0", body)
        self.assertIn("cleared share: 100.00%", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(7,)])
        # Excavation competent board at 2027-01-11: Week
        # Worker1629 inspected EX-1629 safe that day.
        status, _h, body = self.c.request(
            "GET", "/excavation-competent-board?asof=2027-01-11"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("competent people: 1", body)
        self.assertIn("live inspections: 1", body)
        self.assertIn("safe share: 100.00%", body)
        # Same week, scaffold tag: erected Mon 2027-01-04 on the
        # manager's 7-day interval, pass inspection that day by
        # the named competent person. Hand count: next due
        # 2027-01-11, live 1, overdue 0, do-not-use 0.
        self.post_ok(
            "/scaffolds",
            {
                "tag_id": "SC-1629",
                "site_id": "1",
                "location": "Week elevation1629",
                "description": "Tube and coupler1629",
                "erected_date": "2027-01-04",
                "competent_person": "Week Competent1629",
                "inspection_interval_days": "7",
                "notes": "",
            },
        )
        scaffold_pk = self.sql("SELECT id FROM scaffolds")[0][0]
        self.post_ok(
            f"/scaffolds/{scaffold_pk}",
            {
                "form": "inspect",
                "inspected_date": "2027-01-04",
                "competent_person": "Week Competent1629",
                "result": "pass",
                "findings": "Complete1629",
            },
        )
        status, _h, body = self.c.request("GET", "/scaffolds")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live scaffolds: 1", body)
        self.assertIn("overdue inspections: 0", body)
        self.assertIn("do not use: 0", body)
        self.assertIn("2027-01-11", body)
        # Its printable tag card the same day: due 2027-01-11
        # is today, so the card reads INSPECTION DUE TODAY,
        # live tags 1, in-service share 0.00%.
        status, _h, body = self.c.request("GET", f"/scaffolds/{scaffold_pk}/tag")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("INSPECTION DUE TODAY", body)
        self.assertIn("SC-1629", body)
        status, _h, body = self.c.request("GET", "/scaffold-tags")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live tags: 1", body)
        self.assertIn("0.00%", body)
        # The scaffold board in the same week, read at
        # 2027-01-11: the one scaffold is live and due that
        # day (pass 2027-01-04 + 7), so due today 1, overdue
        # 0, in-service share 0.00%.
        status, _h, body = self.c.request("GET", "/scaffold-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("live scaffolds: 1", body)
        self.assertIn("due today: 1", body)
        self.assertIn("overdue: 0", body)
        self.assertIn("0.00%", body)
        # Scaffold competent person board the same week, read
        # at 2027-01-11: Week Competent1629 made the one live
        # inspection (SC-1629 pass 2027-01-04), share 100.00%.
        status, _h, body = self.c.request(
            "GET", "/scaffold-competent-board?asof=2027-01-11"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("competent persons: 1", body)
        self.assertIn("live inspections: 1", body)
        self.assertIn("pass share: 100.00%", body)
        self.assertIn("Week Competent1629", body)
