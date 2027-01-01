"""plan view pages."""

import unicodedata
from datetime import date

from .. import forms as formlib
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


def canonical_month(typed: str) -> str | None:
    """YYYY-MM spelling of a typed plan month, or None if not one.

    Arabic-Indic digits are read canonically, as elsewhere; the
    typed spelling itself is never compared against stored ISO
    due dates, which would silently show a month with occurrences
    as planned zero.
    """
    parts = typed.strip().split("-")
    if len(parts) != 2:
        return None
    year = formlib.canonical_whole_number(parts[0])
    mon = formlib.canonical_whole_number(parts[1])
    if year is None or mon is None or len(year) != 4 or len(mon) != 2:
        return None
    if not 1 <= int(mon) <= 12 or int(year) < 1:
        return None
    return f"{year}-{mon}"


class PlanViewMixin(PageMixin):
    def plan_page(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
    ) -> Response:
        # Presence as typed: a present-but-blank month/as-of is
        # refused by name below, never silently replaced by no
        # month or today; only an absent as-of means today. Guard
        # control characters as typed, before canonicalising the
        # month strips a whitespace control character (VT, FF,
        # NEL) into the clean month. Tab stays whitespace.
        typed_month = q.get("month", "")
        month = canonical_month(typed_month) or ""
        raw_as_of = q.get("as_of")
        as_of = raw_as_of if raw_as_of is not None else self.today_fn().isoformat()
        items = conn.execute(
            "SELECT i.*,s.name site_name FROM plan_items i JOIN sites s "
            "ON s.id=i.site_id ORDER BY i.id"
        ).fetchall()
        param_errors: list[str] = list(self._address_errors)
        refused: set[str] = set()
        for field, label, typed in (
            ("month", "Month", typed_month if "month" in q else None),
            ("as_of", "As-of date", raw_as_of),
        ):
            if typed is None:
                continue
            bad = next(
                (ch for ch in typed if ch != "\t" and unicodedata.category(ch) == "Cc"),
                None,
            )
            if bad is not None:
                refused.add(field)
                param_errors.append(
                    f"{label} contains control character "
                    f"U+{ord(bad):04X}, which is not text; "
                    "no summary is shown for it."
                )
            elif not typed.strip(" \t"):
                refused.add(field)
                param_errors.append(
                    f"{label} '{typed}' is blank; no summary is shown for it."
                )
        if typed_month and not month and "month" not in refused:
            param_errors.append(
                f"Month '{typed_month}' is not a calendar month "
                "(YYYY-MM); no summary is shown for it."
            )
        if raw_as_of and not self.valid_date(as_of) and "as_of" not in refused:
            param_errors.append(
                f"As-of date '{as_of}' is not a valid date; no summary is shown for it."
            )
        body = "<h1>Inspection plan</h1>" + self.setup_warnings(conn)
        if param_errors:
            body += self.errors_block(param_errors)
        body += (
            "<p>Frequent and regular inspections by designated "
            "competent persons: 1926.20(b)(2) "
            "(<a href='https://www.ecfr.gov/current/title-29/"
            "section-1926.20'>source</a>). Cited floors by item type: "
            "excavation 1926.651(k)(1) daily, scaffold "
            "1926.451(f)(3) each shift, crane 1926.1412(d) each "
            "shift + (e) monthly. Frequencies beyond a cited floor "
            "are the manager's named decision; nothing is "
            "preselected.</p>"
        )
        if items:
            body += (
                "<div class='card'><h2>Plan items</h2><table><tr>"
                "<th>Site</th><th>Area</th><th>Inspection</th>"
                "<th>Type</th><th>Basis</th><th>Frequency</th>"
                "<th>Owner</th><th>Active</th><th>Version</th></tr>"
            )
            for i in items:
                body += (
                    f"<tr><td>{esc(i['site_name'])}</td>"
                    f"<td>{esc(i['area'])}</td><td>{esc(i['title'])}</td>"
                    f"<td>{esc(i['item_type'])}</td>"
                    f"<td>{esc(i['basis'])}</td>"
                    f"<td>{esc(i['frequency_kind'])}</td>"
                    f"<td>{esc(i['owner'])}</td>"
                    f"<td>{esc(i['active_from'])} to "
                    f"{esc(i['active_to'])}</td>"
                    f"<td>{i['plan_version']}</td></tr>"
                )
                if i["item_type"] == "crane" and i["shift_duty_cover"] == "elsewhere":
                    body += (
                        "<tr><td colspan='9' class='warn'>Crane "
                        "monthly item: this plan does not cover the "
                        "shift duty (1926.1412(d)); shift inspections "
                        "are recorded elsewhere by the manager's "
                        "named setting.</td></tr>"
                    )
            body += "</table></div>"

        def opts(vals: list[tuple[str, str]]) -> str:
            return "".join(f"<option value='{v}'>{label}</option>" for v, label in vals)

        type_opts = opts(
            [
                ("general", "General/other"),
                ("excavation", "Excavation"),
                ("scaffold", "Scaffold"),
                ("crane", "Crane"),
            ]
        )
        freq_opts = opts(
            [
                ("weekly", "Weekly on weekday"),
                ("daily", "Daily"),
                ("each_shift", "Each shift"),
                ("monthly", "Monthly on anchor day"),
                ("every_n", "Every N days"),
                ("crane", "Crane: each shift + monthly"),
                ("event", "Event-triggered only"),
            ]
        )
        cal_opts = opts(
            [
                ("working", "Working days Mon-Fri (manager calendar)"),
                ("calendar", "Calendar days"),
            ]
        )
        comp_opts = opts([("yes", "Yes, recorded"), ("no", "No")])
        shift_opts = opts(
            [
                ("in_plan", "In this plan"),
                (
                    "elsewhere",
                    "Recorded elsewhere (report states not covered)",
                ),
            ]
        )
        body += (
            f"""<div class='card'><h2>Add plan item</h2>
<form method='post' action='/plan/items'>
<label>Site</label><select name='site_id'>"""
            f"""<option value=''>Choose</option>{self.site_options(conn)}</select>
<label>Area</label><input name='area'>
<label>What is inspected</label><input name='title'>
<label>Item type</label><select name='item_type'>"""
            f"""<option value=''>Choose</option>{type_opts}</select>
<label>Basis (citation or owner)</label><input name='basis'>
<label>Frequency</label><select name='frequency_kind'>"""
            f"""<option value=''>Choose</option>{freq_opts}</select>
<label>Weekday (0=Mon..6=Sun, weekly only)</label><input name='weekday'>
<label>Interval days (every N only)</label><input name='interval_days'>
<label>Anchor date (monthly/every N/crane)</label><input name='anchor_date' type='date'>
<label>Shifts per day</label><input name='shifts_per_day'>
<label>Calendar</label><select name='calendar'>"""
            f"""<option value=''>Choose</option>{cal_opts}</select>
<label>Owner (named person)</label><input name='owner'>
<label>Owner recorded competent for this type?</label>"""
            f"""<select name='competence_recorded'>"""
            f"""<option value=''>Choose</option>{comp_opts}</select>
<label>Active from</label><input name='active_from' type='date'>
<label>Active to</label><input name='active_to' type='date'>
<label>Plan version</label><input name='plan_version'>
<label>Crane monthly only: shift duty covered where?</label>"""
            f"""<select name='shift_duty_cover'>"""
            f"""<option value=''>Choose if crane monthly</option>{shift_opts}</select>
<button>Add plan item</button></form></div>
<div class='card'><h2>Generate month</h2>
<form method='post' action='/plan/generate'>
<label>Month (YYYY-MM)</label><input name='month' value='{esc(month)}'>
<button>Generate</button></form>
<form method='get' action='/plan'><label>View month</label>
<input name='month' value='{esc(month)}'><label>As of</label>
<input name='as_of' type='date' value='{esc(as_of)}'>
<button>View</button></form></div>"""
        )
        if month and not param_errors:
            rows = self._plan_rows(conn, month)
            s = rules.plan_summary(rows, as_of)
            body += (
                f"<div class='card'><h2>{esc(month)} as of "
                f"{esc(as_of)}</h2><p>Planned {s['planned']} = "
                f"{s['on_time']} + {s['late']} + {s['missed']} + "
                f"{s['overdue']} + {s['not_yet']} + {s['cancelled']} "
                f"(on time + late + missed + overdue-not-yet-decided "
                f"+ not yet due + cancelled-with-reason); "
                f"denominator {s['denominator']} "
                f"(planned {s['planned']} - cancelled "
                f"{s['cancelled']}); completion {s['completion']}; "
                f"on time {s['on_time_pct']}; event-triggered "
                f"{s['event']} (subset of planned {s['planned']} "
                f"— do not add).</p>"
            )
            # Identity line in fixture form: total = parts
            body += (
                f"<p>{s['planned']} = {s['on_time']} + {s['late']} + "
                f"{s['missed']} + {s['overdue']} + {s['not_yet']} + "
                f"{s['cancelled']}</p>"
            )
            for site in sorted({r["site_name"] for r in rows}):
                sub = [r for r in rows if r["site_name"] == site]
                ss = rules.plan_summary(sub, as_of)
                body += (
                    f"<p>{esc(site)}: completion {ss['completion']}; "
                    f"on time {ss['on_time_pct']}; denominator "
                    f"{ss['denominator']}.</p>"
                )
            body += (
                "<table><tr><th>Due</th><th>Site / area</th>"
                "<th>Inspection</th><th>Owner</th><th>Status</th>"
                "<th>Act</th></tr>"
            )
            history = self._plan_history(conn, [r["id"] for r in rows])
            for r in rows:
                status = r["status"]
                note = ""
                if status == "completed" and r["completed_date"] > r["due_date"]:
                    days = (
                        date.fromisoformat(r["completed_date"])
                        - date.fromisoformat(r["due_date"])
                    ).days
                    status = f"completed late {days} days"
                    note = f"late {days} days against original due date"
                if r["cancel_reason"]:
                    note = r["cancel_reason"]
                if r["trigger"]:
                    note = (note + " trigger: " + r["trigger"]).strip()
                if history.get(r["id"]):
                    # Every verb was written to the audit log with
                    # its reason; restoring clears the standing
                    # cancel/completed fields, never that record,
                    # so a restored occurrence still names what
                    # happened to it and why.
                    note = (note + " " + history[r["id"]]).strip()
                moved = " moved to " + esc(r["display_due"]) if r["display_due"] else ""
                body += (
                    f"<tr><td>{esc(r['due_date'])}"
                    f"{' shift ' + esc(r['shift']) if r['shift'] else ''}"
                    f"{moved}</td>"
                    f"<td>{esc(r['site_name'])} / {esc(r['area'])}</td>"
                    f"<td>{esc(r['title'])}</td><td>{esc(r['owner'])}</td>"
                    f"<td>{esc(status)} {esc(note)}</td><td>"
                    f"<form method='post' action='/plan/occurrences/"
                    f"{r['id']}/complete'><input name='completed_date' "
                    f"type='date'><input name='completed_by' "
                    f"placeholder='Completed by'><input "
                    f"name='equipment_decision' placeholder='Crane "
                    f"not-used decision if late monthly'>"
                    f"<button>Complete</button></form>"
                    f"<form method='post' action='/plan/occurrences/"
                    f"{r['id']}/missed'><input name='reason' "
                    f"placeholder='Missed reason'><button>Missed</button>"
                    f"</form><form method='post' action='/plan/"
                    f"occurrences/{r['id']}/cancel'><input name='reason' "
                    f"placeholder='Cancel reason'><button>Cancel</button>"
                    f"</form><form method='post' action='/plan/"
                    f"occurrences/{r['id']}/restore'><input name='reason' "
                    f"placeholder='Restore reason'><button>Restore</button>"
                    f"</form><form method='post' action='/plan/"
                    f"occurrences/{r['id']}/move'><input "
                    f"name='display_due' type='date'><input name='reason' "
                    f"placeholder='Move reason'><button>Move display "
                    f"due</button></form></td></tr>"
                )
            body += "</table></div>"
        return self.html("Inspection plan", body)

    def _plan_history(
        self, conn: Connection, occurrence_ids: list[int]
    ) -> dict[int, str]:
        if not occurrence_ids:
            return {}
        marks = ",".join("?" for _ in occurrence_ids)
        events = conn.execute(
            "SELECT entity_id, event, detail FROM audit_log "
            "WHERE entity='plan_occurrence' "
            f"AND entity_id IN ({marks}) ORDER BY id",
            [str(i) for i in occurrence_ids],
        ).fetchall()
        history: dict[int, list[str]] = {}
        for e in events:
            history.setdefault(int(e["entity_id"]), []).append(
                f"{e['event']}: {e['detail']}"
            )
        return {k: "; ".join(v) for k, v in history.items()}

    def _plan_rows(self, conn: Connection, month: str) -> list[Row]:
        return conn.execute(
            "SELECT o.*,i.area,i.title,i.owner,i.item_type,s.name site_name "
            "FROM plan_occurrences o JOIN plan_items i ON i.id=o.item_id "
            "JOIN sites s ON s.id=i.site_id WHERE substr(o.due_date,1,7)=? "
            "ORDER BY o.due_date,o.id",
            (month,),
        ).fetchall()
