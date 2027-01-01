"""Heat illness plan checks: one check per site, date and shift.

OSHA's heat guidance is water, rest and shade
(https://www.osha.gov/heat-exposure/water-rest-shade) — guidance,
not a federal heat standard: no federal heat standard sets a
water quantity, a shade area or a rest interval here. So each
check records, against the manager's own site heat plan, whether
water, shade, rest and the emergency response were ready as
found, chosen explicitly for every element; a check with any
element not ready names the corrective action, and the list
names the gaps per element instead of calling the shift ready.
"""

from typing import cast

from .boards_common import share
from .common import Connection, Fields, Files, Response, Row, duplicate_id_error, esc
from .heat_plan_actions import ELEMENTS, HeatPlanActionsMixin, check_status, gaps

ready_percent = share


class HeatPlanMixin(HeatPlanActionsMixin):
    def _heat_plan_check(self, conn: Connection, pk: str) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT h.*, s.name AS site_name "
                "FROM heat_plan_checks h "
                "JOIN sites s ON s.id=h.site_id WHERE h.id=?",
                (pk,),
            ).fetchone(),
        )

    def _heat_plan_rows(self, conn: Connection) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT h.*, s.name AS site_name "
                "FROM heat_plan_checks h "
                "JOIN sites s ON s.id=h.site_id "
                "ORDER BY h.check_date DESC, h.id DESC"
            ).fetchall(),
        )

    # -- list + create ----------------------------------------------------
    def heat_plan(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            return self._heat_plan_create(conn, f)
        return self._heat_plan_page(conn, [])

    def _heat_plan_page(self, conn: Connection, errors: list[str]) -> Response:
        rows = self._heat_plan_rows(conn)
        live = [r for r in rows if not r["withdrawn"]]
        all_ready = [r for r in live if not gaps(r)]
        with_gaps = [r for r in live if gaps(r)]
        gap_counts = " · ".join(
            f"{e} gaps: {sum(1 for r in live if e in gaps(r))}" for e in ELEMENTS
        )
        summary = (
            f"<div class='card'><b>Live heat-plan checks: "
            f"{len(live)}</b> · all-ready: {len(all_ready)} · "
            f"with gaps: {len(with_gaps)} · {gap_counts} · "
            f"all-ready share: "
            f"{ready_percent(len(all_ready), len(live))}</div>"
        )
        rows_html = ""
        for r in rows:
            rows_html += (
                f"<tr><td><a href='/heat-plan/{r['id']}'>"
                f"{esc(r['check_id'])}</a></td>"
                f"<td>{esc(r['site_name'])}</td>"
                f"<td>{esc(r['check_date'])}</td>"
                f"<td>{esc(r['shift'])}</td>"
                f"<td>{esc(r['checked_by'])}</td>"
                + "".join(f"<td>{esc(r[f'{e}_status'])}</td>" for e in ELEMENTS)
                + f"<td>{check_status(r)}</td></tr>"
            )
        element_inputs = "".join(
            f"<label>{e} status</label><select name='{e}_status'>"
            "<option value=''>— choose —</option>"
            "<option value='ready'>ready</option>"
            "<option value='not_ready'>not ready</option></select>"
            for e in ELEMENTS
        )
        body = (
            "<h1>Heat-plan checks</h1>"
            "<p>One check per site, date and shift against the "
            "site heat plan: water, shade, rest and emergency "
            "response, each chosen ready or not ready as found. "
            "OSHA's water/rest/shade material is guidance — "
            "there is no federal heat standard setting the "
            "quantities here, so readiness is against your own "
            "plan, and any element not ready needs the "
            "corrective action named.</p>"
            + (self.errors_block(errors) if errors else "")
            + summary
            + "<p><a href='/heat-plan.csv'>Export CSV</a></p>"
            "<table><tr><th>ID</th><th>Site</th><th>Date</th>"
            "<th>Shift</th><th>Checked by</th><th>Water</th>"
            "<th>Shade</th><th>Rest</th><th>Emergency</th>"
            "<th>Status</th></tr>" + rows_html + "</table>"
            "<form method='post' class='card'>"
            "<h2>New heat-plan check</h2>"
            "<label>Check ID</label><input name='check_id'>"
            "<label>Site</label><select name='site_id'>"
            + self.site_options(conn, choose=True)
            + "</select>"
            "<label>Check date</label><input name='check_date' "
            "placeholder='YYYY-MM-DD'>"
            "<label>Shift</label><input name='shift'>"
            "<label>Checked by</label><input name='checked_by'>"
            + element_inputs
            + "<label>Corrective action (required if any element "
            "is not ready)</label><input name='corrective_action'>"
            "<label>Notes</label><input name='notes'>"
            "<button>Record heat-plan check</button></form>"
        )
        return self.html("Heat-plan checks", body)

    def _heat_plan_create(self, conn: Connection, f: Fields) -> Response:
        check_id = f.get("check_id", "").strip()
        site_id = f.get("site_id", "").strip()
        values = self._heat_plan_values(f)
        errors = []
        if not check_id:
            errors.append(
                "check_id is empty; enter it — it is never filled in for you."
            )
        site = None
        if site_id.isdigit():
            site = conn.execute("SELECT * FROM sites WHERE id=?", (site_id,)).fetchone()
        if site is None:
            errors.append("site_id is not chosen; choose the site.")
        errors += self._heat_plan_value_errors(values)
        if site is not None and self.valid_date(values["check_date"]):
            problem = self.lifecycle_error(
                site, values["check_date"], "heat-plan check"
            )
            if problem:
                errors.append(problem)
        duplicate = duplicate_id_error(
            conn,
            "heat_plan_checks",
            "check_id",
            check_id,
            "Check ID",
            "heat-plan check",
        )
        if duplicate:
            errors.append(duplicate + " Nothing was stored.")
        if site is not None and values["check_date"] and values["shift"]:
            errors += self._heat_plan_duplicate_errors(conn, site["id"], values)
        if errors:
            return self._heat_plan_page(conn, errors)
        assert site is not None
        cur = conn.execute(
            "INSERT INTO heat_plan_checks(check_id, site_id, "
            "check_date, shift, checked_by, water_status, "
            "shade_status, rest_status, emergency_status, "
            "corrective_action, notes) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                check_id,
                site["id"],
                values["check_date"],
                values["shift"],
                values["checked_by"],
                values["water_status"],
                values["shade_status"],
                values["rest_status"],
                values["emergency_status"],
                values["corrective_action"],
                values["notes"],
            ),
        )
        conn.commit()
        return self.redirect(f"/heat-plan/{cur.lastrowid}")
