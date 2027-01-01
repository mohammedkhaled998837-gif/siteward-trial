"""Today dashboard sections, part 2 (split from dashboard)."""

from datetime import date, timedelta
from typing import cast

from .common import Connection, PageMixin, Row, esc
from .first_aid_actions import kit_flags


class DashboardPart2Mixin(PageMixin):
    def _dashboard_part2(self, conn: Connection, today: date, body: str) -> str:
        expired_training = conn.execute(
            "SELECT t.record_id, t.worker_id, t.topic, t.expiry_kind, "
            "t.expiry_or_review_date, w.full_name FROM "
            "training_records t LEFT JOIN workers w "
            "ON w.employee_id=t.worker_id WHERE t.withdrawn=0 "
            "AND t.superseded_by='' AND t.expiry_kind IN "
            "('osha_calendar','card_expiry','owner_review') "
            "AND t.expiry_or_review_date<>'' "
            "AND t.expiry_or_review_date<=? "
            "ORDER BY t.expiry_or_review_date, t.record_id",
            (today.isoformat(),),
        ).fetchall()
        # Training expiring today is named that morning, not
        # silent until it is expired tomorrow.
        expiring_training = [
            r
            for r in expired_training
            if str(r["expiry_or_review_date"]) == today.isoformat()
        ]
        expired_training = [
            r
            for r in expired_training
            if str(r["expiry_or_review_date"]) < today.isoformat()
        ]

        # A worker whose training expired while assigned to an
        # open permit is named with that assignment, so the
        # morning list shows the permit work at stake.
        open_permits: dict[str, list[str]] = {}
        for p in conn.execute(
            "SELECT permit_id, workers FROM permits "
            "WHERE state='open' ORDER BY permit_id"
        ).fetchall():
            for worker_id in str(p["workers"]).split(";"):
                worker_id = worker_id.strip()
                if worker_id:
                    open_permits.setdefault(worker_id, []).append(str(p["permit_id"]))

        def training_line(r: Row) -> str:
            days = (today - date.fromisoformat(str(r["expiry_or_review_date"]))).days
            who = (
                f"{esc(r['full_name'])} ({esc(r['worker_id'])})"
                if r["full_name"]
                else esc(r["worker_id"])
            )
            assigned = open_permits.get(str(r["worker_id"]), [])
            assignment = (
                ", assigned to open permit " + ", ".join(esc(p) for p in assigned)
                if assigned
                else ""
            )
            if r["expiry_kind"] == "owner_review":
                when = (
                    f"owner review due today {esc(r['expiry_or_review_date'])}"
                    if days == 0
                    else f"owner review date {esc(r['expiry_or_review_date'])} "
                    f"passed, {days} day{'s' if days != 1 else ''} ago, "
                    "still expired"
                )
            else:
                when = (
                    f"expires today {esc(r['expiry_or_review_date'])}"
                    if days == 0
                    else f"expired {esc(r['expiry_or_review_date'])}, {days} "
                    f"day{'s' if days != 1 else ''} ago, still expired"
                )
            return (
                f"<p class='overdue'><a href='/training'>"
                f"{esc(r['record_id'])}</a> — {who}, "
                f"{esc(r['topic'])}, {when}"
                f"{assignment}</p>"
            )

        body += (
            "<div class='card'><h2>Training expiring today</h2>"
            + ("".join(training_line(r) for r in expiring_training) or "<p>None.</p>")
            + "</div>"
        )
        body += (
            "<div class='card'><h2>Expired training</h2>"
            + ("".join(training_line(r) for r in expired_training) or "<p>None.</p>")
            + "</div>"
        )
        # A recorded trigger event makes retraining due now, the
        # same way training_state counts it trigger-due; it stays
        # named here until retraining supersedes the record, like
        # expired training above. A trigger dated after today has
        # not happened yet and is not named.
        trigger_training = conn.execute(
            "SELECT t.record_id, t.worker_id, t.topic, "
            "t.trigger_event, t.trigger_date, w.full_name FROM "
            "training_records t LEFT JOIN workers w "
            "ON w.employee_id=t.worker_id WHERE t.withdrawn=0 "
            "AND t.superseded_by='' AND t.trigger_date<>'' "
            "AND t.trigger_date<=? "
            # training_state counts a passed dated expiry expired
            # before trigger-due; that record is already named in
            # the expired card, never twice.
            "AND NOT (t.expiry_kind IN "
            "('osha_calendar','card_expiry','owner_review') "
            "AND t.expiry_or_review_date<>'' "
            "AND t.expiry_or_review_date<?) "
            "ORDER BY t.trigger_date, t.record_id",
            (today.isoformat(), today.isoformat()),
        ).fetchall()

        def trigger_line(r: Row) -> str:
            days = (today - date.fromisoformat(str(r["trigger_date"]))).days
            who = (
                f"{esc(r['full_name'])} ({esc(r['worker_id'])})"
                if r["full_name"]
                else esc(r["worker_id"])
            )
            assigned = open_permits.get(str(r["worker_id"]), [])
            assignment = (
                ", assigned to open permit " + ", ".join(esc(p) for p in assigned)
                if assigned
                else ""
            )
            when = (
                "triggered today"
                if days == 0
                else f"{days} day{'s' if days != 1 else ''} ago"
            )
            return (
                f"<p class='overdue'><a href='/training'>"
                f"{esc(r['record_id'])}</a> — {who}, "
                f"{esc(r['topic'])}, retraining due: "
                f"{esc(r['trigger_event'])} on {esc(r['trigger_date'])}, "
                f"{when}{assignment}</p>"
            )

        body += (
            "<div class='card'><h2>Training retraining due (trigger)</h2>"
            + ("".join(trigger_line(r) for r in trigger_training) or "<p>None.</p>")
            + "</div>"
        )
        missing_toolbox = conn.execute(
            "SELECT a.employee_id, a.full_name, t.id talk_id, "
            "t.talk_date, t.topic, s.name site_name FROM "
            "toolbox_attendance a JOIN toolbox_talks t "
            "ON t.id=a.talk_id JOIN sites s ON s.id=t.site_id "
            "WHERE a.present=0 AND t.withdrawn=0 "
            "ORDER BY t.talk_date, a.full_name, a.employee_id"
        ).fetchall()

        def toolbox_line(r: Row) -> str:
            return (
                f"<p class='overdue'><a href='/toolbox/{r['talk_id']}'>"
                f"{esc(r['full_name'])} ({esc(r['employee_id'])})</a> "
                f"— missing from {esc(r['topic'])}, "
                f"{esc(r['site_name'])}, {esc(r['talk_date'])}, "
                "attendance still missing</p>"
            )

        body += (
            "<div class='card'><h2>Toolbox attendance missing</h2>"
            + ("".join(toolbox_line(r) for r in missing_toolbox) or "<p>None.</p>")
            + "</div>"
        )
        # A subcontractor worker who has not acknowledged the
        # orientation stays named on the morning list until the
        # acknowledgement is recorded on the session screen; no
        # expiry or refresher interval is assumed (none is
        # recorded), and nothing clears them overnight.
        pending_orientation = conn.execute(
            "SELECT a.person_name, a.trade, s.id session_pk, "
            "s.session_id, s.company_name, s.session_date, "
            "st.name site_name FROM sub_orientation_attendees a "
            "JOIN sub_orientation_sessions s ON s.id=a.session_id "
            "JOIN sites st ON st.id=s.site_id "
            "WHERE a.withdrawn=0 AND s.withdrawn=0 "
            "AND a.acknowledgement='not_acknowledged' "
            "ORDER BY s.session_date, a.person_name"
        ).fetchall()

        def orientation_line(r: Row) -> str:
            days = (today - date.fromisoformat(str(r["session_date"]))).days
            return (
                f"<p class='overdue'>"
                f"<a href='/subcontractor-orientation/{r['session_pk']}'>"
                f"{esc(r['person_name'])}</a> — {esc(r['trade'])}, "
                f"{esc(r['company_name'])}, {esc(r['site_name'])}, "
                f"session {esc(r['session_id'])} on "
                f"{esc(r['session_date'])}, {days} "
                f"day{'s' if days != 1 else ''} since the session, "
                "acknowledgement still pending</p>"
            )

        body += (
            "<div class='card'><h2>Subcontractor orientation pending</h2>"
            + (
                "".join(orientation_line(r) for r in pending_orientation)
                or "<p>None.</p>"
            )
            + "</div>"
        )
        # A crane lift planned for today and neither completed
        # nor withdrawn is named on the morning list before the
        # lift, not only once its date has passed.
        today_lifts = conn.execute(
            "SELECT l.id, l.plan_id, l.crane, l.planned_date, "
            "s.name site_name FROM lift_plans l "
            "LEFT JOIN sites s ON s.id=l.site_id "
            "WHERE l.withdrawn=0 AND l.completed_date='' "
            "AND l.planned_date=? "
            "ORDER BY l.plan_id",
            (today.isoformat(),),
        ).fetchall()
        body += (
            "<div class='card'><h2>Crane lifts planned today</h2>"
            + (
                "".join(
                    f"<p><a href='/lifts/{r['id']}'>"
                    f"{esc(r['plan_id'])}</a> — {esc(r['crane'])}, "
                    f"{esc(r['site_name'])}, planned "
                    f"{esc(r['planned_date'])}, still open</p>"
                    for r in today_lifts
                )
                or "<p>None.</p>"
            )
            + "</div>"
        )
        # A crane lift past its planned date and neither
        # completed nor withdrawn stays named on the morning
        # list until an outcome is recorded on its own screen.
        past_lifts = conn.execute(
            "SELECT l.id, l.plan_id, l.crane, l.planned_date, "
            "s.name site_name FROM lift_plans l "
            "LEFT JOIN sites s ON s.id=l.site_id "
            "WHERE l.withdrawn=0 AND l.completed_date='' "
            "AND l.planned_date<? "
            "ORDER BY l.planned_date, l.plan_id",
            (today.isoformat(),),
        ).fetchall()

        def lift_line(r: Row) -> str:
            days = (today - date.fromisoformat(str(r["planned_date"]))).days
            return (
                f"<p class='overdue'><a href='/lifts/{r['id']}'>"
                f"{esc(r['plan_id'])}</a> — {esc(r['crane'])}, "
                f"{esc(r['site_name'])}, planned "
                f"{esc(r['planned_date'])}, {days} "
                f"day{'s' if days != 1 else ''} past planned date, "
                "still open</p>"
            )

        body += (
            "<div class='card'><h2>Crane lifts past planned date</h2>"
            + ("".join(lift_line(r) for r in past_lifts) or "<p>None.</p>")
            + "</div>"
        )
        # Excavations need a daily competent-person inspection
        # (1926.651(k)(1)); one not inspected today stays named
        # on the morning list until today's inspection is
        # recorded, not only on the excavations screen.
        due_excavations = conn.execute(
            "SELECT e.id, e.excavation_id, e.location, "
            "e.opened_date, s.name site_name, "
            "(SELECT MAX(i.inspected_date) FROM "
            "excavation_inspections i WHERE i.excavation_pk=e.id "
            "AND i.withdrawn=0) last_date, "
            "(SELECT i.result FROM excavation_inspections i "
            "WHERE i.excavation_pk=e.id AND i.withdrawn=0 "
            "ORDER BY i.inspected_date DESC, i.id DESC LIMIT 1) "
            "last_result, "
            "(SELECT i.findings FROM excavation_inspections i "
            "WHERE i.excavation_pk=e.id AND i.withdrawn=0 "
            "ORDER BY i.inspected_date DESC, i.id DESC LIMIT 1) "
            "last_findings FROM excavations e "
            "JOIN sites s ON s.id=e.site_id WHERE e.withdrawn=0 "
            "AND e.opened_date<=? AND (NOT EXISTS (SELECT 1 FROM "
            "excavation_inspections i WHERE i.excavation_pk=e.id "
            "AND i.withdrawn=0 AND i.inspected_date=?) OR "
            "(SELECT i.result FROM excavation_inspections i "
            "WHERE i.excavation_pk=e.id AND i.withdrawn=0 "
            "ORDER BY i.inspected_date DESC, i.id DESC LIMIT 1)"
            "='hazard_found') "
            "ORDER BY e.opened_date, e.excavation_id",
            (today.isoformat(), today.isoformat()),
        ).fetchall()

        def excavation_line(r: Row) -> str:
            since = str(r["last_date"] or r["opened_date"])
            days = (today - date.fromisoformat(since)).days
            last_text = (
                f"last inspected {esc(r['last_date'])}, {days} "
                f"day{'s' if days != 1 else ''} ago"
                if r["last_date"]
                else f"never inspected, opened {esc(r['opened_date'])}"
            )
            if r["last_result"] == "hazard_found":
                detail = (
                    f"do-not-enter — hazard {esc(r['last_date'])}: "
                    f"{esc(r['last_findings'])}"
                )
            else:
                detail = f"{last_text}, daily inspection still due"
            return (
                f"<p class='overdue'><a href='/excavations/{r['id']}'>"
                f"{esc(r['excavation_id'])}</a> — "
                f"{esc(r['location'])}, {esc(r['site_name'])}, "
                f"{detail}</p>"
            )

        body += (
            "<div class='card'><h2>Excavations not inspected today or do-not-enter</h2>"
            + ("".join(excavation_line(r) for r in due_excavations) or "<p>None.</p>")
            + "</div>"
        )
        # A scaffold whose entered inspection interval ends
        # today or earlier, whose latest standing inspection
        # failed, or that has never been inspected at all,
        # stays named on the morning list until a pass is
        # recorded; a never-inspected scaffold does not wait
        # for its interval to pass before it is named.
        scaffold_rows = conn.execute(
            "SELECT sc.id, sc.tag_id, sc.location, sc.erected_date, "
            "sc.inspection_interval_days, s.name site_name, "
            "i.inspected_date, i.result, i.findings FROM scaffolds sc "
            "JOIN sites s ON s.id=sc.site_id "
            "LEFT JOIN scaffold_inspections i ON i.id=("
            "SELECT i2.id FROM scaffold_inspections i2 "
            "WHERE i2.scaffold_pk=sc.id AND i2.withdrawn=0 "
            "ORDER BY i2.inspected_date DESC, i2.id DESC LIMIT 1) "
            "WHERE sc.withdrawn=0 ORDER BY sc.erected_date, sc.tag_id"
        ).fetchall()

        def scaffold_line(r: Row) -> str | None:
            if r["result"] == "fail":
                detail = (
                    f"do not use — failed {esc(r['inspected_date'])}: "
                    f"{esc(r['findings'])}"
                )
            elif r["inspected_date"] is None:
                if str(r["erected_date"]) > today.isoformat():
                    return None
                detail = f"never inspected, erected {esc(r['erected_date'])}"
            else:
                start = date.fromisoformat(
                    str(r["inspected_date"] or r["erected_date"])
                )
                try:
                    due = start + timedelta(days=int(r["inspection_interval_days"]))
                except OverflowError:
                    return None
                if due > today:
                    return None
                if due == today:
                    detail = f"inspection due today {due.isoformat()}"
                else:
                    days = (today - due).days
                    detail = (
                        f"inspection due {due.isoformat()}, {days} "
                        f"day{'s' if days != 1 else ''} overdue"
                    )
            return (
                f"<p class='overdue'><a href='/scaffolds/{r['id']}'>"
                f"{esc(r['tag_id'])}</a> — {esc(r['location'])}, "
                f"{esc(r['site_name'])}, {detail}</p>"
            )

        scaffold_lines = [
            line for r in scaffold_rows if (line := scaffold_line(r)) is not None
        ]
        body += (
            "<div class='card'><h2>Scaffolds needing inspection</h2>"
            + ("".join(scaffold_lines) or "<p>None.</p>")
            + "</div>"
        )
        # A first-aid kit whose entered check falls due today
        # or earlier, incomplete after a missing-items check,
        # or never checked since it was placed, stays named on
        # the morning list until a complete check is recorded.
        kit_rows = conn.execute(
            "SELECT k.*, s.name site_name FROM first_aid_kits k "
            "JOIN sites s ON s.id=k.site_id WHERE k.withdrawn=0 "
            "ORDER BY k.placed_date, k.kit_id"
        ).fetchall()
        checks_by_kit: dict[int, list[Row]] = {}
        for check in conn.execute(
            "SELECT * FROM first_aid_checks ORDER BY checked_date, id"
        ):
            checks_by_kit.setdefault(int(check["kit_pk"]), []).append(check)

        def kit_line(kit: Row) -> str | None:
            flags = kit_flags(
                kit, checks_by_kit.get(int(kit["id"]), []), today.isoformat()
            )
            details = []
            if flags["never"] and str(kit["placed_date"]) <= today.isoformat():
                details.append(f"never checked, placed {esc(kit['placed_date'])}")
            if flags["incomplete"]:
                last = cast(Row | None, flags["last"])
                missing = last["missing_items"] if last is not None else ""
                details.append(
                    "incomplete" + (f", missing {esc(missing)}" if missing else "")
                )
            overdue_days = flags["overdue_days"]
            if isinstance(overdue_days, int) and overdue_days:
                details.append(
                    f"check due {esc(flags['due'])}, {overdue_days} "
                    f"day{'s' if overdue_days != 1 else ''} overdue"
                )
            elif str(flags["due"]) == today.isoformat():
                details.append(f"check due today {esc(flags['due'])}")
            if not details:
                return None
            return (
                f"<p class='overdue'><a href='/first-aid/{kit['id']}'>"
                f"{esc(kit['kit_id'])}</a> — {esc(kit['location'])}, "
                f"{esc(kit['site_name'])}, responsible "
                f"{esc(kit['responsible'])}, {', '.join(details)}</p>"
            )

        kit_lines = [line for kit in kit_rows if (line := kit_line(kit)) is not None]
        body += (
            "<div class='card'><h2>First-aid kits needing attention</h2>"
            + ("".join(kit_lines) or "<p>None.</p>")
            + "</div>"
        )
        # An entry still open past its permit end stays named on
        # the morning list with who is inside; only a recorded
        # exit clears it, nothing auto-exits overnight.
        return body
