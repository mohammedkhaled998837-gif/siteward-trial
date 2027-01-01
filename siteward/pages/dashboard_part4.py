"""Today dashboard sections, part 4 (split from dashboard)."""

from datetime import date

from .common import Connection, PageMixin, Row, esc
from .drills_csv import next_due as drill_next_due
from .emergency_card_actions import next_review as card_next_review
from .fall_board_actions import board_state as fall_board_state


class DashboardPart4Mixin(PageMixin):
    def _dashboard_part4(self, conn: Connection, today: date, body: str) -> str:
        fall_latest: dict[int, Row] = {}
        for row in conn.execute(
            "SELECT * FROM fall_area_checks WHERE withdrawn=0 ORDER BY checked_date, id"
        ):
            fall_latest[int(row["area_pk"])] = row
        fall_lines: list[str] = []
        fall_never: list[str] = []
        fall_due_today: list[str] = []
        fall_overdue: list[str] = []
        for area in conn.execute(
            "SELECT a.*, s.name site_name FROM fall_areas a "
            "JOIN sites s ON s.id=a.site_id ORDER BY a.area_id"
        ):
            latest = fall_latest.get(int(area["id"]))
            category, due, days = fall_board_state(area, latest, today)
            if category == "check due today" and latest is not None:
                # Due today is named the same morning, before it
                # turns overdue tomorrow, until a check is recorded.
                fall_due_today.append(
                    f"<p class='overdue'>"
                    f"<a href='/fall-board/{area['id']}'>"
                    f"{esc(area['area_id'])}</a> — "
                    f"{esc(area['location'])}, {esc(area['site_name'])}, "
                    f"last ready {esc(latest['checked_date'])}, "
                    f"check due today {esc(due)}</p>"
                )
                continue
            if category == "overdue" and latest is not None:
                fall_overdue.append(
                    f"<p class='overdue'>"
                    f"<a href='/fall-board/{area['id']}'>"
                    f"{esc(area['area_id'])}</a> — "
                    f"{esc(area['location'])}, {esc(area['site_name'])}, "
                    f"last ready {esc(latest['checked_date'])}, "
                    f"check due {esc(due)}, "
                    f"{days} day{'s' if days != 1 else ''} overdue</p>"
                )
                continue
            if category == "never checked":
                waited = days or 0
                when = (
                    "opened today"
                    if waited == 0
                    else f"opened {esc(area['opened_date'])}, "
                    f"{waited} day{'s' if waited != 1 else ''} ago"
                )
                fall_never.append(
                    f"<p class='overdue'>"
                    f"<a href='/fall-board/{area['id']}'>"
                    f"{esc(area['area_id'])}</a> — "
                    f"{esc(area['location'])}, {esc(area['site_name'])}, "
                    f"<b class='overdue'>never checked</b>, {when}</p>"
                )
                continue
            if category != "not ready" or latest is None:
                continue
            fall_lines.append(
                f"<p class='overdue'>"
                f"<a href='/fall-board/{area['id']}'>"
                f"{esc(area['area_id'])}</a> — "
                f"{esc(area['location'])}, {esc(area['site_name'])}, "
                f"<b class='overdue'>not ready</b> — failed "
                f"{esc(latest['checked_date'])} "
                f"({days} day{'s' if days != 1 else ''} ago): "
                f"{esc(latest['findings'])}</p>"
            )
        body += (
            "<div class='card'><h2>Fall-protection areas not ready</h2>"
            + ("".join(fall_lines) or "<p>None.</p>")
            + "</div>"
            "<div class='card'><h2>Fall-protection areas "
            "never checked</h2>" + ("".join(fall_never) or "<p>None.</p>") + "</div>"
            "<div class='card'><h2>Fall-protection checks due today</h2>"
            + ("".join(fall_due_today) or "<p>None.</p>")
            + "</div>"
            "<div class='card'><h2>Fall-protection checks overdue</h2>"
            + ("".join(fall_overdue) or "<p>None.</p>")
            + "</div>"
        )
        # A present chemical with no SDS file on record stays
        # named on the morning list until the SDS is attached or
        # the chemical is removed (1910.1200(g)(1)); the same
        # present-and-no-file rule the chemicals screen uses.
        sds_missing = conn.execute(
            "SELECT c.*, s.name site_name FROM chemicals c "
            "JOIN sites s ON s.id=c.site_id "
            "WHERE c.status='present' AND c.sds_data IS NULL "
            "ORDER BY s.name, c.product_identifier"
        ).fetchall()

        def sds_line(r: Row) -> str:
            return (
                f"<p class='overdue'><a href='/chemicals'>"
                f"{esc(r['product_identifier'])}</a> — "
                f"{esc(r['work_area'])}, {esc(r['site_name'])}, "
                "SDS missing</p>"
            )

        body += (
            "<div class='card'><h2>Chemicals with no SDS on file</h2>"
            + ("".join(sds_line(r) for r in sds_missing) or "<p>None.</p>")
            + "</div>"
        )
        # A present chemical expiring today is named on the
        # morning list before it becomes past expiry tomorrow,
        # until it is removed or replaced.
        expiring_today = conn.execute(
            "SELECT c.*, s.name site_name FROM chemicals c "
            "JOIN sites s ON s.id=c.site_id "
            "WHERE c.status='present' "
            "AND c.container_expiry_date=? "
            "ORDER BY s.name, c.product_identifier",
            (today.isoformat(),),
        ).fetchall()

        def expiring_line(r: Row) -> str:
            return (
                f"<p class='overdue'><a href='/chemicals'>"
                f"{esc(r['product_identifier'])}</a> — "
                f"{esc(r['work_area'])}, {esc(r['site_name'])}, "
                f"container expiry {esc(r['container_expiry_date'])}, "
                "expiring today, still present</p>"
            )

        body += (
            "<div class='card'><h2>Chemical containers "
            "expiring today</h2>"
            + ("".join(expiring_line(r) for r in expiring_today) or "<p>None.</p>")
            + "</div>"
        )
        # A present chemical past the expiry date printed on its
        # container (copied in by the manager; no interval is
        # assumed) stays named until it is removed or replaced.
        past_expiry = conn.execute(
            "SELECT c.*, s.name site_name FROM chemicals c "
            "JOIN sites s ON s.id=c.site_id "
            "WHERE c.status='present' "
            "AND c.container_expiry_date<>'' "
            "AND c.container_expiry_date<? "
            "ORDER BY c.container_expiry_date, s.name, "
            "c.product_identifier",
            (today.isoformat(),),
        ).fetchall()

        def expiry_line(r: Row) -> str:
            days = (today - date.fromisoformat(str(r["container_expiry_date"]))).days
            return (
                f"<p class='overdue'><a href='/chemicals'>"
                f"{esc(r['product_identifier'])}</a> — "
                f"{esc(r['work_area'])}, {esc(r['site_name'])}, "
                f"container expiry {esc(r['container_expiry_date'])}, "
                f"{days} day{'s' if days != 1 else ''} past expiry, "
                "still present</p>"
            )

        body += (
            "<div class='card'><h2>Chemical containers past expiry</h2>"
            + ("".join(expiry_line(r) for r in past_expiry) or "<p>None.</p>")
            + "</div>"
        )
        # A site whose next drill is due today, or past the
        # manager-entered drill cadence, stays named on the
        # morning list until a new drill is recorded; the
        # cadence itself is never assumed.
        drill_today_lines: list[str] = []
        drill_lines: list[str] = []
        seen_sites: set[object] = set()
        for drill in conn.execute(
            "SELECT d.*, s.name site_name FROM emergency_drills d "
            "JOIN sites s ON s.id=d.site_id WHERE d.withdrawn=0 "
            "ORDER BY d.site_id, d.drill_date DESC, d.id DESC"
        ).fetchall():
            if drill["site_id"] in seen_sites:
                continue
            seen_sites.add(drill["site_id"])
            due = drill_next_due(drill)
            if due > today.isoformat():
                continue
            if due == today.isoformat():
                drill_today_lines.append(
                    f"<p class='overdue'><a href='/drills/{drill['id']}'>"
                    f"{esc(drill['drill_id'])}</a> — "
                    f"{esc(drill['site_name'])}, last drill "
                    f"{esc(drill['drill_date'])}, next drill due today "
                    f"({esc(due)})</p>"
                )
                continue
            days = (today - date.fromisoformat(due)).days
            drill_lines.append(
                f"<p class='overdue'><a href='/drills/{drill['id']}'>"
                f"{esc(drill['drill_id'])}</a> — "
                f"{esc(drill['site_name'])}, last drill "
                f"{esc(drill['drill_date'])}, next due {esc(due)}, "
                f"{days} day{'s' if days != 1 else ''} overdue</p>"
            )
        body += (
            "<div class='card'><h2>Emergency drill due today</h2>"
            + ("".join(drill_today_lines) or "<p>None.</p>")
            + "</div>"
        )
        body += (
            "<div class='card'><h2>Emergency drills overdue</h2>"
            + ("".join(drill_lines) or "<p>None.</p>")
            + "</div>"
        )
        # A drill finding at or past its entered due date that
        # was never converted (or whose action was withdrawn)
        # stays named on the morning list until a live
        # corrective action carries it in the overdue-actions
        # card; due today is named before it is overdue
        # tomorrow, and a withdrawn drill's findings leave
        # with it.
        finding_today_lines: list[str] = []
        finding_lines: list[str] = []
        for finding in conn.execute(
            "SELECT f.*, d.drill_id AS drill_code, d.id AS drill_pk, "
            "s.name site_name, a.status AS action_status "
            "FROM drill_findings f "
            "JOIN emergency_drills d ON d.id=f.drill_id "
            "JOIN sites s ON s.id=d.site_id "
            "LEFT JOIN actions a ON a.id=f.action_id "
            "WHERE d.withdrawn=0 "
            "AND (a.id IS NULL OR a.status NOT IN ('open', 'closed')) "
            "AND f.due_date<=? ORDER BY f.due_date, f.id",
            (today.isoformat(),),
        ).fetchall():
            days = (today - date.fromisoformat(finding["due_date"])).days
            line = (
                f"<a href='/drills/{finding['drill_pk']}'>"
                f"{esc(finding['drill_code'])}</a> — "
                f"{esc(finding['site_name'])}, {esc(finding['finding'])} "
                f"({esc(finding['owner'])}), due {esc(finding['due_date'])}, "
            )
            state = (
                f"its corrective action #{finding['action_id']} was withdrawn"
                if finding["action_status"] is not None
                else "not yet converted"
            )
            if days == 0:
                finding_today_lines.append(f"<p>{line}due today, {state}</p>")
            else:
                finding_lines.append(
                    f"<p class='overdue'>{line}"
                    f"{days} day{'s' if days != 1 else ''} overdue, "
                    f"{state}</p>"
                )
        body += (
            "<div class='card'><h2>Drill findings due today, "
            "not yet converted</h2>"
            + ("".join(finding_today_lines) or "<p>None.</p>")
            + "</div>"
            "<div class='card'><h2>Drill findings overdue, "
            "not yet converted</h2>"
            + ("".join(finding_lines) or "<p>None.</p>")
            + "</div>"
        )
        # People still missing at a drill muster stay named on
        # the morning list until each is accounted for on the
        # drill screen (1926.35(b)(3) accounting for all
        # employees); a drill whose totals still show missing
        # is named even before anyone is named on the roll.
        muster_lines: list[str] = []
        for drill in conn.execute(
            "SELECT d.*, s.name site_name FROM emergency_drills d "
            "JOIN sites s ON s.id=d.site_id WHERE d.withdrawn=0 "
            "ORDER BY d.drill_date, d.id"
        ).fetchall():
            missing_named = conn.execute(
                "SELECT person_name, muster_point FROM drill_muster "
                "WHERE drill_id=? AND withdrawn=0 AND status='missing' "
                "ORDER BY person_name",
                (drill["id"],),
            ).fetchall()
            missing_total = drill["expected_headcount"] - drill["accounted_headcount"]
            if missing_total <= 0 and not missing_named:
                continue
            names = ", ".join(
                f"{esc(row['person_name'])} at {esc(row['muster_point'])}"
                for row in missing_named
            )
            muster_lines.append(
                f"<p class='overdue'><a href='/drills/{drill['id']}'>"
                f"{esc(drill['drill_id'])}</a> — "
                f"{esc(drill['site_name'])}, drill "
                f"{esc(drill['drill_date'])}, expected "
                f"{drill['expected_headcount']}, accounted "
                f"{drill['accounted_headcount']}, missing "
                f"{max(missing_total, len(missing_named))}"
                + (f": {names}" if names else "")
                + "</p>"
            )
        body += (
            "<div class='card'><h2>Drill muster missing</h2>"
            + ("".join(muster_lines) or "<p>None.</p>")
            + "</div>"
        )
        # A live emergency card at or past its manager-entered
        # review interval stays named on the morning list,
        # assembly point included, until the card is re-verified
        # on its screen; due today is named before it is overdue
        # tomorrow, and the interval itself is never assumed
        # (1926.35 names none).
        card_lines: list[str] = []
        card_due_today: list[str] = []
        for card in conn.execute(
            "SELECT c.*, s.name site_name FROM emergency_cards c "
            "JOIN sites s ON s.id=c.site_id WHERE c.withdrawn=0 "
            "ORDER BY s.name, c.card_id"
        ).fetchall():
            due = card_next_review(card)
            if due > today.isoformat():
                continue
            line = (
                f"<a href='/emergency-card/{card['id']}'>"
                f"{esc(card['card_id'])}</a> — "
                f"assembly point {esc(card['assembly_point'])}, "
                f"{esc(card['site_name'])}, verified "
                f"{esc(card['verified_date'])}, review due "
                f"{esc(due)}, "
            )
            if due == today.isoformat():
                card_due_today.append(f"<p>{line}due today</p>")
                continue
            days = (today - date.fromisoformat(due)).days
            card_lines.append(
                f"<p class='overdue'>{line}{days} "
                f"day{'s' if days != 1 else ''} overdue</p>"
            )
        body += (
            "<div class='card'><h2>Assembly point review due today</h2>"
            + ("".join(card_due_today) or "<p>None.</p>")
            + "</div>"
        )
        body += (
            "<div class='card'><h2>Assembly point review overdue</h2>"
            + ("".join(card_lines) or "<p>None.</p>")
            + "</div>"
        )
        # An open site with no live emergency card at all stays
        # named on the morning list until a card is recorded on
        # its screen; a withdrawn card is not a live card, and a
        # site not yet opened or already closed is not named.
        missing_card_lines: list[str] = []
        for site in conn.execute(
            "SELECT s.id, s.name, s.opened_date FROM sites s "
            "WHERE s.opened_date<>'' AND s.opened_date<=? "
            "AND (s.closed_date='' OR s.closed_date>?) "
            "AND NOT EXISTS (SELECT 1 FROM emergency_cards c "
            "WHERE c.site_id=s.id AND c.withdrawn=0) "
            "ORDER BY s.opened_date, s.name",
            (today.isoformat(), today.isoformat()),
        ).fetchall():
            days = (today - date.fromisoformat(str(site["opened_date"]))).days
            missing_card_lines.append(
                f"<p class='overdue'>"
                f"<a href='/emergency-card'>{esc(site['name'])}</a> — "
                f"opened {esc(site['opened_date'])}, {days} "
                f"day{'s' if days != 1 else ''} since opening, "
                "no emergency card on file</p>"
            )
        body += (
            "<div class='card'><h2>Sites with no emergency card</h2>"
            + ("".join(missing_card_lines) or "<p>None.</p>")
            + "</div>"
        )
        # A live card at an open site whose contacts are all
        # withdrawn (or never added) names nobody to call, so it
        # stays named here until a live contact stands on it;
        # withdrawing the card hands the site to the no-card line
        # above instead. A closed or not-yet-open site is not
        # named, matching that line.
        return body
