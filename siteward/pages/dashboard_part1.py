"""Today dashboard sections, part 1 (split from dashboard)."""

from datetime import date, timedelta
from typing import TYPE_CHECKING

from .common import Connection, PageMixin, Row, esc
from .equipment_common import equipment_state
from .fire_watch_actions import _until, _until_text


class DashboardSections:
    """Keep every check accounted for, even when it has no results."""

    def __init__(self) -> None:
        self.overdue: list[str] = []
        self.due_today: list[str] = []
        self.other: list[str] = []
        self.empty: list[str] = []

    def section(
        self,
        title: str,
        other: str = "",
        *,
        overdue: str = "",
        due_today: str = "",
        later_title: str = "",
    ) -> None:
        if not (overdue or due_today or other):
            self.empty.append(f"<li>{esc(title)}</li>")
        for cards, content, heading in (
            (self.overdue, overdue, title),
            (self.due_today, due_today, title),
            (self.other, other, later_title or title),
        ):
            if content:
                cards.append(
                    f"<div class='card'><h2>{esc(heading)}</h2>{content}</div>"
                )

    def render(self) -> str:
        body = "".join(self.overdue + self.due_today + self.other)
        if not body:
            body = "<p>Nothing is waiting today.</p>"
        if self.empty:
            body += (
                f"<details class='card'><summary>{len(self.empty)} checks with "
                f"nothing waiting</summary><ul>{''.join(self.empty)}</ul></details>"
            )
        return body


class DashboardPart1Mixin(PageMixin):
    if TYPE_CHECKING:

        @staticmethod
        def _case_name(privacy: object, name: object) -> str: ...

    def _dashboard_part1(
        self, conn: Connection, sections: DashboardSections
    ) -> tuple[str, date, list[Row], list[Row], list[Row]]:
        today = self.today_fn()
        week = today + timedelta(days=7)
        action_select = (
            "SELECT a.*, s.name site_name, o.description observation_text, "
            "i.case_number incident_case, i.employee_name incident_name, "
            "i.privacy_case incident_privacy, "
            "h.report_id hazard_report_code, h.kind hazard_kind, "
            "h.reported_date hazard_reported, h.description hazard_text "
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
        # A planned inspection missed on its day stays named
        # until it is finished or withdrawn; it does not vanish
        # from the morning list the next day.
        planned = conn.execute(
            "SELECT i.*, s.name site_name FROM inspections i JOIN sites s "
            "ON s.id=i.site_id WHERE i.status='planned' AND i.withdrawn=0 "
            "AND i.inspection_date<=? ORDER BY i.inspection_date, i.id",
            (today.isoformat(),),
        ).fetchall()

        def action_rows(rows: list[Row], css: str = "") -> str:
            if not rows:
                return ""
            out = (
                "<table class='today-actions'><tr><th>Action</th>"
                "<th>Site</th><th>Owner</th>"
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
                        + (
                            f" reported {esc(a['hazard_reported'])}"
                            if a["hazard_reported"]
                            else ""
                        )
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
                late_days = (today - date.fromisoformat(str(a["due_date"]))).days
                late = (
                    f" ({late_days} day{'s' if late_days != 1 else ''} overdue)"
                    if css == "overdue" and late_days > 0
                    else ""
                )
                out += (
                    "<tr><td data-label='Action'>"
                    f"<a href='/actions/{a['id']}'>{esc(a['title'])}</a></td>"
                    f"<td data-label='Site'>{esc(a['site_name'])}</td>"
                    f"<td data-label='Owner'>{esc(a['owner'])}</td>"
                    f"<td data-label='Due' class='{css}'>{esc(a['due_date'])}"
                    f"{late}</td>"
                    f"<td data-label='Source'>{source}</td></tr>"
                )
            return out + "</table>"

        body = f"<h1>Today — {today.isoformat()}</h1>" + self.setup_warnings(conn)
        sections.section(
            "Overdue corrective actions", overdue=action_rows(overdue, "overdue")
        )
        sections.section(
            "Corrective actions due today",
            later_title="Corrective actions due later this week",
            due_today=action_rows(
                [r for r in due_soon if r["due_date"] == today.isoformat()]
            ),
            other=action_rows(
                [r for r in due_soon if r["due_date"] > today.isoformat()]
            ),
        )
        # A permit whose entered end falls today is named on
        # the morning list before it becomes expired-unclosed
        # tomorrow; extending, closing or cancelling it on the
        # permits screen clears the line. Only the entered end
        # is read; no validity period is assumed.
        ending_permits = conn.execute(
            "SELECT permit_id, type, site, location, ends_at, state "
            "FROM permits "
            "WHERE state IN ('issued','open','suspended') "
            "AND substr(ends_at,1,10)=? "
            "ORDER BY ends_at, permit_id",
            (today.isoformat(),),
        ).fetchall()
        sections.section(
            "Permits ending today",
            due_today="".join(
                f"<p><a href='/permits'>{esc(p['permit_id'])}</a> — "
                f"{esc(p['type'])}, {esc(p['site'])}, "
                f"{esc(p['location'])}, entered end "
                f"{esc(p['ends_at'])}, still {esc(p['state'])}, "
                "ends today</p>"
                for p in ending_permits
            ),
        )
        # An expired-unclosed permit stays on the morning list
        # until an outcome is recorded on the permits screen;
        # nothing auto-closes it overnight (rules.permit_state).
        expired_permits = conn.execute(
            "SELECT p.permit_id, p.type, p.site, p.location, "
            "p.ends_at, fw.id watch_id, fw.watcher, "
            "fw.work_ended_at, fw.watch_minutes, fw.completed_at, "
            "fw.completed_by FROM permits p LEFT JOIN fire_watches fw "
            "ON fw.permit_pk=p.id AND fw.withdrawn=0 "
            "WHERE p.state IN ('issued','open','suspended') "
            "AND substr(p.ends_at,1,10)<? "
            "ORDER BY p.ends_at, p.permit_id",
            (today.isoformat(),),
        ).fetchall()

        def permit_line(p: Row) -> str:
            days = (today - date.fromisoformat(str(p["ends_at"])[:10])).days
            watch = ""
            if p["type"] == "hot_work":
                if p["watcher"]:
                    outcome = (
                        f"signed off at {esc(p['completed_at'])} "
                        f"by {esc(p['completed_by'])}"
                        if p["completed_at"]
                        else "not signed off"
                    )
                    watch = (
                        f"; fire watch <a href='/fire-watch/{p['watch_id']}'>"
                        f"{esc(p['watcher'])}</a> until "
                        f"{esc(_until_text(p))}, {outcome}"
                    )
                else:
                    watch = "; no fire watch logged"
            return (
                f"<p class='overdue'><a href='/permits'>"
                f"{esc(p['permit_id'])}</a> — {esc(p['type'])}, "
                f"{esc(p['site'])}, {esc(p['location'])}, entered end "
                f"{esc(p['ends_at'])}, {days} "
                f"day{'s' if days != 1 else ''} overdue, still "
                f"unclosed{watch}</p>"
            )

        sections.section(
            "Expired-unclosed permits",
            overdue="".join(permit_line(p) for p in expired_permits),
        )
        # A company whose engagement has ended can still hold a
        # permit that started before the end and was never
        # closed; it stays named until the permit is closed or
        # cancelled, or the engagement is reopened. A permit
        # starting after the end is already refused at entry.
        ended_open = conn.execute(
            "SELECT p.permit_id, p.type, p.site, p.location, "
            "p.ends_at, p.state, c.name company_name, "
            "c.ended_date FROM permits p "
            "JOIN companies c ON c.name=p.company_id "
            "WHERE p.state IN ('issued','open','suspended') "
            "AND c.ended_date<>'' AND c.ended_date<=? "
            "ORDER BY c.ended_date, p.permit_id",
            (today.isoformat(),),
        ).fetchall()
        sections.section(
            "Ended companies with open permits",
            "".join(
                f"<p class='overdue'><a href='/permits'>"
                f"{esc(p['permit_id'])}</a> — {esc(p['type'])}, "
                f"{esc(p['site'])}, {esc(p['location'])}, "
                f"company {esc(p['company_name'])} engagement "
                f"ended {esc(p['ended_date'])}, entered end "
                f"{esc(p['ends_at'])}, still {esc(p['state'])}</p>"
                for p in ended_open
            ),
        )
        # A fire watch past its entered watch-until with no
        # sign-off stays named even when the permit window has
        # not expired yet; signing off clears only that watch.
        watch_lines: list[str] = []
        smoke_lines: list[str] = []
        for w in conn.execute(
            "SELECT fw.*, p.permit_id, p.site, p.location, "
            "c.checked_at last_checked_at, c.result last_result "
            "FROM fire_watches fw JOIN permits p ON p.id=fw.permit_pk "
            "LEFT JOIN fire_watch_checks c ON c.id=("
            "SELECT c2.id FROM fire_watch_checks c2 "
            "WHERE c2.fire_watch_id=fw.id AND c2.withdrawn=0 "
            "ORDER BY c2.checked_at DESC, c2.id DESC LIMIT 1) "
            "WHERE fw.withdrawn=0 AND fw.completed_at='' "
            "ORDER BY fw.work_ended_at, p.permit_id"
        ).fetchall():
            until = _until(w)
            if until is None or until.date() >= today:
                # Smoke or fire found on the latest standing check
                # blocks sign-off until a later clear check, so a
                # watch still inside its entered period stays named
                # on Today too, never silent while it cannot close.
                if w["last_result"] == "smoke_or_fire":
                    smoke_lines.append(
                        f"<p class='overdue'><a href='/fire-watch/{w['id']}'>"
                        f"{esc(w['permit_id'])}</a> — {esc(w['site'])}, "
                        f"{esc(w['location'])}, fire watch "
                        f"{esc(w['watcher'])} until {esc(_until_text(w))}, "
                        f"latest check smoke or fire "
                        f"{esc(w['last_checked_at'])}, not signed off</p>"
                    )
                continue
            days = (today - until.date()).days
            last = ""
            if w["last_checked_at"]:
                result = (
                    "smoke or fire"
                    if w["last_result"] == "smoke_or_fire"
                    else str(w["last_result"])
                )
                last = f", latest check {esc(result)} {esc(w['last_checked_at'])}"
            watch_lines.append(
                f"<p class='overdue'><a href='/fire-watch/{w['id']}'>"
                f"{esc(w['permit_id'])}</a> — {esc(w['site'])}, "
                f"{esc(w['location'])}, fire watch "
                f"{esc(w['watcher'])} until {esc(_until_text(w))}, "
                f"{days} day{'s' if days != 1 else ''} "
                f"past watch-until, not signed off{last}</p>"
            )
        sections.section("Fire watches past watch-until", overdue="".join(watch_lines))
        sections.section("Fire watches with smoke or fire found", "".join(smoke_lines))
        # A failed item is out of service until a passing
        # inspection; it stays named on the morning list, not
        # only on the equipment screen.
        failed_items = conn.execute(
            "SELECT e.item_id, e.kind, e.site, i.inspection_date, "
            "i.notes FROM equipment_items e JOIN equipment_inspections i "
            "ON i.item_id=e.id AND i.void_reason='' "
            "WHERE e.retired_reason='' AND i.result='fail' AND i.id=("
            "SELECT i2.id FROM equipment_inspections i2 "
            "WHERE i2.item_id=e.id AND i2.void_reason='' "
            "ORDER BY i2.inspection_date DESC, i2.id DESC LIMIT 1) "
            "ORDER BY i.inspection_date, e.item_id"
        ).fetchall()

        def failed_line(r: Row) -> str:
            days = (today - date.fromisoformat(str(r["inspection_date"]))).days
            return (
                f"<p class='overdue'><a href='/equipment'>"
                f"{esc(r['item_id'])}</a> — {esc(r['kind'])}, "
                f"{esc(r['site'])}, failed inspection "
                f"{esc(r['inspection_date'])}"
                + (f" ({esc(r['notes'])})" if r["notes"] else "")
                + f", out of service {days} "
                f"day{'s' if days != 1 else ''}, returns only after "
                "a passing inspection</p>"
            )

        sections.section(
            "Out of service equipment", "".join(failed_line(r) for r in failed_items)
        )
        # Inspection due is not failed, but the item is not
        # cleared either; it stays named on the morning list
        # until a passing inspection is recorded. Failed items
        # are named once, in the card above.
        late_items: list[str] = []
        today_items: list[str] = []
        due_lines: list[str] = []
        for item in conn.execute(
            "SELECT * FROM equipment_items WHERE retired_reason='' ORDER BY item_id"
        ).fetchall():
            latest = conn.execute(
                "SELECT * FROM equipment_inspections WHERE item_id=? "
                "AND void_reason='' ORDER BY inspection_date DESC, "
                "id DESC LIMIT 1",
                (item["id"],),
            ).fetchone()
            label, next_due, cleared = equipment_state(item, latest, today)
            if cleared or (latest is not None and latest["result"] == "fail"):
                continue
            overdue_note = ""
            if next_due == today.isoformat():
                label = "inspection due today"
            elif label.startswith("overdue"):
                days = (today - date.fromisoformat(next_due)).days
                overdue_note = f", {days} day{'s' if days != 1 else ''} overdue"
            items = (
                late_items
                if overdue_note
                else (today_items if next_due == today.isoformat() else due_lines)
            )
            items.append(
                f"<p class='overdue'><a href='/equipment'>"
                f"{esc(item['item_id'])}</a> — {esc(item['kind'])}, "
                f"{esc(item['site'])}, {esc(label)}, due "
                f"{esc(next_due)}{overdue_note}</p>"
            )
        sections.section(
            "Equipment inspections due",
            other="".join(due_lines),
            overdue="".join(late_items),
            due_today="".join(today_items),
        )
        # A lock or tag applied before today and not released is
        # still isolating equipment this morning; it stays named
        # on Today until a release is recorded on its own screen.
        overnight_locks = conn.execute(
            "SELECT e.id, e.lock_id, e.equipment, e.device_kind, "
            "e.applied_by, e.applied_at, s.name site_name FROM "
            "loto_entries e JOIN sites s ON s.id=e.site_id "
            "WHERE e.withdrawn=0 AND e.released_at='' "
            "AND substr(e.applied_at,1,10)<? "
            "ORDER BY e.applied_at, e.lock_id",
            (today.isoformat(),),
        ).fetchall()

        def lock_line(r: Row) -> str:
            return (
                f"<p class='overdue'><a href='/loto/{r['id']}'>"
                f"{esc(r['lock_id'])}</a> — {esc(r['device_kind'])}, "
                f"{esc(r['equipment'])}, {esc(r['site_name'])}, "
                f"applied by {esc(r['applied_by'])} "
                f"{esc(r['applied_at'])}, still locked</p>"
            )

        sections.section(
            "Lockout/tagout still locked",
            "".join(lock_line(r) for r in overnight_locks),
        )
        # Expired training and missing toolbox attendance stay
        # named on the morning list until an outcome is recorded
        # (retraining supersedes, attendance corrected); nothing
        # clears them overnight. An owner-review date counts the
        # same way training_state counts it: due today, expired
        # once passed, named as an owner review, never as an
        # OSHA expiry.
        return body, today, undecided, late, planned
