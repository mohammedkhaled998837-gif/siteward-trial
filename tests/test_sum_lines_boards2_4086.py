"""Board printed lines must sum to the printed total (slice C).

Hand calculations:
1. Site board: 1 operating site, log arrangement unchosen, so
   own log 0 + shared log 0 + unchosen 1 = operating 1, in the
   header and as the CSV log_arrangement value.
2. Treatment facility: 1 live case both ER and inpatient, so
   ER 1 + inpatient 1 - both 1 + neither 0 = live 1; the both
   line is labelled overlap / do not add, page and CSV.
3. Muster: expected 10, accounted 8, missing (headcount) 2;
   named accounted 5 + named missing 1 = named entries 6, and
   6 + unnamed gap 4 = expected 10. Named missing + gap (5)
   is not missing (2); both definitions are printed.
4. Chair: 2 chairs, each 1 meeting at the same site, so the
   per-chair site counts are 1 + 1 but distinct sites = 1,
   labelled counted once / do not add, page and CSV header.
5. Hours: the same worker at 2 sites, per-site workers 1 + 1
   but distinct workers = 1, labelled counted once / do not
   add, page and CSV header.
6. PPE: 1 site plus the no-site-recorded row = 2 table rows;
   the header prints sites and rows so they reconcile, and
   the CSV marks the row kind.
7. Rounding is half-up everywhere: 1/160 = 0.625% prints
   0.63% on the SDS, label, and excavation boards, and a lift
   at 1/160 of chart prints highest 0.63% on the crane, lift,
   operator, and lift-director boards (page and CSV).
8. No-asof stubs (certifier, lock owner, lock releaser,
   matrix, ITA) print one component row per counted entity,
   so the header total is the number of printed rows.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"


class SumLinesBoards2_4086Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        self.c.request("GET", "/")  # first request creates the schema
        self.conn = sqlite3.connect(self.db)

    def tearDown(self) -> None:
        self.conn.close()
        os.unlink(self.db)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def csv_rows(self, path: str) -> list[list[str]]:
        return list(csv.reader(io.StringIO(self.get_ok(path))))

    def site(self, name: str, **kw: str) -> int:
        cols = ["name", *kw]
        cur = self.conn.execute(
            f"INSERT INTO sites({','.join(cols)}) VALUES({','.join('?' * len(cols))})",
            (name, *kw.values()),
        )
        self.conn.commit()
        return int(cur.lastrowid or 0)

    def test1_site_board_unchosen_log_line(self) -> None:
        self.site("Alpha4086", opened_date="2026-01-05", log_arrangement="")
        body = self.get_ok(f"/site-board?asof={ASOF}")
        for needle in (
            "operating: 1",
            "own log operating: 0",
            "shared log operating: 0",
            "log arrangement unchosen operating: 1",
        ):
            self.assertIn(needle, body)
        rows = self.csv_rows(f"/site-board.csv?asof={ASOF}")
        col = rows[0].index("log_arrangement")
        self.assertEqual(rows[1][col], "unchosen", rows)

    def test2_treatment_both_overlap_line(self) -> None:
        site_id = self.site("Alpha4086")
        self.conn.execute(
            "INSERT INTO incidents(case_number, employee_name, site_id,"
            " incident_date, description, treatment_facility,"
            " treated_in_er, inpatient) VALUES(?,?,?,?,?,?,?,?)",
            ("C-4086", "Worker4086", site_id, "2027-01-05", "case", "Clinic4086", 1, 1),
        )
        self.conn.commit()
        body = self.get_ok(f"/treatment-facility-board?asof={ASOF}")
        for needle in (
            "live cases: 1",
            "treated in ER: 1",
            "inpatient: 1",
            "neither: 0",
            "both ER and inpatient: 1",
            "do not add",
            "1 both ER and inpatient",
        ):
            self.assertIn(needle, body)
        rows = self.csv_rows(f"/treatment-facility-board.csv?asof={ASOF}")
        col = rows[0].index("both_er_and_inpatient")
        self.assertEqual(rows[1][col], "1", rows)

    def test3_muster_missing_vs_gap_reconciles(self) -> None:
        site_id = self.site("Alpha4086")
        cur = self.conn.execute(
            "INSERT INTO emergency_drills(drill_id, site_id, drill_date,"
            " kind, conducted_by, scenario, assembly_point,"
            " evacuation_seconds, expected_headcount,"
            " accounted_headcount, cadence_days)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (
                "DR-4086",
                site_id,
                "2027-02-01",
                "fire",
                "Lead4086",
                "drill",
                "Gate4086",
                60,
                10,
                8,
                30,
            ),
        )
        drill_pk = int(cur.lastrowid or 0)
        for i in range(5):
            self.conn.execute(
                "INSERT INTO drill_muster(drill_id, person_name,"
                " muster_point, status, counted_by, counted_at)"
                " VALUES(?,?,?,?,?,?)",
                (
                    drill_pk,
                    f"Present{i}4086",
                    "Gate4086",
                    "accounted",
                    "Lead4086",
                    "09:00",
                ),
            )
        self.conn.execute(
            "INSERT INTO drill_muster(drill_id, person_name,"
            " muster_point, status, counted_by, counted_at)"
            " VALUES(?,?,?,?,?,?)",
            (drill_pk, "Missing4086", "Gate4086", "missing", "Lead4086", "09:00"),
        )
        self.conn.commit()
        body = self.get_ok(f"/muster-board?asof={ASOF}")
        for needle in (
            "expected: 10",
            "accounted: 8",
            "missing: 2",
            "named accounted: 5",
            "named missing: 1",
            "named entries: 6",
            "unnamed gap: 4",
            "Missing is expected minus accounted",
            "unnamed gap is expected minus named entries",
        ):
            self.assertIn(needle, body)
        rows = self.csv_rows(f"/muster-board.csv?asof={ASOF}")
        col = rows[0].index("named_entries")
        self.assertEqual(rows[1][col], "6", rows)

    def test4_chair_distinct_sites_do_not_add(self) -> None:
        site_id = self.site("Alpha4086")
        for meeting_id, chair in (("SC-1-4086", "Mona4086"), ("SC-2-4086", "Sara4086")):
            self.conn.execute(
                "INSERT INTO committee_meetings(meeting_id, site_id,"
                " meeting_date, chair, cadence_days) VALUES(?,?,?,?,?)",
                (meeting_id, site_id, "2027-02-01", chair, 30),
            )
        self.conn.commit()
        body = self.get_ok(f"/chair-board?asof={ASOF}")
        for needle in (
            "sites: 1",
            "distinct",
            "counted once",
            "do not add",
            "1 sites touched",
        ):
            self.assertIn(needle, body)
        rows = self.csv_rows(f"/chair-board.csv?asof={ASOF}")
        self.assertTrue(any("do_not_add" in name for name in rows[0]), rows[0])

    def test5_hours_distinct_workers_do_not_add(self) -> None:
        for name in ("Alpha4086", "Beta4086"):
            site_id = self.site(name)
            self.conn.execute(
                "INSERT INTO hours_entries(employee_id, site_id,"
                " period_start, period_end, hours) VALUES(?,?,?,?,?)",
                ("W4086", site_id, "2027-02-01", "2027-02-05", "40"),
            )
        self.conn.commit()
        body = self.get_ok(f"/hours-board?asof={ASOF}")
        for needle in (
            "workers: 1",
            "distinct",
            "counted once",
            "do not add",
            "1 workers at this site",
        ):
            self.assertIn(needle, body)
        rows = self.csv_rows(f"/hours-board.csv?asof={ASOF}")
        self.assertTrue(any("do_not_add" in name for name in rows[0]), rows[0])

    def test6_ppe_sites_and_rows_reconcile(self) -> None:
        self.site("Alpha4086")
        body = self.get_ok(f"/ppe-board?asof={ASOF}")
        for needle in (
            "sites: 1",
            "rows: 2",
            "1 site + 1 no site recorded row",
            "no site recorded",
        ):
            self.assertIn(needle, body)
        stub = self.get_ok("/ppe-board")
        self.assertIn("rows: 2", stub)
        rows = self.csv_rows(f"/ppe-board.csv?asof={ASOF}")
        self.assertEqual(len(rows), 3, rows)  # header + site + no-site
        col = rows[0].index("row_kind")
        self.assertEqual(
            sorted(r[col] for r in rows[1:]),
            ["no site recorded", "site"],
            rows,
        )

    def test7_half_up_rounding_0625(self) -> None:
        site_id = self.site("Alpha4086")
        # 160 present chemicals, 1 with SDS on file and hazard
        # wording entered: 1/160 = 0.625% -> 0.63% half-up.
        self.conn.executemany(
            "INSERT INTO chemicals(site_id, product_identifier,"
            " hazard_wording, work_area, sds_accessible_at, sds_data)"
            " VALUES(?,?,?,?,?,?)",
            [
                (
                    site_id,
                    f"Chem{i}4086",
                    "flammable4086" if i == 0 else "",
                    "Store4086",
                    "Cabinet4086",
                    b"sds4086" if i == 0 else None,
                )
                for i in range(160)
            ],
        )
        # 160 live opened excavations, 1 cleared today.
        self.conn.executemany(
            "INSERT INTO excavations(excavation_id, site_id, location,"
            " depth_feet, protective_system, opened_date)"
            " VALUES(?,?,?,?,?,?)",
            [
                (f"EX-{i}-4086", site_id, "Trench4086", "6", "sloping", "2027-02-01")
                for i in range(160)
            ],
        )
        first = self.conn.execute("SELECT MIN(id) FROM excavations").fetchone()[0]
        self.conn.execute(
            "INSERT INTO excavation_inspections(excavation_pk,"
            " inspected_date, competent_person, result)"
            " VALUES(?,?,?,?)",
            (first, ASOF, "Lead4086", "safe"),
        )
        # One lift at 1/160 of chart = 0.625% -> 0.63%.
        self.conn.execute(
            "INSERT INTO lift_plans(plan_id, site_id, crane,"
            " load_description, load_weight, weight_unit, weight_source,"
            " radius, radius_unit, chart_capacity,"
            " critical_threshold_percent, operator, planned_date,"
            " approved_by, approved_date)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                "LP-4086",
                site_id,
                "Crane4086",
                "beam4086",
                "1",
                "t",
                "weighed4086",
                "10",
                "m",
                "160",
                "75",
                "Omar4086",
                "2027-02-01",
                "Dina4086",
                "2027-02-02",
            ),
        )
        self.conn.commit()
        for path in (
            "/sds-board",
            "/label-board",
            "/excavation-board",
            f"/crane-board?asof={ASOF}",
            f"/lift-board?asof={ASOF}",
            f"/operator-board?asof={ASOF}",
            f"/lift-director-board?asof={ASOF}",
            "/sds-board.csv",
            "/label-board.csv",
            f"/crane-board.csv?asof={ASOF}",
            f"/lift-board.csv?asof={ASOF}",
            f"/operator-board.csv?asof={ASOF}",
            f"/lift-director-board.csv?asof={ASOF}",
        ):
            body = self.get_ok(path)
            self.assertIn("0.63%", body, path)
            self.assertNotIn("0.62%", body, path)

    def test8_no_asof_stubs_print_component_rows(self) -> None:
        alpha = self.site("Alpha4086")
        beta = self.site("Beta4086")
        # Certifiers: Mona4086 twice, Sara4086 once = 2 certifiers.
        for site_id, year, who in (
            (alpha, 2025, "Mona4086"),
            (beta, 2025, "Mona4086"),
            (alpha, 2026, "Sara4086"),
        ):
            self.conn.execute(
                "INSERT INTO annual_summaries(site_id, year, certified_by)"
                " VALUES(?,?,?)",
                (site_id, year, who),
            )
        # Lock owners Mona4086 x2, Karim4086 x1; releasers
        # Mona4086 x1, Sara4086 x1.
        for lock_id, owner, releaser in (
            ("LO-1-4086", "Mona4086", "Mona4086"),
            ("LO-2-4086", "Mona4086", "Sara4086"),
            ("LO-3-4086", "Karim4086", ""),
        ):
            self.conn.execute(
                "INSERT INTO loto_entries(lock_id, site_id, equipment,"
                " energy_source, isolation_point, device_kind,"
                " applied_by, applied_at, work_task, released_by)"
                " VALUES(?,?,?,?,?,?,?,?,?,?)",
                (
                    lock_id,
                    alpha,
                    "Pump4086",
                    "electric4086",
                    "Breaker4086",
                    "lock4086",
                    owner,
                    "2027-02-01 08:00",
                    "repair4086",
                    releaser,
                ),
            )
        # Matrix: 2 live topics, 3 workers.
        for req_id, topic in (("REQ-1-4086", "Fall4086"), ("REQ-2-4086", "Loto4086")):
            self.conn.execute(
                "INSERT INTO training_requirements(requirement_id, topic,"
                " interval_days, basis, decided_by) VALUES(?,?,?,?,?)",
                (req_id, topic, 365, "plan4086", "Lead4086"),
            )
        for i in range(3):
            self.conn.execute(
                "INSERT INTO workers(employee_id, full_name, site_id) VALUES(?,?,?)",
                (f"W{i}4086", f"Worker{i}4086", alpha),
            )
        self.conn.commit()

        body = self.get_ok("/certifier-board")
        for needle in (
            "certifiers: 2",
            "Mona4086",
            "Sara4086",
            "2 summaries recorded",
            "1 summaries recorded",
        ):
            self.assertIn(needle, body)
        body = self.get_ok("/lock-owner-board")
        for needle in (
            "owners: 2",
            "Mona4086",
            "Karim4086",
            "2 entries recorded",
            "1 entries recorded",
        ):
            self.assertIn(needle, body)
        body = self.get_ok("/lock-releaser-board")
        for needle in ("releasers: 2", "Mona4086", "Sara4086", "1 releases recorded"):
            self.assertIn(needle, body)
        body = self.get_ok("/matrix-board")
        for needle in ("topics: 2", "workers: 3", "Fall4086", "Loto4086", "do not add"):
            self.assertIn(needle, body)
        body = self.get_ok("/ita-board")
        for needle in ("sites: 2", "Alpha4086", "Beta4086"):
            self.assertIn(needle, body)


if __name__ == "__main__":
    unittest.main()
