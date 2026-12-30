"""Today dashboard page."""

from datetime import timedelta

from .. import rules
from .common import (
    Connection,
    Fields,
    Files,
    PageMixin,
    Response,
    Row,
    esc,
)


class DashboardMixin(PageMixin):
    @staticmethod
    def _case_name(privacy: object, name: object) -> str:
        # A privacy-concern case is "Privacy Case" on Today too,
        # as on the log; the real name stays on the privacy list.
        return "Privacy Case" if privacy else esc(str(name or ""))

    # -- dashboard --------------------------------------------------------
    def dashboard(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
    ) -> Response:
        today = self.today_fn()
        week = today + timedelta(days=7)
        action_select = (
            "SELECT a.*, s.name site_name, o.description observation_text, "
            "i.case_number incident_case, i.employee_name incident_name, "
            "i.privacy_case incident_privacy, "
            "h.report_id hazard_report_code, h.kind hazard_kind, "
            "h.description hazard_text "
            "FROM actions a JOIN sites s ON s.id=a.site_id "
            "LEFT JOIN observations o ON o.id=a.observation_id "
            "LEFT JOIN incidents i ON i.id=a.incident_id "
            "LEFT JOIN hazard_reports h ON h.id=a.hazard_report_id "
        )
        overdue = conn.execute(
            action_select + "WHERE a.status='open' AND a.due_date<? "
            "ORDER BY a.due_date",
            (today.isoformat(),),
        ).fetchall()
        due_soon = conn.execute(
            action_select + "WHERE a.status='open' AND a.due_date>=? "
            "AND a.due_date<=? ORDER BY a.due_date",
            (today.isoformat(), week.isoformat()),
        ).fetchall()
        undecided = conn.execute(
            "SELECT i.*, s.name site_name FROM incidents i JOIN sites s "
            "ON s.id=i.site_id WHERE i.decided=0 AND i.withdrawn=0 ORDER BY "
            "i.incident_date"
        ).fetchall()
        late = conn.execute(
            "SELECT i.*, s.name site_name FROM incidents i JOIN sites s "
            "ON s.id=i.site_id WHERE i.recordable=1 AND i.withdrawn=0 AND "
            "i.learned_date!='' "
            "AND julianday(i.learned_date)-julianday(i.incident_date)>7 "
            "ORDER BY i.incident_date"
        ).fetchall()
        planned = conn.execute(
            "SELECT i.*, s.name site_name FROM inspections i JOIN sites s "
            "ON s.id=i.site_id WHERE i.status='planned' AND i.withdrawn=0 "
            "AND i.inspection_date=? ORDER BY i.id",
            (today.isoformat(),),
        ).fetchall()

        def action_rows(rows: list[Row], css: str = "") -> str:
            if not rows:
                return "<p>None.</p>"
            out = (
                "<table><tr><th>Action</th><th>Site</th><th>Owner</th>"
                "<th>Due</th><th>Source</th></tr>"
            )
            for a in rows:
                if a["observation_id"]:
                    source = f"Observation #{a['observation_id']}" + (
                        f": {esc(a['observation_text'])}"
                        if a["observation_text"]
                        else ""
                    )
                elif a["hazard_report_id"]:
                    kind = (
                        "Near miss"
                        if a["hazard_kind"] == "near_miss"
                        else "Hazard"
                        if a["hazard_kind"] == "hazard"
                        else "Report"
                    )
                    source = (
                        f"<a href='/hazards/{a['hazard_report_id']}'>"
                        f"{kind} {esc(a['hazard_report_code'] or '')}</a>"
                        + (f": {esc(a['hazard_text'])}" if a["hazard_text"] else "")
                    )
                elif a["incident_id"]:
                    source = (
                        f"<a href='/incidents/{a['incident_id']}'>"
                        f"Injury case {esc(a['incident_case'] or '')} "
                        f"{self._case_name(a['incident_privacy'], a['incident_name'])}"
                        "</a>"
                    ).strip()
                else:
                    source = "Entered directly"
                out += (
                    f"<tr><td><a href='/actions/{a['id']}'>{esc(a['title'])}</a></td>"
                    f"<td>{esc(a['site_name'])}</td><td>{esc(a['owner'])}</td>"
                    f"<td class='{css}'>{esc(a['due_date'])}</td>"
                    f"<td>{source}</td></tr>"
                )
            return out + "</table>"

        body = f"<h1>Today — {today.isoformat()}</h1>" + self.setup_warnings(conn)
        body += (
            "<div class='card'><h2>Overdue corrective actions</h2>"
            + action_rows(overdue, "overdue")
            + "</div>"
        )
        body += (
            "<div class='card'><h2>Due today and this week</h2>"
            + action_rows(due_soon)
            + "</div>"
        )
        body += "<div class='card'><h2>Cases needing attention</h2>"
        if undecided:
            body += (
                "<p><b>Classification undecided:</b></p><ul>"
                + "".join(
                    f"<li><a href='/incidents/{i['id']}'>"
                    f"{self._case_name(i['privacy_case'], i['employee_name'])}</a> "
                    f"— {esc(i['site_name'])}, {esc(i['incident_date'])}</li>"
                    for i in undecided
                )
                + "</ul>"
            )
        if late:
            body += (
                "<p><b>Recordable cases learned of more than 7 calendar "
                "days after the incident</b> (entry is due within 7 "
                "calendar days of receiving the information, "
                "1904.29(b)(3)):</p><ul>"
                + "".join(
                    f"<li><a href='/incidents/{i['id']}'>{esc(i['case_number'])}</a> "
                    f"{self._case_name(i['privacy_case'], i['employee_name'])} "
                    f"— incident {esc(i['incident_date'])}, "
                    f"learned {esc(i['learned_date'])}</li>"
                    for i in late
                )
                + "</ul>"
            )
        if not undecided and not late:
            body += "<p>None.</p>"
        body += "</div>"
        body += "<div class='card'><h2>Inspections planned today</h2>"
        body += (
            "".join(
                f"<p><a href='/inspections/{i['id']}'>{esc(i['site_name'])}</a> — "
                f"{esc(i['area'])} ({esc(i['inspector'])})</p>"
                for i in planned
            )
            or "<p>None.</p>"
        )
        body += "</div>"
        due_plan = conn.execute(
            "SELECT o.*,i.title,i.owner,i.item_type,s.name site_name "
            "FROM plan_occurrences o JOIN plan_items i ON i.id=o.item_id "
            "JOIN sites s ON s.id=i.site_id WHERE o.status='open' "
            "AND o.due_date<=? ORDER BY o.due_date,o.id",
            (today.isoformat(),),
        ).fetchall()
        body += "<div class='card'><h2>Inspection plan due / overdue</h2>"

        def due_line(r: Row) -> str:
            floor = (
                " [" + rules.PLAN_FLOORS[r["item_type"]][0] + "]"
                if r["item_type"] in rules.PLAN_FLOORS
                else ""
            )
            overdue = "overdue" if r["due_date"] < today.isoformat() else ""
            return (
                f"<p class='{overdue}'>"
                f"{esc(r['due_date'])} — {esc(r['site_name'])} "
                f"{esc(r['title'])} ({esc(r['owner'])}){floor} "
                f"<a href='/plan?month={r['due_date'][:7]}'>plan</a></p>"
            )

        body += "".join(due_line(r) for r in due_plan) or "<p>None.</p>"
        body += "</div>"
        return self.html("Today", body)
