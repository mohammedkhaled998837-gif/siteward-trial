"""Today dashboard sections, part 3 (split from dashboard)."""

from datetime import date
from typing import cast

from ..importing_common import identity_key
from .board_equipment_common import equipment_status
from .common import Connection, PageMixin, Row, esc
from .electrical_board_actions import KINDS as ELECTRICAL_KINDS
from .gfci_actions import item_flags
from .heat_plan_actions import gaps as heat_plan_gaps
from .ppe_actions import due_date as ppe_due_date
from .ppe_actions import issue_status as ppe_issue_status
from .tool_board_actions import KINDS as TOOL_KINDS


class DashboardPart3Mixin(PageMixin):
    def _dashboard_part3(self, conn: Connection, today: date, body: str) -> str:
        open_entries = conn.execute(
            "SELECT e.entry_id, e.space, e.entrants, e.attendant, "
            "p.permit_id, p.ends_at FROM confined_entries e "
            "JOIN permits p ON p.id=e.permit_pk "
            "WHERE e.withdrawn=0 AND e.exited_at='' "
            "AND substr(p.ends_at,1,10)<? ORDER BY p.ends_at, e.entry_id",
            (today.isoformat(),),
        ).fetchall()

        def entry_line(r: Row) -> str:
            days = (today - date.fromisoformat(str(r["ends_at"])[:10])).days
            return (
                f"<p class='overdue'><a href='/confined-entries'>"
                f"{esc(r['entry_id'])}</a> — {esc(r['space'])}, inside: "
                f"{esc(r['entrants'])}, attendant {esc(r['attendant'])}, "
                f"permit {esc(r['permit_id'])} ended "
                f"{esc(r['ends_at'])}, {days} "
                f"day{'s' if days != 1 else ''} past permit end, still "
                "unclosed</p>"
            )

        body += (
            "<div class='card'><h2>Confined-space entries open past "
            "permit end</h2>"
            + ("".join(entry_line(r) for r in open_entries) or "<p>None.</p>")
            + "</div>"
        )
        # A GFCI / assured-grounding item due today, overdue for
        # its entered test interval, or do-not-use after a failed
        # test, stays named on the morning list until a pass is
        # recorded on its own screen (1926.404(b)(1)); status
        # comes from the same item_flags the GFCI register uses,
        # and due today is named before it is overdue. An
        # assured-grounding item with a required kind never
        # recorded is named from its in-service date, because
        # those tests are due before first use
        # (1926.404(b)(1)(iii)(E)), not when the entered
        # interval passes.
        gfci_tests: dict[int, list[Row]] = {}
        for t in conn.execute("SELECT * FROM gfci_tests ORDER BY tested_date, id"):
            gfci_tests.setdefault(int(t["item_pk"]), []).append(t)
        gfci_attention = []
        gfci_due_today = []
        for item in conn.execute(
            "SELECT g.*, s.name site_name FROM gfci_items g "
            "JOIN sites s ON s.id=g.site_id "
            "ORDER BY g.in_service_date, g.id"
        ):
            flags = item_flags(
                item, gfci_tests.get(int(item["id"]), []), today.isoformat()
            )
            if flags["live"] and (
                flags["overdue_days"]
                or flags["do_not_use"]
                or (
                    flags["missing_kinds"]
                    and str(item["in_service_date"]) <= today.isoformat()
                    and flags["due"] != today.isoformat()
                )
            ):
                gfci_attention.append((item, flags))
            elif flags["live"] and flags["due"] == today.isoformat():
                gfci_due_today.append((item, flags))

        def gfci_line(item: Row, flags: dict[str, object]) -> str:
            failed = cast("list[Row]", flags["failed"])
            if flags["do_not_use"] and failed:
                detail = "<b class='overdue'>do not use</b> — failed " + "; ".join(
                    f"{esc(t['test_kind'])} {esc(t['tested_date'])}: {esc(t['defect'])}"
                    for t in failed
                )
            elif flags["missing_kinds"] and not flags["overdue_days"]:
                missing = cast("tuple[str, ...]", flags["missing_kinds"])
                detail = (
                    "; ".join(
                        f"<b class='overdue'>{esc(kind.replace('_', ' '))} "
                        "never tested</b>"
                        for kind in missing
                    )
                    + f", in service {esc(item['in_service_date'])}"
                )
            else:
                days = int(flags["overdue_days"])  # type: ignore[call-overload]
                detail = (
                    f"test due {esc(flags['due'])}, "
                    f"<b class='overdue'>overdue by {days} "
                    f"day{'s' if days != 1 else ''}</b>"
                )
            return (
                f"<p class='overdue'><a href='/gfci/{item['id']}'>"
                f"{esc(item['item_id'])}</a> — {esc(item['location'])}, "
                f"{esc(item['site_name'])}, {detail}</p>"
            )

        def gfci_due_line(item: Row, flags: dict[str, object]) -> str:
            return (
                f"<p class='overdue'><a href='/gfci/{item['id']}'>"
                f"{esc(item['item_id'])}</a> — {esc(item['location'])}, "
                f"{esc(item['site_name'])}, test due "
                f"{esc(flags['due'])}, due today</p>"
            )

        body += (
            "<div class='card'><h2>GFCI tests due today</h2>"
            + (
                "".join(gfci_due_line(i, fl) for i, fl in gfci_due_today)
                or "<p>None.</p>"
            )
            + "</div>"
        )
        body += (
            "<div class='card'><h2>GFCI tests overdue or do not use</h2>"
            + ("".join(gfci_line(i, fl) for i, fl in gfci_attention) or "<p>None.</p>")
            + "</div>"
        )
        # An electrical installation past its entered inspection
        # interval, or do-not-use after a failed inspection,
        # stays named on the morning list until a pass is
        # recorded on its own screen; status comes from the same
        # equipment_status the electrical board uses.
        electrical_latest: dict[int, Row] = {}
        for row in conn.execute(
            "SELECT * FROM electrical_inspections WHERE withdrawn=0 "
            "ORDER BY inspected_date, id"
        ):
            electrical_latest[int(row["installation_id"])] = row
        electrical_lines: list[str] = []
        electrical_due_today: list[str] = []
        for item in conn.execute(
            "SELECT e.*, s.name site_name FROM "
            "electrical_installations e JOIN sites s "
            "ON s.id=e.site_id ORDER BY e.id"
        ):
            latest = electrical_latest.get(int(item["id"]))
            key, label, due = equipment_status(item, latest, today)
            if key not in ("due_today", "overdue", "failed"):
                continue
            if key == "failed" and latest is not None:
                detail = (
                    f"<b class='overdue'>do not use</b> — failed "
                    f"{esc(latest['inspected_date'])}: "
                    f"{esc(latest['defect'])}"
                )
            elif key == "due_today":
                detail = f"inspection due {esc(due)}, {esc(label)}"
            else:
                detail = (
                    f"inspection due {esc(due)}, <b class='overdue'>{esc(label)}</b>"
                )
            line = (
                f"<p class='overdue'>"
                f"<a href='/electrical-board/{item['id']}'>"
                f"{esc(item['installation_id'])}</a> — "
                f"{esc(ELECTRICAL_KINDS.get(item['kind'], item['kind']))}, "
                f"{esc(item['location'])}, {esc(item['site_name'])}, "
                f"{detail}</p>"
            )
            if key == "due_today":
                electrical_due_today.append(line)
            else:
                electrical_lines.append(line)
        body += (
            "<div class='card'><h2>Electrical inspections due today</h2>"
            + ("".join(electrical_due_today) or "<p>None.</p>")
            + "</div>"
        )
        body += (
            "<div class='card'><h2>Electrical inspections overdue "
            "or do not use</h2>"
            + ("".join(electrical_lines) or "<p>None.</p>")
            + "</div>"
        )
        # A tool past its entered inspection interval, or
        # do-not-use after a failed inspection, stays named on
        # the morning list until a pass is recorded on its own
        # screen; status comes from the same equipment_status
        # the tool board uses.
        tool_latest: dict[int, Row] = {}
        for row in conn.execute(
            "SELECT * FROM tool_inspections WHERE withdrawn=0 "
            "ORDER BY inspected_date, id"
        ):
            tool_latest[int(row["tool_pk"])] = row
        tool_lines: list[str] = []
        tool_due_today: list[str] = []
        for item in conn.execute(
            "SELECT t.*, s.name site_name FROM tools t "
            "JOIN sites s ON s.id=t.site_id ORDER BY t.id"
        ):
            latest = tool_latest.get(int(item["id"]))
            key, label, due = equipment_status(item, latest, today)
            if key == "due_today":
                # Due today is not overdue yet, but the
                # inspection is owed today; name it this
                # morning, not tomorrow when it turns overdue.
                tool_due_today.append(
                    f"<p><a href='/tool-board/{item['id']}'>"
                    f"{esc(item['tool_id'])}</a> — "
                    f"{esc(item['name'])}, "
                    f"{esc(TOOL_KINDS.get(item['kind'], item['kind']))}, "
                    f"{esc(item['location'])}, {esc(item['site_name'])}, "
                    f"inspection due today {esc(due)}, {esc(label)}, "
                    "not yet overdue</p>"
                )
                continue
            if key not in ("overdue", "failed"):
                continue
            if key == "failed" and latest is not None:
                detail = (
                    f"<b class='overdue'>do not use</b> — failed "
                    f"{esc(latest['inspected_date'])}: "
                    f"{esc(latest['defect'])}"
                )
            else:
                detail = (
                    f"inspection due {esc(due)}, <b class='overdue'>{esc(label)}</b>"
                )
            tool_lines.append(
                f"<p class='overdue'>"
                f"<a href='/tool-board/{item['id']}'>"
                f"{esc(item['tool_id'])}</a> — "
                f"{esc(item['name'])}, "
                f"{esc(TOOL_KINDS.get(item['kind'], item['kind']))}, "
                f"{esc(item['location'])}, {esc(item['site_name'])}, "
                f"{detail}</p>"
            )
        body += (
            "<div class='card'><h2>Tool inspections due today</h2>"
            + ("".join(tool_due_today) or "<p>None.</p>")
            + "</div>"
        )
        body += (
            "<div class='card'><h2>Tool inspections overdue "
            "or do not use</h2>" + ("".join(tool_lines) or "<p>None.</p>") + "</div>"
        )
        # A live PPE issue at or past its entered replacement
        # interval stays named on the morning list, with its
        # wearer, until a replacement issue is recorded on its
        # own screen; due today is named before it is overdue
        # tomorrow. The due date and status come from the same
        # helpers the PPE screen uses.
        ppe_lines: list[str] = []
        ppe_due_today: list[str] = []
        for issue in conn.execute(
            "SELECT p.*, w.full_name AS worker_name FROM ppe_issues p "
            "LEFT JOIN workers w ON w.employee_id=p.employee_id "
            "ORDER BY p.issued_date, p.id"
        ):
            due = ppe_due_date(issue)
            if ppe_issue_status(issue) != "live" or due > today.isoformat():
                continue
            if due == today.isoformat():
                ppe_due_today.append(
                    f"<p><a href='/ppe/{issue['id']}'>"
                    f"{esc(issue['issue_id'])}</a> — "
                    f"{esc(issue['item'])}, {esc(issue['worker_name'])} "
                    f"({esc(issue['employee_id'])}), replacement due "
                    f"{esc(due)}, due today</p>"
                )
                continue
            days = (today - date.fromisoformat(due)).days
            ppe_lines.append(
                f"<p class='overdue'>"
                f"<a href='/ppe/{issue['id']}'>"
                f"{esc(issue['issue_id'])}</a> — "
                f"{esc(issue['item'])}, {esc(issue['worker_name'])} "
                f"({esc(issue['employee_id'])}), replacement due "
                f"{esc(due)}, <b class='overdue'>{days} "
                f"day{'s' if days != 1 else ''} overdue</b></p>"
            )
        body += (
            "<div class='card'><h2>PPE replacements due today</h2>"
            + ("".join(ppe_due_today) or "<p>None.</p>")
            + "</div>"
        )
        body += (
            "<div class='card'><h2>PPE replacements overdue</h2>"
            + ("".join(ppe_lines) or "<p>None.</p>")
            + "</div>"
        )
        # An open site with workers on its roster and no live
        # heat-plan check recorded for today stays named on the
        # morning list until today's check is recorded on the
        # heat-plan screen; no interval or quantity is assumed,
        # only the recorded check for the day itself.
        heat_lines: list[str] = []
        for site in conn.execute(
            "SELECT s.id, s.name, "
            "(SELECT COUNT(*) FROM workers w WHERE w.site_id=s.id) "
            "worker_count, "
            "(SELECT MAX(h.check_date) FROM heat_plan_checks h "
            "WHERE h.site_id=s.id AND h.withdrawn=0 "
            "AND h.check_date<=?) last_check "
            "FROM sites s WHERE s.opened_date<>'' "
            "AND s.opened_date<=? "
            "AND (s.closed_date='' OR s.closed_date>?) "
            "AND EXISTS (SELECT 1 FROM workers w WHERE w.site_id=s.id) "
            "AND NOT EXISTS (SELECT 1 FROM heat_plan_checks h "
            "WHERE h.site_id=s.id AND h.withdrawn=0 "
            "AND h.check_date=?) ORDER BY s.name",
            (today.isoformat(),) * 4,
        ):
            count = int(site["worker_count"])
            last = site["last_check"]
            heat_lines.append(
                f"<p class='overdue'><a href='/heat-plan'>"
                f"{esc(site['name'])}</a> — {count} "
                f"worker{'s' if count != 1 else ''}, "
                + (
                    f"last heat-plan check {esc(last)}, "
                    if last
                    else "no heat-plan check recorded, "
                )
                + "none today</p>"
            )
        body += (
            "<div class='card'><h2>Heat-plan check missing today</h2>"
            + ("".join(heat_lines) or "<p>None.</p>")
            + "</div>"
        )
        # A heat-plan check that found an element not ready
        # stays named on the morning list, like a fall area not
        # ready: recording today's check clears the missing card
        # above, so without this the crew's water, shade, rest or
        # emergency gap reads clean. The latest live check per
        # site and shift carries it, until a later all-ready
        # check for that site and shift stands.
        latest_heat: dict[tuple[int, str], Row] = {}
        for row in conn.execute(
            "SELECT h.*, s.name site_name FROM heat_plan_checks h "
            "JOIN sites s ON s.id=h.site_id "
            "WHERE h.withdrawn=0 AND h.check_date<=? "
            "AND s.opened_date<>'' AND s.opened_date<=? "
            "AND (s.closed_date='' OR s.closed_date>?) "
            "ORDER BY h.check_date, h.id",
            (today.isoformat(),) * 3,
        ):
            latest_heat[(int(row["site_id"]), identity_key(row["shift"]))] = row
        heat_gap_lines: list[str] = []
        for row in sorted(
            latest_heat.values(),
            key=lambda r: (str(r["check_date"]), str(r["site_name"]), str(r["shift"])),
        ):
            missing_elements = heat_plan_gaps(row)
            if not missing_elements:
                continue
            days = (today - date.fromisoformat(str(row["check_date"]))).days
            when = "today" if days == 0 else f"{days} day{'s' if days != 1 else ''} ago"
            heat_gap_lines.append(
                f"<p class='overdue'><a href='/heat-plan/{row['id']}'>"
                f"{esc(row['check_id'])}</a> — {esc(row['site_name'])}, "
                f"{esc(row['shift'])} shift, checked "
                f"{esc(row['check_date'])} ({when}) by "
                f"{esc(row['checked_by'])}, "
                f"<b class='overdue'>{esc(', '.join(missing_elements))} "
                "not ready</b>"
                + (
                    f", corrective action: {esc(row['corrective_action'])}"
                    if row["corrective_action"]
                    else ""
                )
                + "</p>"
            )
        body += (
            "<div class='card'><h2>Heat-plan checks with gaps</h2>"
            + ("".join(heat_gap_lines) or "<p>None.</p>")
            + "</div>"
        )
        # A fall-protection area whose latest standing check is
        # not ready stays named on the morning list, out of
        # service, until a passing check is recorded on its own
        # screen; the state comes from the same board_state the
        # fall board uses. An area opened and never checked is
        # named the same way: board_state counts it never
        # checked from its opened date, so it must not read
        # clean here while the board counts it unchecked.
        return body
