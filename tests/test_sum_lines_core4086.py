"""Printed lines sum to printed totals (core reports).

Hand numbers:
1. 100h 2026-03-15..04-15 (32d), allocation not chosen: each
   quarter partial-overlaps so Q1..Q4 allocated 0, annual fully
   contains it so annual 100; difference line must be 100h/0/0.
2. Owner site=02: site 2 has 7200h in Apr 2027, combined must be
   7200 (not 0) and equal the companies main total 7200.
3. G case days_away=10 restriction=5: ITA dafw/djtr 0/0, so K=0
   L=0 in summary/period/case/300 row. H case 10/5 gives K10 L5;
   I case 0/5 gives K0 L5. Together K=10, L=10.
4. 100h Mar15-Apr15 in March: 17/32 inside = 53.125 unallocated,
   15/32 outside = 46.875, allocated 0; 0+53.125+46.875=100.
   Notice prints 2dp parts summing to the total: 53.12+46.88.
   310h Jan1-31 in Jan10-20: 11/31 inside = 110 unallocated,
   200 outside, allocated 0; sum 310. Notice even though the
   entry does not cross a month.
5. Company id2 named '2' with one permit company_id='2': counted
   once (name match wins), not 2. One GhostCo permit is unmatched,
   so the unassigned row shows. Subtotal labelled do-not-add.
6/7. Owner CSV: plan planned 6 = on_time1+late1+missed1+overdue1
   +not_yet1+cancelled1 (+event1 subset); inspections done1 +
   still_planned1 = denominator2; workers own1+sub1+unassigned1
   = main3, subtotal workers1; one M1 case.
8. ITA check: 2 data rows read, 1 malformed excluded, column
   counts cover 1 row; 1+1=2.
9. Orphan hours 1234567.89 + 0.11 = 1234568.00 exactly.
10. Shared-log 300A imported hours: main 1000 + shared 250 = 1250.
11. Event-triggered 1 is a subset of planned 6, not a 7th line.
"""

import csv
import io
import json
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from siteward import forms as formlib
from siteward import rules, store
from siteward.ita_check import check_ita_file
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ROOT = Path(__file__).resolve().parent.parent


class SumLinesCoreTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 5, 3)))
        store.connect(self.db).close()  # creates the schema
        conn = self.conn()
        for key, value in (
            ("company_name", "Core Co"),
            ("trir_numerator", "HIJ"),
            ("safety_manager_name", "Manager One"),
        ):
            conn.execute(
                "INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)", (key, value)
            )
        conn.commit()
        conn.close()

    def tearDown(self):
        os.unlink(self.db)

    def conn(self):
        conn = sqlite3.connect(self.db)
        conn.row_factory = sqlite3.Row
        return conn

    def site(self, name, **over):
        fields = {
            "street_address": "1 Yard Rd",
            "city": "Springfield",
            "state": "IL",
            "zip": "62701",
            "naics_code": "236220",
            "industry_description": "Construction",
            "ein_number": "123456789",
            "size_code": "21",
            "establishment_type": "1",
            "opened_date": "2026-01-01",
            "log_arrangement": "own_log",
            "shared_log_with": "",
        }
        fields.update(over)
        conn = self.conn()
        cols = ",".join(fields)
        cur = conn.execute(
            f"INSERT INTO sites(name,{cols}) VALUES(?,{','.join('?' * len(fields))})",
            (name, *fields.values()),
        )
        conn.commit()
        conn.close()
        return cur.lastrowid

    def hours(self, site_id, start, end, amount, employee=""):
        conn = self.conn()
        conn.execute(
            "INSERT INTO hours_entries(employee_id,site_id,period_start,"
            "period_end,hours) VALUES(?,?,?,?,?)",
            (employee, site_id, start, end, str(amount)),
        )
        conn.commit()
        conn.close()

    def case(self, site_id, outcome, days_away=0, restriction=0, when="2027-04-10"):
        conn = self.conn()
        conn.execute(
            "INSERT INTO incidents(case_number,employee_name,site_id,"
            "incident_date,location,description,body_part,object_substance,"
            "case_type,decided,recordable,outcome,days_away,restriction_days,"
            "death,date_of_death,job_title,date_of_birth,hire_date,sex,"
            "nar_before,nar_what_happened,nar_injury) VALUES(?,?,?,?,?,"
            "'case','arm','tool','injury',1,1,?,?,?,?,?,'Worker',"
            "'1990-01-01','2020-01-01','M','a','b','c')",
            (
                f"C-{outcome}-{days_away}-{restriction}",
                "Worker One",
                site_id,
                when,
                "Yard",
                outcome,
                days_away,
                restriction,
                1 if outcome == "G" else 0,
                when if outcome == "G" else "",
            ),
        )
        conn.commit()
        conn.close()

    def get(self, path):
        status, _headers, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[:500]))
        return body

    def owner_csv(self, month="2027-04", site="all"):
        body = self.get(f"/reports/owner.csv?month={month}&site={site}")
        rows = list(csv.DictReader(io.StringIO(body)))
        return {r["figure"]: r["value"] for r in rows}

    # 1 -----------------------------------------------------------------
    def test_annual_quarters_difference_line_sums_to_annual(self):
        site = self.site("Alpha")
        self.hours(site, "2026-03-15", "2026-04-15", "100")
        body = self.get("/reports/annual?year=2026")
        self.assertIn("Difference / unallocated", body)
        self.assertIn("quarters + difference", body.lower())
        self.assertNotIn("Annual (sum of quarters)", body)
        # Issued annual view uses the same breakdown: frozen payload
        # with Q1..Q4 hours 0 and annual 100 must print the 100 line.
        figures = {
            k: 0
            for k in ("G", "H", "I", "J", "K", "L", "M1", "M2", "M3", "M4", "M5", "M6")
        }
        figures.update(total_cases=0, dart_cases=0, hours="100")
        quarter = dict(figures, hours="0")
        payload = {
            "combined": figures,
            "trir_count": 0,
            "trir_label": "H + I + J",
            "sites": [],
            "quarters": [
                {
                    "quarter": q,
                    "start": f"2026-{3 * q - 2:02d}-01",
                    "end": f"2026-{3 * q:02d}-28",
                    "combined": quarter,
                    "trir_count": 0,
                    "trir_label": "H + I + J",
                }
                for q in (1, 2, 3, 4)
            ],
        }
        conn = self.conn()
        cur = conn.execute(
            "INSERT INTO issued_reports(kind,period_start,period_end,issued_by,"
            "issued_date,version,payload) VALUES('annual','2026-01-01',"
            "'2026-12-31','Manager One','2027-01-15',1,?)",
            (json.dumps(payload),),
        )
        conn.commit()
        conn.close()
        issued = self.get(f"/reports/issued/{cur.lastrowid}")
        self.assertIn("Difference / unallocated", issued)

    # 2 -----------------------------------------------------------------
    def test_owner_site_leading_zero_canonical(self):
        self.site("Alpha")
        beta = self.site("Beta")
        self.assertEqual(beta, 2)
        self.hours(beta, "2027-04-01", "2027-04-30", "7200")
        flat = self.owner_csv(site="02")
        self.assertEqual(flat["Combined hours"], "7200")
        self.assertEqual(flat["Beta hours"], "7200")
        self.assertEqual(flat["Main total counted once hours"], "7200")
        body = self.get("/reports/owner?month=2027-04&site=02")
        self.assertIn("scope Beta", body)

    # 3 -----------------------------------------------------------------
    def test_death_days_not_in_k_l_anywhere(self):
        def rec(outcome, k, l_days):
            return {
                "outcome": outcome,
                "days_away": k,
                "restriction_days": l_days,
                "case_type": "injury",
                "case_number": "C1",
                "incident_date": "2027-04-10",
                "description": "case",
            }

        cases = [rec("G", 10, 5), rec("H", 10, 5), rec("I", 0, 5), rec("J", 3, 2)]
        totals = formlib.summary_totals(cases)
        self.assertEqual((totals["K"], totals["L"]), (10, 10))
        figures = rules.period_figures(cases, Decimal(1000))
        self.assertEqual((figures["K"], figures["L"]), (10, 10))
        self.assertEqual(rules.case_figure(cases[0])["K"], 0)
        self.assertEqual(rules.case_figure(cases[0])["L"], 0)
        site = self.site("Alpha")
        self.case(site, "G", 10, 5)
        body = self.get(f"/forms/300?site={site}&year=2027")
        # Case row and totals row both print K=0 L=0 for the G case.
        self.assertIn("<td>0</td><td>0</td>", body)
        self.assertNotIn("<td>10</td>", body)
        readme = " ".join(
            (ROOT / "docs/the-recordability-decision.md")
            .read_text(encoding="utf-8")
            .split()
        )
        self.assertIn("column (K) counts days away only for (H)", readme)

    # 4 -----------------------------------------------------------------
    def test_allocation_outside_component_and_notice(self):
        site = self.site("Alpha")
        self.hours(site, "2026-03-15", "2026-04-15", "100")
        body = self.get(f"/reports?site={site}&start=2026-03-01&end=2026-03-31")
        self.assertIn("53.12 unallocated", body)
        self.assertIn("46.88 outside", body)
        csv_body = self.get(f"/reports.csv?site={site}&start=2026-03-01&end=2026-03-31")
        row = next(iter(csv.DictReader(io.StringIO(csv_body))))
        self.assertEqual(Decimal(row["hours_worked"]), Decimal(0))
        self.assertEqual(Decimal(row["unallocated_hours"]), Decimal("53.125"))
        self.assertEqual(Decimal(row["outside_period_hours"]), Decimal("46.875"))
        self.assertEqual(
            Decimal(row["hours_in_entries_overlapping_period"]), Decimal(100)
        )
        flat = self.owner_csv(month="2026-03", site=str(site))
        self.assertEqual(Decimal(flat["Combined unallocated_hours"]), Decimal("53.125"))
        self.assertEqual(
            Decimal(flat["Combined outside_period_hours"]), Decimal("46.875")
        )
        owner = self.get(f"/reports/owner?month=2026-03&site={site}")
        self.assertIn("46.875 outside", owner)
        # Non-cross-month partial: 310h Jan1-31 seen Jan10-20.
        self.hours(site, "2027-01-01", "2027-01-31", "310")
        body = self.get(f"/reports?site={site}&start=2027-01-10&end=2027-01-20")
        self.assertIn("110.00 unallocated", body)
        self.assertIn("200.00 outside", body)

    # 5 -----------------------------------------------------------------
    def test_companies_subtotal_unassigned_permits_once(self):
        site = self.site("Alpha")
        conn = self.conn()
        conn.execute("INSERT INTO companies(name,kind) VALUES('OwnCo','own')")
        conn.execute("INSERT INTO companies(name,kind) VALUES('2','subcontractor')")
        conn.execute("INSERT INTO companies(name,kind) VALUES('SubCo','subcontractor')")
        for pid, company in (("P1", "2"), ("P2", "GhostCo")):
            conn.execute(
                "INSERT INTO permits(permit_id,type,site,company_id,starts_at,"
                "ends_at,state) VALUES(?,'hot_work','Alpha',?,"
                "'2027-04-02T08:00','2027-04-02T16:00','closed')",
                (pid, company),
            )
        conn.commit()
        conn.close()
        body = self.get(f"/companies?site={site}&start=2027-04-01&end=2027-04-30")
        self.assertIn("subtotal", body.lower())
        self.assertIn("do not add", body.lower())
        self.assertIn("No company assigned", body)
        self.assertIn("permits recorded: 1", body)
        self.assertNotIn("permits recorded: 2", body)
        flat = self.owner_csv(site=str(site))
        self.assertTrue(
            any("subtotal" in k.lower() and "do not add" in k.lower() for k in flat),
            list(flat),
        )

    # 6 + 7 + 11 ---------------------------------------------------------
    def test_monthly_owner_scope_and_owner_csv_completeness(self):
        alpha = self.site("Alpha")
        beta = self.site("Beta")
        self.hours(alpha, "2027-04-01", "2027-04-30", "1000")
        self.case(alpha, "H", 2, 1)
        conn = self.conn()
        conn.execute("INSERT INTO companies(name,kind) VALUES('OwnCo','own')")
        conn.execute("INSERT INTO companies(name,kind) VALUES('SubCo','subcontractor')")
        for emp, company in (("E1", 1), ("E2", 2), ("E3", None)):
            conn.execute(
                "INSERT INTO workers(employee_id,full_name,site_id,company_id)"
                " VALUES(?,?,?,?)",
                (emp, f"Worker {emp}", alpha, company),
            )
        conn.execute(
            "INSERT INTO actions(title,site_id,owner,due_date,status,"
            "created_date) VALUES('Beta action',?,'Omar','2027-04-20',"
            "'open','2027-04-05')",
            (beta,),
        )
        for status in ("done", "planned"):
            conn.execute(
                "INSERT INTO inspections(site_id,inspection_date,inspector,"
                "area,status,round_id) VALUES(?,'2027-04-12','Insp','Deck',"
                "?,?)",
                (alpha, status, 1 if status == "done" else 2),
            )
        conn.execute(
            "INSERT INTO observations(inspection_id,site_id,observed_date,"
            "description) VALUES(1,?,'2027-04-12','obs')",
            (beta,),
        )
        conn.execute(
            "INSERT INTO training_records(record_id,worker_id,topic,standard,"
            "training_date,expiry_kind) VALUES('T1','E1','Scaffold',"
            "'1926.454','2027-04-02','trigger')"
        )
        conn.execute(
            "INSERT INTO permits(permit_id,type,site,company_id,starts_at,"
            "ends_at,state) VALUES('P1','hot_work','Beta','SubCo',"
            "'2027-04-02T08:00','2027-04-02T16:00','closed')"
        )
        conn.execute(
            "INSERT INTO plan_items(site_id,area,title,item_type,basis,"
            "frequency_kind,calendar,owner,competence_recorded,active_from,"
            "active_to) VALUES(?,'Deck','Check','general','general',"
            "'weekly','calendar','Omar','yes','2027-04-01','2027-04-30')",
            (alpha,),
        )
        plan_item = conn.execute("SELECT id FROM plan_items").fetchone()[0]
        for due, status, completed, trigger, reason in (
            ("2027-04-06", "completed", "2027-04-05", "", ""),
            ("2027-04-07", "missed", "", "", ""),
            ("2027-04-10", "open", "", "rain", ""),
            ("2027-04-30", "open", "", "", ""),
            ("2027-04-08", "cancelled", "", "", "no access"),
            ("2027-04-09", "completed", "2027-04-11", "", ""),
        ):
            # 6 planned: on_time1 late1 missed1 overdue1 not_yet1
            # cancelled1; denominator 5. Event subset = 1.
            conn.execute(
                "INSERT INTO plan_occurrences(item_id,due_date,status,"
                "completed_date,trigger,cancel_reason) VALUES(?,?,?,?,?,?)",
                (plan_item, due, status, completed, trigger, reason),
            )
        conn.commit()
        conn.close()
        monthly = self.get(f"/reports?site={alpha}&start=2027-04-01&end=2027-04-30")
        self.assertIn("Management summary (all sites", monthly)
        self.assertIn("subset of planned", monthly)
        self.assertIn("do not add", monthly.lower())
        owner = self.get(f"/reports/owner?month=2027-04&site={alpha}")
        self.assertIn("Training and certificates (all sites)", owner)
        self.assertIn("Hazardous-work permits (all sites)", owner)
        self.assertIn("subset of planned", owner)
        flat = self.owner_csv(site=str(alpha))
        self.assertEqual(flat["Combined M1"], "1")
        self.assertEqual(flat["Combined M6"], "0")
        self.assertEqual(flat["Inspection completion still_planned"], "1")
        self.assertEqual(flat["Inspection plan overdue"], "1")
        self.assertEqual(flat["Inspection plan not_yet"], "1")
        self.assertEqual(flat["Inspection plan event"], "1")
        self.assertEqual(flat["Inspection breakdown site Alpha overdue"], "1")
        self.assertEqual(flat["Inspection breakdown site Alpha not_yet"], "1")
        self.assertEqual(flat["Inspection breakdown owner Omar overdue"], "1")
        self.assertEqual(flat["No company assigned workers"], "1")
        self.assertEqual(flat["Main total counted once workers"], "3")
        subtotal = [k for k in flat if k.startswith("All subcontractor")]
        self.assertTrue(subtotal)
        self.assertEqual(flat[subtotal[0].rsplit(" ", 1)[0] + " workers"], "1")
        self.assertTrue(any("Training" in k for k in flat), list(flat))
        self.assertTrue(any("permit" in k.lower() for k in flat), list(flat))

    # 8 -----------------------------------------------------------------
    def test_ita_check_excluded_row_line(self):
        header = ",".join(formlib.ITA_CASE_COLUMNS)
        good = ",".join(["x"] * len(formlib.ITA_CASE_COLUMNS))
        data = f"{header}\n{good}\nshort,row\n".encode()
        result = check_ita_file(data, "cases", "utf-8")
        self.assertEqual(result["rows"], 2)
        self.assertEqual(result["excluded_rows"], 1)
        for _col, nonempty, empty in result["column_counts"]:
            self.assertEqual(nonempty + empty + result["excluded_rows"], 2)
        _s, _h, body = self.c.post(
            "/ita/check",
            {"kind": "cases", "encoding": "utf-8"},
            files={"file": ("cases.csv", data)},
        )
        self.assertIn("Excluded/malformed rows: 1", body)

    # 9 -----------------------------------------------------------------
    def test_orphan_decimal_print_hours_companies_scope(self):
        site = self.site("Alpha")
        self.hours(site, "2027-04-01", "2027-04-30", "1234567.89", "E9")
        self.hours(site, "2027-03-01", "2027-03-31", "0.11", "E9")
        body = self.get("/hours")
        self.assertIn("1234568.00h", body)
        # Printed hours value outside the (print-hidden) edit form.
        self.assertIn("<span class='print-hours'>1234567.89</span>", body)
        companies = self.get(f"/companies?site={site}&start=2027-04-01&end=2027-04-30")
        self.assertIn("Scope: Alpha site", companies)

    # 10 ----------------------------------------------------------------
    def test_300a_shared_log_imported_hours_components(self):
        alpha = self.site("Alpha")
        beta = self.site("Beta", log_arrangement="shared_log", shared_log_with="Alpha")
        self.hours(alpha, "2026-01-01", "2026-12-31", "1000")
        self.hours(beta, "2026-01-01", "2026-12-31", "250")
        body = self.get(f"/forms/300a?site={alpha}&year=2026")
        self.assertIn("Alpha: 1000", body)
        self.assertIn("Beta: 250", body)
        self.assertIn("= 1250", body)


if __name__ == "__main__":
    unittest.main()
