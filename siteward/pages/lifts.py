"""Crane lift plan register.

29 CFR 1926 Subpart CC governs cranes and derricks in
construction. 1926.1417(c)(1) requires the rated capacities
(load charts) be readily available in the cab;
1926.1417(o)(1) forbids operating in excess of the rated
capacity; 1926.1417(o)(3) requires the load weight be
verified from a recognised source or calculation, or by
trial hoist where it exceeds 75 percent of the maximum
rated capacity at the longest radius
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1417).
The manager enters load, radius and the chart capacity for
that radius and configuration — the program holds no chart
and invents no capacity. Percent of chart is load divided
by chart capacity. The critical-lift threshold percent has
no federal value, so the manager enters it per plan and
nothing is preselected; at or above it the plan is flagged
critical, and above 75 percent it carries the (o)(3)
weight-verification flag. A named lift director approves
the plan before it is recorded complete.
"""

from decimal import Decimal
from typing import cast

from .app_helpers import withdraw_restore_form
from .common import Connection, Fields, Files, Response, Row, duplicate_id_error, esc
from .lifts_actions import (
    LiftsActionsMixin,
    chart_error,
    identical_lift_error,
    lift_critical,
    lift_percent,
    lift_ratio,
    lift_status,
    parse_positive,
    threshold_errors,
    threshold_text,
)


class LiftsMixin(LiftsActionsMixin):
    def _lift_plan(self, conn: Connection, pk: str) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT l.*, s.name AS site_name FROM lift_plans l "
                "LEFT JOIN sites s ON s.id=l.site_id WHERE l.id=?",
                (pk,),
            ).fetchone(),
        )

    def _lift_rows(self, conn: Connection) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT l.*, s.name AS site_name FROM lift_plans l "
                "LEFT JOIN sites s ON s.id=l.site_id "
                "ORDER BY l.planned_date, l.id"
            ).fetchall(),
        )

    @staticmethod
    def _lift_flags(plan: Row) -> str:
        flags = ""
        if lift_critical(plan):
            flags += " <b>critical</b>"
        if lift_ratio(plan) > Decimal(75):
            flags += (
                " <b>above 75 percent of chart — verify the load "
                "weight under 1926.1417(o)(3)</b>"
            )
        return flags

    def lifts(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            return self._lift_create(conn, f)
        rows = self._lift_rows(conn)
        live = [r for r in rows if lift_status(r) != "withdrawn"]
        critical = [r for r in live if lift_critical(r)]
        completed = [r for r in live if lift_status(r) == "completed"]
        rows_html = ""
        for r in rows:
            rows_html += (
                f"<tr><td><a href='/lifts/{r['id']}'>{esc(r['plan_id'])}</a></td>"
                f"<td>{esc(r['site_name'])}</td><td>{esc(r['crane'])}</td>"
                f"<td>{esc(r['load_description'])}</td>"
                f"<td>{esc(r['load_weight'])} {esc(r['weight_unit'])}</td>"
                f"<td>{esc(r['radius'])} {esc(r['radius_unit'])}</td>"
                f"<td>{esc(r['chart_capacity'])} {esc(r['weight_unit'])}</td>"
                f"<td>{lift_percent(r):.2f}%{self._lift_flags(r)}</td>"
                f"<td>{esc(r['planned_date'])}</td>"
                f"<td>{lift_status(r)}</td></tr>"
            )
        body = (
            "<h1>Crane lift plans</h1>"
            "<p>Each plan records the load, the radius and the "
            "chart capacity at that radius as you enter them "
            "from the load chart; percent of chart is load "
            "divided by chart capacity. A load over the chart "
            "capacity is refused — 29 CFR 1926.1417(o)(1) does "
            "not allow operating in excess of the rated "
            "capacity. The critical-lift threshold percent is "
            "yours to enter; none is preselected.</p>"
            f"<div class='card'>Lift plans: {len(live)} · "
            f"critical: {len(critical)} · "
            f"completed: {len(completed)}</div>"
            "<p><a href='/lifts.csv'>Export CSV</a> · "
            "<a href='/lifts-checklist.csv'>Export checklist CSV</a></p>"
            "<form method='post' class='card'><h2>Plan a lift</h2>"
            "<label>Plan ID</label><input name='plan_id'>"
            "<label>Site</label><select name='site_id'>"
            "<option value=''>— choose —</option>"
            + self.site_options(conn)
            + "</select>"
            "<label>Crane</label><input name='crane'>"
            "<label>Load description</label><input name='load_description'>"
            "<label>Load weight</label><input name='load_weight'>"
            "<label>Weight unit (load and capacity in this unit)</label>"
            "<input name='weight_unit'>"
            "<label>Weight source (maker, calculation, weighing)</label>"
            "<input name='weight_source'>"
            "<label>Radius</label><input name='radius'>"
            "<label>Radius unit</label><input name='radius_unit'>"
            "<label>Chart capacity at this radius</label>"
            "<input name='chart_capacity'>"
            "<label>Critical-lift threshold percent — you enter it</label>"
            "<input name='critical_threshold_percent'>"
            "<label>Operator</label><input name='operator'>"
            "<label>Planned date (YYYY-MM-DD)</label>"
            "<input name='planned_date'>"
            "<label>Notes</label><input name='notes'>"
            "<button>Record plan</button></form>"
            "<table><tr><th>Plan</th><th>Site</th><th>Crane</th>"
            "<th>Load</th><th>Weight</th><th>Radius</th>"
            "<th>Chart capacity</th><th>Percent of chart</th>"
            "<th>Planned</th><th>Status</th></tr>" + rows_html + "</table>"
        )
        return self.html("Crane lift plans", body)

    def _lift_create(self, conn: Connection, f: Fields) -> Response:
        keys = (
            "plan_id",
            "site_id",
            "crane",
            "load_description",
            "load_weight",
            "weight_unit",
            "weight_source",
            "radius",
            "radius_unit",
            "chart_capacity",
            "critical_threshold_percent",
            "operator",
            "planned_date",
            "notes",
        )
        values = {k: f.get(k, "").strip() for k in keys}
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in (
                "plan_id",
                "site_id",
                "crane",
                "load_description",
                "weight_unit",
                "weight_source",
                "radius_unit",
                "operator",
                "planned_date",
            )
            if not values[k]
        ]
        load, err = parse_positive("load_weight", values["load_weight"])
        if err:
            errors.append(err)
        capacity, err = parse_positive("chart_capacity", values["chart_capacity"])
        if err:
            errors.append(err)
        radius, err = parse_positive("radius", values["radius"])
        if err:
            errors.append(err)
        threshold, threshold_errs = threshold_errors(
            values["critical_threshold_percent"]
        )
        errors.extend(threshold_errs)
        if load is not None and capacity is not None:
            over = chart_error(load, capacity, values["weight_unit"] or "units")
            if over:
                errors.append(over)
        if values["planned_date"] and not self.valid_date(values["planned_date"]):
            errors.append(
                f"planned_date '{values['planned_date']}' is not a "
                "valid YYYY-MM-DD date."
            )
        site = None
        if values["site_id"]:
            if values["site_id"].isdigit():
                site = conn.execute(
                    "SELECT * FROM sites WHERE id=?", (values["site_id"],)
                ).fetchone()
            if site is None:
                errors.append(f"site_id '{values['site_id']}' is not a recorded site.")
            elif self.valid_date(values["planned_date"]):
                problem = self.lifecycle_error(
                    site, values["planned_date"], "lift plan"
                )
                if problem:
                    errors.append(problem)
        duplicate = duplicate_id_error(
            conn, "lift_plans", "plan_id", values["plan_id"], "Plan ID", "plan"
        )
        if duplicate:
            errors.append(duplicate)
        if (
            site is not None
            and load is not None
            and capacity is not None
            and radius is not None
            and threshold is not None
        ):
            identical = identical_lift_error(
                conn,
                values,
                {
                    "load_weight": load,
                    "radius": radius,
                    "chart_capacity": capacity,
                    "critical_threshold_percent": threshold,
                },
                None,
                values["plan_id"],
            )
            if identical:
                errors.append(identical)
        if errors:
            return self.html(
                "Crane lift plans",
                self.errors_block(errors) + "<p><a href='/lifts'>Lift plans</a></p>",
            )
        cur = conn.execute(
            "INSERT INTO lift_plans(plan_id, site_id, crane, "
            "load_description, load_weight, weight_unit, weight_source, "
            "radius, radius_unit, chart_capacity, "
            "critical_threshold_percent, operator, planned_date, notes) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                values["plan_id"],
                int(values["site_id"]),
                values["crane"],
                values["load_description"],
                str(load),
                values["weight_unit"],
                values["weight_source"],
                values["radius"],
                values["radius_unit"],
                str(capacity),
                str(threshold),
                values["operator"],
                values["planned_date"],
                values["notes"],
            ),
        )
        return self.redirect(f"/lifts/{cur.lastrowid}")

    def lift_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        plan = self._lift_plan(conn, pk)
        if plan is None:
            return self.html("Lift plan", "<h1>Not found</h1>", "404 Not Found")
        if method == "POST":
            return self._lift_action(conn, plan, f)
        status = lift_status(plan)
        body = (
            f"<h1>{esc(plan['plan_id'])} — {esc(plan['load_description'])}</h1>"
            f"<p>Site: {esc(plan['site_name'])} · crane "
            f"{esc(plan['crane'])} · operator {esc(plan['operator'])}<br>"
            f"Load: {esc(plan['load_weight'])} {esc(plan['weight_unit'])} "
            f"({esc(plan['weight_source'])}) at radius "
            f"{esc(plan['radius'])} {esc(plan['radius_unit'])}<br>"
            f"Chart capacity: {esc(plan['chart_capacity'])} "
            f"{esc(plan['weight_unit'])} · "
            f"<b>{lift_percent(plan):.2f}% of chart</b>"
            f"{self._lift_flags(plan)}<br>"
            f"Critical threshold: "
            f"{esc(threshold_text(plan))}% as entered<br>"
            f"Planned: {esc(plan['planned_date'])} · status "
            f"<b>{status}</b>"
            + (
                f" · approved by {esc(plan['approved_by'])} on "
                f"{esc(plan['approved_date'])}"
                if plan["approved_by"]
                else ""
            )
            + (
                f" · completed {esc(plan['completed_date'])} by "
                f"{esc(plan['completed_by'])}"
                if plan["completed_date"]
                else ""
            )
            + (f" ({esc(plan['withdraw_reason'])})" if status == "withdrawn" else "")
            + "</p>"
            f"<p>{esc(plan['notes'])}</p>"
            + (
                f"<p>{esc(plan['correction_note'])}</p>"
                if plan["correction_note"]
                else ""
            )
            + "<p><a href='/lifts'>All lift plans</a></p>"
            + self._lift_checklist_html(conn, plan)
        )
        if status == "planned":
            body += (
                "<form method='post' class='card'><h2>Approve plan</h2>"
                "<input type='hidden' name='form' value='approve'>"
                "<label>Lift director</label><input name='approved_by'>"
                "<label>Approved date (YYYY-MM-DD)</label>"
                "<input name='approved_date'>"
                "<button>Approve</button></form>"
            )
        if status in ("planned", "approved"):
            body += (
                "<form method='post' class='card'>"
                "<h2>Correct load / chart capacity / planned date</h2>"
                "<input type='hidden' name='form' value='correct'>"
                "<label>Load weight</label>"
                f"<input name='load_weight' value='{esc(plan['load_weight'])}'>"
                "<label>Chart capacity at this radius</label>"
                f"<input name='chart_capacity' "
                f"value='{esc(plan['chart_capacity'])}'>"
                "<label>Planned date (YYYY-MM-DD)</label>"
                f"<input name='planned_date' value='{esc(plan['planned_date'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct</button></form>"
                "<form method='post' class='card'>"
                "<h2>Correct critical-lift threshold percent</h2>"
                "<input type='hidden' name='form' value='correct_threshold'>"
                "<label>Critical-lift threshold percent — you enter it</label>"
                "<input name='critical_threshold_percent' "
                f"value='{esc(plan['critical_threshold_percent'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct threshold</button></form>"
                "<form method='post' class='card'>"
                "<h2>Correct radius</h2>"
                "<input type='hidden' name='form' value='correct_radius'>"
                "<label>Radius</label>"
                f"<input name='radius' value='{esc(plan['radius'])}'>"
                "<label>Radius unit</label>"
                f"<input name='radius_unit' value='{esc(plan['radius_unit'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct radius</button></form>"
                "<form method='post' class='card'>"
                "<h2>Correct crane</h2>"
                "<input type='hidden' name='form' value='correct_crane'>"
                "<label>Crane</label>"
                f"<input name='crane' value='{esc(plan['crane'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label>"
                "<input name='event_date'>"
                "<button>Correct crane</button></form>"
                "<form method='post' class='card'>"
                "<h2>Correct weight unit</h2>"
                "<input type='hidden' name='form' "
                "value='correct_weight_unit'>"
                "<label>Weight unit</label>"
                f"<input name='weight_unit' value='{esc(plan['weight_unit'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct weight unit</button></form>"
                "<form method='post' class='card'>"
                "<h2>Correct weight source</h2>"
                "<input type='hidden' name='form' "
                "value='correct_weight_source'>"
                "<label>Weight source (maker, calculation, weighing)</label>"
                f"<input name='weight_source' value='{esc(plan['weight_source'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct weight source</button></form>"
                + withdraw_restore_form("withdraw", "Withdraw plan")
            )
        if status in ("planned", "approved", "completed"):
            body += (
                "<form method='post' class='card'>"
                "<h2>Correct operator name</h2>"
                "<input type='hidden' name='form' value='correct_operator'>"
                "<label>Operator</label>"
                f"<input name='operator' value='{esc(plan['operator'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct operator</button></form>"
            )
        if status in ("approved", "completed") and plan["approved_by"]:
            body += (
                "<form method='post' class='card'>"
                "<h2>Correct lift director name</h2>"
                "<input type='hidden' name='form' "
                "value='correct_approved_by'>"
                "<label>Lift director</label>"
                f"<input name='approved_by' value='{esc(plan['approved_by'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct lift director</button></form>"
                "<form method='post' class='card'>"
                "<h2>Correct approval date</h2>"
                "<input type='hidden' name='form' "
                "value='correct_approved_date'>"
                "<label>Approved date (YYYY-MM-DD)</label>"
                f"<input name='approved_date' value='{esc(plan['approved_date'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct approval date</button></form>"
            )
        if status == "approved":
            body += (
                "<form method='post' class='card'>"
                "<h2>Record lift complete</h2>"
                "<input type='hidden' name='form' value='complete'>"
                "<label>Completed date (YYYY-MM-DD)</label>"
                "<input name='completed_date'>"
                "<label>Recorded by</label><input name='actor'>"
                "<button>Complete</button></form>"
            )
        if status == "withdrawn":
            body += withdraw_restore_form("restore", "Restore plan")
        return self.html(f"{plan['plan_id']} — lift plan", body)

    def _lift_refusal(self, plan: Row, errors: list[str]) -> Response:
        return self.html(
            "Lift plan",
            self.errors_block(errors)
            + f"<p><a href='/lifts/{plan['id']}'>Back to plan</a></p>",
        )
