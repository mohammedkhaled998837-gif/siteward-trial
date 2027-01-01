"""Today dashboard sections, part 5 (split from dashboard)."""

from datetime import date

from .committee_common import _next_due as committee_next_due
from .common import Connection, PageMixin, esc, fmt_moment, parse_moment
from .lone_workers import lone_slots
from .visitor_induction_actions import valid_through as induction_valid_through


class DashboardPart5Mixin(PageMixin):
    def _dashboard_part5(self, conn: Connection, today: date, body: str) -> str:
        no_contact_lines: list[str] = []
        for card in conn.execute(
            "SELECT c.id, c.card_id, c.assembly_point, "
            "s.name AS site_name FROM emergency_cards c "
            "JOIN sites s ON s.id=c.site_id "
            "WHERE c.withdrawn=0 AND s.opened_date<>'' "
            "AND s.opened_date<=? "
            "AND (s.closed_date='' OR s.closed_date>?) "
            "AND NOT EXISTS (SELECT 1 FROM emergency_contacts ct "
            "WHERE ct.card_id=c.id AND ct.withdrawn=0) "
            "ORDER BY s.name, c.card_id",
            (today.isoformat(), today.isoformat()),
        ).fetchall():
            no_contact_lines.append(
                f"<p class='overdue'>"
                f"<a href='/emergency-card/{card['id']}'>"
                f"{esc(card['card_id'])}</a> — "
                f"{esc(card['site_name'])}, assembly point "
                f"{esc(card['assembly_point'])}, no live contact</p>"
            )
        body += (
            "<div class='card'><h2>Emergency cards with no live "
            "contact</h2>" + ("".join(no_contact_lines) or "<p>None.</p>") + "</div>"
        )
        # A committee decision due today or overdue that was
        # never converted (or whose action was withdrawn) is
        # invisible in the actions cards above, so it stays
        # named here with its owner until the work is completed;
        # due today is named before it is overdue tomorrow. A
        # converted open action is already named above and is
        # not repeated.
        committee_lines: list[str] = []
        committee_due_today: list[str] = []
        for decision in conn.execute(
            "SELECT d.decision, d.owner, d.due_date, "
            "m.id meeting_pk, m.meeting_id, s.name site_name "
            "FROM committee_decisions d "
            "JOIN committee_meetings m ON m.id=d.meeting_id "
            "JOIN sites s ON s.id=m.site_id "
            "LEFT JOIN actions a ON a.id=d.action_id "
            "WHERE m.withdrawn=0 AND d.due_date<=? "
            "AND (a.id IS NULL OR a.status NOT IN ('open', 'closed')) "
            "ORDER BY d.due_date, d.id",
            (today.isoformat(),),
        ).fetchall():
            days = (today - date.fromisoformat(str(decision["due_date"]))).days
            line = (
                f"<a href='/committee/{decision['meeting_pk']}'>"
                f"{esc(decision['decision'])}</a> — owner "
                f"{esc(decision['owner'])}, {esc(decision['site_name'])}, "
                f"meeting {esc(decision['meeting_id'])}, due "
                f"{esc(decision['due_date'])}, "
            )
            if days == 0:
                committee_due_today.append(f"<p>{line}due today</p>")
                continue
            committee_lines.append(
                f"<p class='overdue'>{line}{days} "
                f"day{'s' if days != 1 else ''} overdue</p>"
            )
        body += (
            "<div class='card'><h2>Committee decisions due today</h2>"
            + ("".join(committee_due_today) or "<p>None.</p>")
            + "</div>"
        )
        body += (
            "<div class='card'><h2>Committee decisions overdue</h2>"
            + ("".join(committee_lines) or "<p>None.</p>")
            + "</div>"
        )
        # A site whose latest live committee meeting is past the
        # entered cadence is flagged on the committee list only,
        # so the missed meeting stays named here until the next
        # meeting is held and recorded; due today is named the
        # same morning, before it is overdue tomorrow.
        meeting_lines: list[str] = []
        meeting_due_today: list[str] = []
        for meeting in conn.execute(
            "SELECT m.*, s.name site_name FROM committee_meetings m "
            "JOIN sites s ON s.id=m.site_id "
            "WHERE m.withdrawn=0 AND NOT EXISTS ("
            "SELECT 1 FROM committee_meetings later "
            "WHERE later.site_id=m.site_id AND later.withdrawn=0 "
            "AND later.meeting_date>m.meeting_date) "
            "ORDER BY s.name, m.id"
        ).fetchall():
            due = committee_next_due(meeting)
            if due > today.isoformat():
                continue
            if due == today.isoformat():
                meeting_due_today.append(
                    f"<p><a href='/committee/{meeting['id']}'>"
                    f"{esc(meeting['meeting_id'])}</a> — "
                    f"{esc(meeting['site_name'])}, chair "
                    f"{esc(meeting['chair'])}, last held "
                    f"{esc(meeting['meeting_date'])}, next due "
                    f"{esc(due)}, due today</p>"
                )
                continue
            days = (today - date.fromisoformat(due)).days
            meeting_lines.append(
                f"<p class='overdue'>"
                f"<a href='/committee/{meeting['id']}'>"
                f"{esc(meeting['meeting_id'])}</a> — "
                f"{esc(meeting['site_name'])}, chair "
                f"{esc(meeting['chair'])}, last held "
                f"{esc(meeting['meeting_date'])}, next due "
                f"{esc(due)}, {days} "
                f"day{'s' if days != 1 else ''} overdue</p>"
            )
        body += (
            "<div class='card'><h2>Committee meeting due today</h2>"
            + ("".join(meeting_due_today) or "<p>None.</p>")
            + "</div>"
        )
        body += (
            "<div class='card'><h2>Committee meeting overdue</h2>"
            + ("".join(meeting_lines) or "<p>None.</p>")
            + "</div>"
        )
        # A lone shift that ended before today with missed
        # check-ins and no safe return is invisible on Today
        # unless named here: the worker stays on the morning
        # list until a check-in after the last missed due time
        # accounts for them or the safe return is recorded. The
        # missed slots themselves stay in the register history.
        lone_lines: list[str] = []
        for shift in conn.execute(
            "SELECT l.*, w.full_name, w.employee_id, s.name AS site_name "
            "FROM lone_worker_shifts l "
            "JOIN workers w ON w.id=l.worker_id "
            "JOIN sites s ON s.id=l.site_id "
            "WHERE l.withdrawn=0 AND l.work_date<? "
            "AND (l.returned_at IS NULL OR l.returned_at='') "
            "ORDER BY l.work_date, l.start_time, l.id",
            (today.isoformat(),),
        ).fetchall():
            end = parse_moment(f"{shift['work_date']}T{shift['end_time']}")
            if end is None:
                continue
            missed = [
                due
                for due, status, _met in lone_slots(conn, shift, end)
                if status == "missed"
            ]
            if not missed:
                continue
            accounted = any(
                (moment := parse_moment(str(row[0]))) is not None
                and moment > missed[-1]
                for row in conn.execute(
                    "SELECT checked_at FROM lone_worker_checkins WHERE shift_id=?",
                    (shift["id"],),
                )
            )
            if accounted:
                continue
            lone_lines.append(
                f"<p class='overdue'>"
                f"<a href='/lone-workers/{shift['id']}'>"
                f"{esc(shift['full_name'])}</a> "
                f"({esc(shift['employee_id'])}) — "
                f"{esc(shift['site_name'])}, {esc(shift['location'])}, "
                f"contact {esc(shift['contact_name'])}, "
                f"{len(missed)} missed check-in"
                f"{'s' if len(missed) != 1 else ''}, last due "
                f"{esc(fmt_moment(missed[-1]))}, not returned safe</p>"
            )
        body += (
            "<div class='card'><h2>Lone workers with missed "
            "check-ins</h2>" + ("".join(lone_lines) or "<p>None.</p>") + "</div>"
        )
        # A visitor or contractor who was never signed out stays
        # named on the morning list, host included, once the
        # entered expected departure date has passed or the entry
        # itself is from before today (still inside overnight),
        # until sign-out is recorded on the entry screen; the
        # expected departure is the one entered, never assumed.
        visitor_lines: list[str] = []
        for entry in conn.execute(
            "SELECT v.*, s.name site_name FROM visitor_entries v "
            "JOIN sites s ON s.id=v.site_id "
            "WHERE v.withdrawn=0 AND v.departed_at='' "
            "AND (substr(v.expected_departure,1,10)<? "
            "OR substr(v.entry_at,1,10)<?) "
            "ORDER BY v.entry_at, v.id",
            (today.isoformat(), today.isoformat()),
        ).fetchall():
            days = (
                today - date.fromisoformat(str(entry["expected_departure"])[:10])
            ).days
            standing = (
                f"{days} day{'s' if days != 1 else ''} past expected "
                "departure, still signed in"
                if days > 0
                else "still signed in overnight"
            )
            visitor_lines.append(
                f"<p class='overdue'>"
                f"<a href='/visitors/{entry['id']}'>"
                f"{esc(entry['entry_id'])}</a> — "
                f"{esc(entry['person_name'])} ({esc(entry['kind'])}), "
                f"{esc(entry['company'])}, {esc(entry['site_name'])}, "
                f"host {esc(entry['host'])}, entered "
                f"{esc(entry['entry_at'])}, expected departure "
                f"{esc(entry['expected_departure'])}, {standing}</p>"
            )
        body += (
            "<div class='card'><h2>Visitors still signed in</h2>"
            + ("".join(visitor_lines) or "<p>None.</p>")
            + "</div>"
        )
        # Work stopped for weather before today and never resumed
        # stays named on the morning list, like a lock left on
        # overnight: either the crew is still stood down or the
        # resume was never recorded, until a resume is recorded
        # on the stop screen. A stop from today is on the
        # register, not this overnight list.
        weather_lines: list[str] = []
        for row in conn.execute(
            "SELECT w.id, w.stop_id, w.condition, w.work_stopped, "
            "w.stopped_at, w.workers_affected, w.decided_by, "
            "s.name site_name FROM weather_stops w "
            "JOIN sites s ON s.id=w.site_id "
            "WHERE w.withdrawn=0 AND w.resumed_at='' "
            "AND substr(w.stopped_at,1,10)<? "
            "ORDER BY w.stopped_at, w.id",
            (today.isoformat(),),
        ).fetchall():
            weather_lines.append(
                f"<p class='overdue'>"
                f"<a href='/weather-stops/{row['id']}'>"
                f"{esc(row['stop_id'])}</a> — "
                f"{esc(row['work_stopped'])} stopped for "
                f"{esc(row['condition'])}, {esc(row['site_name'])}, "
                f"stopped {esc(row['stopped_at'])}, decided by "
                f"{esc(row['decided_by'])}, "
                f"{row['workers_affected']} workers affected, "
                "still stopped</p>"
            )
        body += (
            "<div class='card'><h2>Weather stops still stopped</h2>"
            + ("".join(weather_lines) or "<p>None.</p>")
            + "</div>"
        )
        # A live induction still awaiting acknowledgement past
        # its induction date stays named on the morning list
        # until the acknowledgement is recorded on its screen.
        induction_lines: list[str] = []
        for row in conn.execute(
            "SELECT v.id, v.induction_id, v.visitor_name, "
            "v.induction_date, s.name site_name "
            "FROM visitor_inductions v "
            "JOIN sites s ON s.id=v.site_id "
            "WHERE v.withdrawn=0 "
            "AND v.acknowledgement!='acknowledged' "
            "AND v.induction_date<? "
            "ORDER BY v.induction_date, v.id",
            (today.isoformat(),),
        ).fetchall():
            days = (today - date.fromisoformat(str(row["induction_date"]))).days
            induction_lines.append(
                f"<p class='overdue'>"
                f"<a href='/visitor-inductions/{row['id']}'>"
                f"{esc(row['visitor_name'])}</a> "
                f"({esc(row['induction_id'])}) — "
                f"{esc(row['site_name'])}, induction "
                f"{esc(row['induction_date'])}, pending "
                f"{days} day{'s' if days != 1 else ''}</p>"
            )
        body += (
            "<div class='card'><h2>Induction acknowledgement "
            "pending</h2>" + ("".join(induction_lines) or "<p>None.</p>") + "</div>"
        )
        # An acknowledged induction past the validity entered
        # for it is expired on its register; it stays named on
        # the morning list too, expiring today named that
        # morning, until a fresh induction or a correction
        # stands. Same valid-through the register reads.
        expired_induction_lines: list[str] = []
        expiring_induction_lines: list[str] = []
        for row in conn.execute(
            "SELECT v.*, s.name site_name FROM visitor_inductions v "
            "JOIN sites s ON s.id=v.site_id "
            "WHERE v.withdrawn=0 "
            "AND v.acknowledgement='acknowledged' "
            "ORDER BY v.induction_date, v.id"
        ).fetchall():
            through = induction_valid_through(row)
            if through.startswith("after "):
                continue
            days = (today - date.fromisoformat(through)).days
            if days < 0:
                continue
            when = (
                "expires today"
                if days == 0
                else f"expired {days} day{'s' if days != 1 else ''} ago"
            )
            line = (
                f"<p class='overdue'>"
                f"<a href='/visitor-inductions/{row['id']}'>"
                f"{esc(row['visitor_name'])}</a> "
                f"({esc(row['induction_id'])}) — "
                f"{esc(row['site_name'])}, induction "
                f"{esc(row['induction_date'])}, valid through "
                f"{esc(through)}, {when}</p>"
            )
            if days == 0:
                expiring_induction_lines.append(line)
            else:
                expired_induction_lines.append(line)
        body += (
            "<div class='card'><h2>Visitor inductions expiring "
            "today</h2>"
            + ("".join(expiring_induction_lines) or "<p>None.</p>")
            + "</div>"
        )
        body += (
            "<div class='card'><h2>Visitor inductions expired</h2>"
            + ("".join(expired_induction_lines) or "<p>None.</p>")
            + "</div>"
        )
        # An open safety-walk finding due today, or past the due
        # date set on the walk, stays named on the morning list
        # until it is closed with evidence on the walk screen;
        # due today is named before it turns overdue.
        return body
