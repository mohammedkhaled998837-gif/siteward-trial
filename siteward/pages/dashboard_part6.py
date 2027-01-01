"""Today dashboard sections, part 6 (split from dashboard)."""

from datetime import date
from typing import TYPE_CHECKING

from .. import rules
from .common import Connection, PageMixin, Row, esc
from .exposure_io import _percent as exposure_percent
from .exposure_io import _status as exposure_status
from .incident_followups_common import incident_label


class DashboardPart6Mixin(PageMixin):
    if TYPE_CHECKING:

        @staticmethod
        def _case_name(privacy: object, name: object) -> str: ...

    def _dashboard_part6(
        self,
        conn: Connection,
        today: date,
        body: str,
        undecided: list[Row],
        late: list[Row],
        planned: list[Row],
    ) -> str:
        walk_lines: list[str] = []
        walk_due_today: list[str] = []
        for row in conn.execute(
            "SELECT w.id walk_pk, w.walk_id, w.walk_date, "
            "f.finding_id, f.action_agreed, f.owner, f.due_date, "
            "s.name site_name FROM safety_findings f "
            "JOIN safety_walks w ON w.id=f.walk_id "
            "JOIN sites s ON s.id=w.site_id "
            "WHERE w.withdrawn=0 AND f.withdrawn=0 "
            "AND f.closed_date='' AND f.due_date<=? "
            "ORDER BY f.due_date, f.id",
            (today.isoformat(),),
        ).fetchall():
            days = (today - date.fromisoformat(str(row["due_date"]))).days
            line = (
                f"<p class='overdue'>"
                f"<a href='/safety-walk/{row['walk_pk']}'>"
                f"{esc(row['walk_id'])}</a> "
                f"({esc(row['finding_id'])}) — "
                f"{esc(row['action_agreed'])}, owner "
                f"{esc(row['owner'])}, {esc(row['site_name'])}, "
                f"walk {esc(row['walk_date'])}, due "
                f"{esc(row['due_date'])}"
            )
            if days == 0:
                walk_due_today.append(line + ", due today</p>")
            else:
                walk_lines.append(
                    line + f", {days} day{'s' if days != 1 else ''} overdue</p>"
                )
        body += (
            "<div class='card'><h2>Safety walk actions due today</h2>"
            + ("".join(walk_due_today) or "<p>None.</p>")
            + "</div>"
        )
        body += (
            "<div class='card'><h2>Safety walk actions overdue</h2>"
            + ("".join(walk_lines) or "<p>None.</p>")
            + "</div>"
        )
        # An open incident follow-up past its entered due date
        # stays named on the morning list, with its owner, until
        # it is completed with evidence on its own screen; the
        # incident is named by the same label the register uses,
        # so a privacy case is never named here either.
        followup_lines: list[str] = []
        followup_today_lines: list[str] = []
        for row in conn.execute(
            "SELECT f.*, i.case_number, i.incident_date, "
            "i.privacy_case, s.name AS site_name "
            "FROM incident_followups f "
            "JOIN incidents i ON i.id=f.incident_id "
            "JOIN sites s ON s.id=i.site_id "
            "WHERE f.withdrawn=0 AND f.status='open' "
            "AND f.due_date<=? ORDER BY f.due_date, f.id",
            (today.isoformat(),),
        ).fetchall():
            if str(row["due_date"]) == today.isoformat():
                followup_today_lines.append(
                    f"<p class='overdue'>"
                    f"<a href='/incident-followups/{row['id']}'>"
                    f"{esc(row['followup_id'])}</a> — "
                    f"{esc(row['item'])}, {esc(incident_label(row))}, "
                    f"owner {esc(row['owner'])}, due today "
                    f"{esc(row['due_date'])}</p>"
                )
                continue
            days = (today - date.fromisoformat(str(row["due_date"]))).days
            followup_lines.append(
                f"<p class='overdue'>"
                f"<a href='/incident-followups/{row['id']}'>"
                f"{esc(row['followup_id'])}</a> — "
                f"{esc(row['item'])}, {esc(incident_label(row))}, "
                f"owner {esc(row['owner'])}, due "
                f"{esc(row['due_date'])}, <b class='overdue'>{days} "
                f"day{'s' if days != 1 else ''} overdue</b></p>"
            )
        body += (
            "<div class='card'><h2>Incident follow-ups due today</h2>"
            + ("".join(followup_today_lines) or "<p>None.</p>")
            + "</div>"
        )
        body += (
            "<div class='card'><h2>Incident follow-ups overdue</h2>"
            + ("".join(followup_lines) or "<p>None.</p>")
            + "</div>"
        )
        # A live exposure sample over the limit entered on it,
        # with no live corrective action linked (never
        # converted, or its action withdrawn), stays named on
        # the morning list until a live action carries it (or
        # it is corrected to not over, or withdrawn). The
        # percent and status are the register's shared ones; the
        # program holds no limit of its own.
        exposure_lines: list[str] = []
        for row in conn.execute(
            "SELECT e.*, s.name AS site_name, "
            "a.status AS action_status FROM exposure_samples e "
            "JOIN sites s ON s.id=e.site_id "
            "LEFT JOIN actions a ON a.id=e.action_id "
            "WHERE e.withdrawn=0 "
            "AND (a.id IS NULL OR a.status NOT IN ('open', 'closed')) "
            "AND e.sampled_date<=? ORDER BY e.sampled_date, e.id",
            (today.isoformat(),),
        ).fetchall():
            if exposure_status(row) != "over limit":
                continue
            days = (today - date.fromisoformat(str(row["sampled_date"]))).days
            exposure_lines.append(
                f"<p class='overdue'>"
                f"<a href='/exposure/{row['id']}'>"
                f"{esc(row['sample_id'])}</a> — "
                f"{esc(row['agent'])}, {esc(row['site_name'])}, "
                f"{esc(row['task_area'])}, sampled "
                f"{esc(row['sampled_date'])} ({days} "
                f"day{'s' if days != 1 else ''} ago), measured "
                f"{esc(row['measured_value'])} {esc(row['unit'])} "
                f"against entered limit {esc(row['limit_value'])} "
                f"{esc(row['unit'])}, <b class='overdue'>"
                f"{exposure_percent(row)}% of limit</b>, "
                + (
                    f"its corrective action #{row['action_id']} was withdrawn</p>"
                    if row["action_status"] is not None
                    else "no corrective action linked yet</p>"
                )
            )
        body += (
            "<div class='card'><h2>Exposure over entered limit "
            "without corrective action</h2>"
            + ("".join(exposure_lines) or "<p>None.</p>")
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

        def planned_line(i: Row) -> str:
            days = (today - date.fromisoformat(str(i["inspection_date"]))).days
            past = (
                f", planned {esc(i['inspection_date'])}, {days} "
                f"day{'s' if days != 1 else ''} past, still planned"
                if days > 0
                else ""
            )
            css = " class='overdue'" if days > 0 else ""
            return (
                f"<p{css}><a href='/inspections/{i['id']}'>"
                f"{esc(i['site_name'])}</a> — "
                f"{esc(i['area'])} ({esc(i['inspector'])}){past}</p>"
            )

        body += "".join(planned_line(i) for i in planned) or "<p>None.</p>"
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
        # A job hazard analysis at or past the review-due date
        # its manager entered (no review period is assumed)
        # stays named on the morning list, same overdue rule as
        # the JHA list, until it is revised with a new entered
        # date or withdrawn on its own screen. One due today is
        # named that morning, not only once it is overdue.
        jha_today_lines: list[str] = []
        jha_lines: list[str] = []
        for item in conn.execute(
            "SELECT j.*, s.name site_name FROM job_hazard_analyses j "
            "JOIN sites s ON s.id=j.site_id "
            "WHERE j.status!='withdrawn' AND j.review_due_date<=? "
            "ORDER BY j.review_due_date, j.id",
            (today.isoformat(),),
        ):
            days = (today - date.fromisoformat(item["review_due_date"])).days
            when = (
                "review due today"
                if days == 0
                else f"<b class='overdue'>{days} days overdue</b>"
            )
            line = (
                f"<p class='overdue'>"
                f"<a href='/jha/{item['id']}'>{esc(item['jha_id'])}</a> — "
                f"{esc(item['task'])}, {esc(item['location'])}, "
                f"{esc(item['site_name'])}, review due "
                f"{esc(item['review_due_date'])}, {when}, "
                f"status {esc(item['status'])}, "
                f"revision {esc(item['revision'])}</p>"
            )
            (jha_today_lines if days == 0 else jha_lines).append(line)
        body += (
            "<div class='card'><h2>JHA reviews due today</h2>"
            + ("".join(jha_today_lines) or "<p>None.</p>")
            + "</div>"
        )
        body += (
            "<div class='card'><h2>JHA reviews overdue</h2>"
            + ("".join(jha_lines) or "<p>None.</p>")
            + "</div>"
        )
        # An observation still open from an earlier day stays
        # named on the morning list until it is closed with a
        # closure note (or withdrawn) on its inspection screen;
        # nothing clears it overnight. Only the live version
        # counts: resubmitting a returned round copies its
        # observations into the new version and preserves the old
        # one read-only as superseded, so naming the superseded
        # copy too would count one observation twice and keep it
        # named after the live copy is closed. A withdrawn
        # round's observations are history the same way.
        observation_lines: list[str] = []
        for item in conn.execute(
            "SELECT o.*, s.name site_name FROM observations o "
            "JOIN sites s ON s.id=o.site_id "
            "LEFT JOIN inspections i ON i.id=o.inspection_id "
            "WHERE o.status='open' AND o.withdrawn=0 "
            "AND o.observed_date<? "
            "AND (i.id IS NULL OR (i.withdrawn=0 "
            "AND i.review_status NOT IN ('superseded','withdrawn'))) "
            "ORDER BY o.observed_date, o.id",
            (today.isoformat(),),
        ):
            days = (today - date.fromisoformat(item["observed_date"])).days
            target = (
                f"/inspections/{item['inspection_id']}"
                if item["inspection_id"]
                else "/inspections"
            )
            observation_lines.append(
                f"<p class='overdue'>"
                f"<a href='{target}'>Observation #{item['id']}</a> — "
                f"{esc(item['description'])}, {esc(item['location'])}, "
                f"{esc(item['site_name'])}, observed "
                f"{esc(item['observed_date'])}, "
                f"open {days} day{'s' if days != 1 else ''}, "
                f"still open</p>"
            )
        body += (
            "<div class='card'><h2>Open observations</h2>"
            + ("".join(observation_lines) or "<p>None.</p>")
            + "</div>"
        )
        # A hazard or near-miss report still unconverted from an
        # earlier day stays named on the morning list until it is
        # converted to a corrective action (or withdrawn) on its
        # own page; nothing clears it overnight and no deadline
        # is assumed.
        hazard_lines: list[str] = []
        for item in conn.execute(
            "SELECT h.*, s.name site_name, "
            "a.status AS action_status FROM hazard_reports h "
            "JOIN sites s ON s.id=h.site_id "
            "LEFT JOIN actions a ON a.id=h.action_id "
            "WHERE h.withdrawn=0 "
            "AND (a.id IS NULL OR a.status NOT IN ('open', 'closed')) "
            "AND h.reported_date<? "
            "ORDER BY h.reported_date, h.id",
            (today.isoformat(),),
        ):
            days = (today - date.fromisoformat(item["reported_date"])).days
            kind = "Near miss" if item["kind"] == "near_miss" else "Hazard"
            hazard_lines.append(
                f"<p class='overdue'>"
                f"<a href='/hazards/{item['id']}'>"
                f"{kind} {esc(item['report_id'])}</a> — "
                f"{esc(item['description'])}, {esc(item['location'])}, "
                f"{esc(item['site_name'])}, reported "
                f"{esc(item['reported_date'])}, "
                f"open {days} day{'s' if days != 1 else ''}, "
                + (
                    f"its corrective action #{item['action_id']} was withdrawn</p>"
                    if item["action_status"] is not None
                    else "not yet converted to a corrective action</p>"
                )
            )
        body += (
            "<div class='card'><h2>Open hazard and near-miss reports</h2>"
            + ("".join(hazard_lines) or "<p>None.</p>")
            + "</div>"
        )
        # A round submitted for review, or returned for rework,
        # stays named on the morning list until the reviewer
        # returns it or the author resubmits it on its own page;
        # no review or rework deadline is assumed.
        for status, title, verb, date_col, by_col in (
            (
                "submitted",
                "Inspection rounds awaiting review",
                "awaiting review",
                "submitted_date",
                "submitted_by",
            ),
            (
                "returned",
                "Inspection rounds awaiting rework",
                "awaiting rework",
                "returned_date",
                "returned_by",
            ),
        ):
            round_lines: list[str] = []
            for item in conn.execute(
                "SELECT i.*, s.name site_name FROM inspections i "
                "JOIN sites s ON s.id=i.site_id "
                "WHERE i.withdrawn=0 AND i.review_status=? "
                f"ORDER BY i.{date_col}, i.id",
                (status,),
            ):
                since = item[date_col] or item["inspection_date"]
                days = (today - date.fromisoformat(since)).days
                action = "submitted" if status == "submitted" else "returned"
                reason = (
                    f", reason {esc(item['return_reason'])}"
                    if status == "returned" and item["return_reason"]
                    else ""
                )
                round_lines.append(
                    f"<p class='overdue'>"
                    f"<a href='/inspections/{item['id']}'>"
                    f"Round #{item['id']}</a> — "
                    f"{esc(item['area'])}, {esc(item['site_name'])}, "
                    f"inspected {esc(item['inspection_date'])} by "
                    f"{esc(item['inspector'])}, version {item['version']}, "
                    f"{action} {esc(since)} by {esc(item[by_col])}{reason}, "
                    f"{verb} {days} day{'s' if days != 1 else ''}</p>"
                )
            body += (
                f"<div class='card'><h2>{title}</h2>"
                + ("".join(round_lines) or "<p>None.</p>")
                + "</div>"
            )
        return body
