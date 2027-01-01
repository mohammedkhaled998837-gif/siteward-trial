"""Emergency/fire drill register: evacuation time, headcount
accounted/missing, findings linked to corrective actions,
manager-entered cadence, withdraw/restore, export.

29 CFR 1926.35(b)(3) requires the emergency action plan to
include procedures to account for all employees after emergency
evacuation has been completed, and 1926.35(e) covers training
and reviewing the plan
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.35).
That text sets no drill frequency and no evacuation-time
target, so the manager enters the cadence in days for each
drill and the time is recorded as measured; nothing is
preselected.  Missing is expected minus accounted, computed
here, never typed.  A finding converts into exactly one
corrective action, linked both ways.
"""

from datetime import date, timedelta

from .common import (
    Connection,
    Fields,
    Files,
    Response,
    Row,
    duplicate_id_error,
    esc,
    interval_days_value,
    recorded_site,
)
from .drills_actions import DRILL_KINDS, DrillsActionsMixin, missing, next_due
from .drills_csv import median_evacuation_seconds, median_evacuation_text
from .drills_detail import DrillsDetailMixin

_KINDS = DRILL_KINDS


class DrillsMixin(DrillsDetailMixin, DrillsActionsMixin):
    def _drill_counts(self, conn: Connection, today: str) -> tuple[int, int, int]:
        drills = conn.execute(
            "SELECT COUNT(*) FROM emergency_drills WHERE withdrawn=0"
        ).fetchone()[0]
        findings = conn.execute(
            "SELECT f.*, a.status AS action_status FROM drill_findings f "
            "JOIN emergency_drills d ON d.id=f.drill_id "
            "LEFT JOIN actions a ON a.id=f.action_id WHERE d.withdrawn=0"
        ).fetchall()
        overdue = sum(1 for f in findings if self._finding_overdue(f, today))
        return int(drills), len(findings), overdue

    # -- list + create --------------------------------------------------
    def drills(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            return self._drill_create(conn, f)
        today = self.today_fn().isoformat()
        drills, findings, overdue = self._drill_counts(conn, today)
        rows = conn.execute(
            "SELECT d.*, s.name AS site_name FROM emergency_drills d "
            "JOIN sites s ON s.id=d.site_id "
            "ORDER BY d.drill_date DESC, d.id DESC"
        ).fetchall()
        rows_html = ""
        for d in rows:
            finds = self._finding_rows(conn, d["id"])
            late = sum(1 for x in finds if self._finding_overdue(x, today))
            due = next_due(d)
            later = conn.execute(
                "SELECT COUNT(*) FROM emergency_drills WHERE site_id=? "
                "AND withdrawn=0 AND drill_date>?",
                (d["site_id"], d["drill_date"]),
            ).fetchone()[0]
            drill_late = not d["withdrawn"] and due < today and not later
            status = "withdrawn" if d["withdrawn"] else "held"
            rows_html += (
                f"<tr><td><a href='/drills/{d['id']}'>{esc(d['drill_id'])}</a></td>"
                f"<td>{esc(d['site_name'])}</td><td>{esc(d['drill_date'])}</td>"
                f"<td>{esc(d['kind'])}</td><td>{status}</td>"
                f"<td>{d['evacuation_seconds']} seconds</td>"
                f"<td>expected {d['expected_headcount']} · accounted "
                f"{d['accounted_headcount']} · missing {missing(d)}</td>"
                f"<td>{len(finds)} (overdue {late})</td>"
                f"<td>{due}"
                + (" <b class='overdue'>overdue drill</b>" if drill_late else "")
                + "</td></tr>"
            )
        kind_options = "".join(f"<option value='{k}'>{k}</option>" for k in _KINDS)
        median = median_evacuation_seconds(
            [int(d["evacuation_seconds"]) for d in rows if not d["withdrawn"]]
        )
        median_shown = (
            f"{median_evacuation_text(median)} seconds"
            if median is not None
            else "undefined"
        )
        body = (
            "<h1>Emergency drills</h1>"
            "<p>Evacuation time and the headcount at the assembly "
            "point — expected, accounted, and who is missing. The "
            "cadence is yours to enter in days; no period and no "
            "evacuation-time target is preselected. The median "
            "evacuation time is the middle measured time of the "
            "live drills, or the mean of the two middle times for "
            "an even count (NIST/SEMATECH e-Handbook 1.3.5.1); "
            "withdrawn drills are outside it, no live drill is "
            "undefined, never 0, and no target is set against "
            "it.</p>"
            f"<div class='card'><b>Live drills:</b> {drills} · "
            f"findings: {findings} · overdue findings: {overdue} · "
            f"median evacuation: {median_shown} "
            f"(as of {today})</div>"
            "<p><a href='/drills.csv'>Export CSV</a></p>"
            "<form method='post' class='card'><h2>New drill</h2>"
            "<label>Drill ID</label><input name='drill_id'>"
            "<label>Site</label><select name='site_id'>"
            + self.site_options(conn, choose=True)
            + "</select>"
            "<label>Drill date (YYYY-MM-DD)</label><input name='drill_date'>"
            "<label>Kind</label><select name='kind'>"
            "<option value=''>— choose —</option>" + kind_options + "</select>"
            "<label>Conducted by</label><input name='conducted_by'>"
            "<label>Scenario</label><input name='scenario'>"
            "<label>Assembly point</label><input name='assembly_point'>"
            "<label>Evacuation time in seconds, as measured</label>"
            "<input name='evacuation_seconds'>"
            "<label>Expected headcount</label><input name='expected_headcount'>"
            "<label>Accounted headcount</label><input name='accounted_headcount'>"
            "<label>Cadence in days — you enter it</label>"
            "<input name='cadence_days'>"
            "<label>Notes</label><input name='notes'>"
            "<button>Record drill</button></form>"
            "<table><tr><th>Drill</th><th>Site</th><th>Date</th>"
            "<th>Kind</th><th>Status</th><th>Evacuation</th>"
            "<th>Headcount</th><th>Findings</th><th>Next due</th></tr>"
            + rows_html
            + "</table>"
        )
        return self.html("Emergency drills", body)

    def _drill_create(self, conn: Connection, f: Fields) -> Response:
        keys = (
            "drill_id",
            "site_id",
            "drill_date",
            "kind",
            "conducted_by",
            "scenario",
            "assembly_point",
            "evacuation_seconds",
            "expected_headcount",
            "accounted_headcount",
            "cadence_days",
            "notes",
        )
        values = {k: f.get(k, "").strip() for k in keys}
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in (
                "drill_id",
                "site_id",
                "drill_date",
                "conducted_by",
                "scenario",
                "assembly_point",
            )
            if not values[k]
        ]
        if values["kind"] not in _KINDS:
            errors.append(
                f"kind '{values['kind']}' is not chosen; choose fire or "
                "emergency evacuation — the kind is never assumed."
            )
        errors += self._counts_errors(values)
        cadence = values["cadence_days"]
        # Decimal digits in any script count and leading zeros are
        # padding, not size; a superscript is a digit int() cannot
        # read, and an Arabic-Indic zero is still zero.
        if not cadence.isdecimal() or interval_days_value(cadence) < 1:
            errors.append(
                f"cadence_days '{cadence}' is not a whole number of "
                "days of at least 1; enter the cadence your site "
                "uses — none is preselected."
            )
        elif self.valid_date(values["drill_date"]):
            try:
                if interval_days_value(cadence) > 9_999_999:
                    raise OverflowError
                date.fromisoformat(values["drill_date"]) + timedelta(
                    days=interval_days_value(cadence)
                )
            except OverflowError:
                errors.append(
                    f"cadence_days '{cadence}' puts the next drill due "
                    "past any date that can be shown; enter the "
                    "cadence your site uses."
                )
        site: Row | None = None
        if values["site_id"]:
            site, site_problem = recorded_site(conn, values["site_id"])
            if site_problem:
                errors.append(site_problem)
        if values["drill_date"] and not self.valid_date(values["drill_date"]):
            errors.append(
                f"drill_date '{values['drill_date']}' is not a valid YYYY-MM-DD date."
            )
        elif values["drill_date"] > self.today_fn().isoformat():
            # A drill records a muster that happened: dated after
            # today (one day late is the usual typo) it freezes
            # tomorrow's headcount and pushes the next due date
            # out before anyone has evacuated.
            errors.append(
                f"drill_date {values['drill_date']} is after today "
                f"{self.today_fn().isoformat()}; a drill is recorded "
                "after it is held, so enter the date it was held."
            )
        if site is not None and self.valid_date(values["drill_date"]):
            problem = self.lifecycle_error(site, values["drill_date"], "drill")
            if problem:
                errors.append(problem)
        duplicate = duplicate_id_error(
            conn,
            "emergency_drills",
            "drill_id",
            values["drill_id"],
            "Drill ID",
            "drill",
        )
        if duplicate:
            errors.append(duplicate)
        numeric = (
            "evacuation_seconds",
            "expected_headcount",
            "accounted_headcount",
            "cadence_days",
        )
        if (
            site is not None
            and self.valid_date(values["drill_date"])
            and all(values[k].isdecimal() for k in numeric)
        ):
            other = self._identical_live_drill(
                conn,
                exclude_pk=None,
                drill_id=values["drill_id"],
                site_id=site["id"],
                drill_date=values["drill_date"],
                kind=values["kind"],
                conducted_by=values["conducted_by"],
                scenario=values["scenario"],
                assembly_point=values["assembly_point"],
                evacuation_seconds=interval_days_value(values["evacuation_seconds"]),
                expected_headcount=interval_days_value(values["expected_headcount"]),
                accounted_headcount=interval_days_value(values["accounted_headcount"]),
                cadence_days=interval_days_value(values["cadence_days"]),
                notes=values["notes"],
            )
            if other is not None:
                errors.append(self._identical_drill_error(other))
        if errors or site is None:
            return self.html(
                "Emergency drills",
                self.errors_block(errors)
                + "<p><a href='/drills'>Emergency drills</a></p>",
            )
        cur = conn.execute(
            "INSERT INTO emergency_drills(drill_id, site_id, drill_date, "
            "kind, conducted_by, scenario, assembly_point, "
            "evacuation_seconds, expected_headcount, accounted_headcount, "
            "cadence_days, notes) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                values["drill_id"],
                site["id"],
                values["drill_date"],
                values["kind"],
                values["conducted_by"],
                values["scenario"],
                values["assembly_point"],
                interval_days_value(values["evacuation_seconds"]),
                interval_days_value(values["expected_headcount"]),
                interval_days_value(values["accounted_headcount"]),
                interval_days_value(cadence),
                values["notes"],
            ),
        )
        return self.redirect(f"/drills/{cur.lastrowid}")

    # -- detail + actions -----------------------------------------------
