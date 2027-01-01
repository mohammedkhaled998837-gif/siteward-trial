"""Site records outside a site life, split from store_cases."""

import sqlite3

from .importing import identity_key


def site_records_outside(
    conn: sqlite3.Connection,
    site_id: int | str,
    opened: str = "",
    closed: str = "",
) -> list[tuple[str, str]]:
    """(kind, date) live records at a site dated before an opening
    date or after a closure date. No happened record (hours,
    inspection, observation, case, toolbox talk, meeting, drill,
    and the rest below) can be dated outside the site's life, so
    moving the opening later or closing earlier must not strand the
    records already there."""
    found = []

    def outside(day: str) -> bool:
        return bool((opened and day < opened) or (closed and day > closed))

    # Hours count in the month their period starts, so a period
    # starting inside the site's life is not stranded by a closure
    # falling inside that period; a period starting outside is.
    for r in conn.execute(
        "SELECT period_start FROM hours_entries WHERE site_id=?", (site_id,)
    ):
        if outside(r["period_start"]):
            found.append(("hours period", r["period_start"]))
    for table, column, kind, live in (
        ("incidents", "incident_date", "injury case", "withdrawn=0"),
        ("inspections", "inspection_date", "inspection", "withdrawn=0"),
        ("observations", "observed_date", "observation", "withdrawn=0"),
        ("hazard_reports", "reported_date", "hazard report", "withdrawn=0"),
        ("toolbox_talks", "talk_date", "toolbox talk", "withdrawn=0"),
        ("committee_meetings", "meeting_date", "meeting", "withdrawn=0"),
        ("emergency_drills", "drill_date", "drill", "withdrawn=0"),
        ("exposure_samples", "sampled_date", "exposure sample", "withdrawn=0"),
        ("job_hazard_analyses", "prepared_date", "JHA", "status != 'withdrawn'"),
        (
            "job_hazard_analyses",
            "review_date",
            "JHA review",
            "status != 'withdrawn' AND review_date<>''",
        ),
        (
            "job_hazard_analyses",
            "sign_date",
            "JHA sign-off",
            "status != 'withdrawn' AND sign_date<>''",
        ),
        ("lone_worker_shifts", "work_date", "lone shift", "withdrawn=0"),
        (
            "lone_worker_shifts",
            "substr(returned_at,1,10)",
            "lone return",
            "withdrawn=0 AND returned_at<>''",
        ),
        ("safety_walks", "walk_date", "safety walk", "withdrawn=0"),
        (
            "sub_orientation_sessions",
            "session_date",
            "orientation session",
            "withdrawn=0",
        ),
        ("visitor_entries", "substr(entry_at,1,10)", "visitor entry", "withdrawn=0"),
        (
            "visitor_entries",
            "substr(departed_at,1,10)",
            "visitor sign-out",
            "withdrawn=0 AND departed_at<>''",
        ),
        ("weather_stops", "substr(stopped_at,1,10)", "weather stop", "withdrawn=0"),
        (
            "weather_stops",
            "substr(resumed_at,1,10)",
            "weather resume",
            "withdrawn=0 AND resumed_at<>''",
        ),
        ("loto_entries", "substr(applied_at,1,10)", "lockout", "withdrawn=0"),
        (
            "loto_entries",
            "substr(transferred_at,1,10)",
            "lockout transfer",
            "withdrawn=0 AND transferred_at<>''",
        ),
        (
            "loto_entries",
            "substr(released_at,1,10)",
            "lockout release",
            "withdrawn=0 AND released_at<>''",
        ),
        (
            "loto_entries",
            "substr(transferred_at,1,10)",
            "lockout transfer",
            "withdrawn=0 AND transferred_at<>''",
        ),
        ("emergency_cards", "verified_date", "emergency card", "withdrawn=0"),
        ("visitor_inductions", "induction_date", "visitor induction", "withdrawn=0"),
        (
            "visitor_inductions",
            "ack_date",
            "visitor induction acknowledgement",
            "withdrawn=0 AND ack_date<>''",
        ),
        ("scaffolds", "erected_date", "scaffold", "withdrawn=0"),
        ("excavations", "opened_date", "excavation", "withdrawn=0"),
        ("fall_areas", "opened_date", "fall area", "withdrawn=0"),
        ("first_aid_kits", "placed_date", "first-aid kit", "withdrawn=0"),
        ("gfci_items", "in_service_date", "GFCI item", "withdrawn=0"),
        (
            "electrical_installations",
            "in_service_date",
            "electrical installation",
            "withdrawn=0",
        ),
        ("tools", "in_service_date", "tool", "withdrawn=0"),
        ("heat_plan_checks", "check_date", "heat plan check", "withdrawn=0"),
        ("heat_readings", "substr(measured_at,1,10)", "heat reading", "withdrawn=0"),
        ("lift_plans", "planned_date", "lift plan", "withdrawn=0"),
        (
            "lift_plans",
            "completed_date",
            "lift completion",
            "withdrawn=0 AND completed_date<>''",
        ),
        (
            "lift_plans",
            "approved_date",
            "lift approval",
            "withdrawn=0 AND approved_date<>''",
        ),
    ):
        for r in conn.execute(
            f"SELECT {column} AS day FROM {table} WHERE site_id=? AND {live}",
            (site_id,),
        ):
            if r["day"] and outside(r["day"]):
                found.append((kind, r["day"]))
    for r in conn.execute(
        "SELECT i.inspected_date AS day FROM scaffold_inspections i "
        "JOIN scaffolds s ON s.id=i.scaffold_pk "
        "WHERE s.site_id=? AND s.withdrawn=0 AND i.withdrawn=0",
        (site_id,),
    ):
        if r["day"] and outside(r["day"]):
            found.append(("scaffold inspection", r["day"]))
    for r in conn.execute(
        "SELECT c.checked_date AS day FROM first_aid_checks c "
        "JOIN first_aid_kits k ON k.id=c.kit_pk "
        "WHERE k.site_id=? AND k.withdrawn=0 AND c.withdrawn=0",
        (site_id,),
    ):
        if r["day"] and outside(r["day"]):
            found.append(("first-aid check", r["day"]))
    # A standing finding's closure is work done at the walk's
    # site: closing a finding dated after closure is refused, so
    # closing the site before a standing closure would strand it
    # the same way. Its due date is planned and binds nothing.
    for r in conn.execute(
        "SELECT f.closed_date AS day FROM safety_findings f "
        "JOIN safety_walks w ON w.id=f.walk_id "
        "WHERE w.site_id=? AND w.withdrawn=0 AND f.withdrawn=0 "
        "AND f.closed_date<>''",
        (site_id,),
    ):
        if r["day"] and outside(r["day"]):
            found.append(("safety finding closure", r["day"]))
    # A standing corrective action's closure is work verified at
    # its site: closing an action dated after closure is refused,
    # so closing the site before a standing closure would strand
    # it the same way. Its due date is planned and binds only an
    # opening moved past it, below.
    for r in conn.execute(
        "SELECT closed_date AS day FROM actions "
        "WHERE site_id=? AND status='closed' AND closed_date<>''",
        (site_id,),
    ):
        if r["day"] and outside(r["day"]):
            found.append(("corrective action closure", r["day"]))
    # A standing orientation acknowledgement is given at the
    # session's site: recording one dated after closure is
    # refused, so closing the site before a standing
    # acknowledgement would strand it the same way.
    for r in conn.execute(
        "SELECT a.ack_date AS day FROM sub_orientation_attendees a "
        "JOIN sub_orientation_sessions s ON s.id=a.session_id "
        "WHERE s.site_id=? AND s.withdrawn=0 AND a.withdrawn=0 "
        "AND a.ack_date<>''",
        (site_id,),
    ):
        if r["day"] and outside(r["day"]):
            found.append(("orientation acknowledgement", r["day"]))
    # A standing follow-up's done date is work done at the
    # incident's site: completing one dated after closure is
    # refused, so closing the site before a standing done date
    # would strand it the same way. Its due date is planned.
    for r in conn.execute(
        "SELECT f.done_date AS day FROM incident_followups f "
        "JOIN incidents i ON i.id=f.incident_id "
        "WHERE i.site_id=? AND i.withdrawn=0 AND f.withdrawn=0 "
        "AND f.done_date<>''",
        (site_id,),
    ):
        if r["day"] and outside(r["day"]):
            found.append(("incident follow-up done", r["day"]))
    for r in conn.execute(
        "SELECT c.checked_date AS day FROM lift_checklist_items c "
        "JOIN lift_plans p ON p.id=c.plan_pk "
        "WHERE p.site_id=? AND p.withdrawn=0 AND c.withdrawn=0 "
        "AND c.checked_date<>''",
        (site_id,),
    ):
        if r["day"] and outside(r["day"]):
            found.append(("lift checklist check", r["day"]))
    for r in conn.execute(
        "SELECT i.inspected_date AS day FROM excavation_inspections i "
        "JOIN excavations e ON e.id=i.excavation_pk "
        "WHERE e.site_id=? AND e.withdrawn=0 AND i.withdrawn=0",
        (site_id,),
    ):
        if r["day"] and outside(r["day"]):
            found.append(("excavation inspection", r["day"]))
    for r in conn.execute(
        "SELECT t.tested_date AS day FROM gfci_tests t "
        "JOIN gfci_items g ON g.id=t.item_pk "
        "WHERE g.site_id=? AND g.withdrawn=0 AND t.withdrawn=0",
        (site_id,),
    ):
        if r["day"] and outside(r["day"]):
            found.append(("GFCI test", r["day"]))
    for r in conn.execute(
        "SELECT c.checked_date AS day FROM fall_area_checks c "
        "JOIN fall_areas a ON a.id=c.area_pk "
        "WHERE a.site_id=? AND a.withdrawn=0 AND c.withdrawn=0",
        (site_id,),
    ):
        if r["day"] and outside(r["day"]):
            found.append(("fall check", r["day"]))
    for r in conn.execute(
        "SELECT i.inspected_date AS day FROM tool_inspections i "
        "JOIN tools t ON t.id=i.tool_pk "
        "WHERE t.site_id=? AND t.withdrawn=0 AND i.withdrawn=0",
        (site_id,),
    ):
        if r["day"] and outside(r["day"]):
            found.append(("tool inspection", r["day"]))
    for r in conn.execute(
        "SELECT i.inspected_date AS day FROM electrical_inspections i "
        "JOIN electrical_installations e ON e.id=i.installation_id "
        "WHERE e.site_id=? AND e.withdrawn=0 AND i.withdrawn=0",
        (site_id,),
    ):
        if r["day"] and outside(r["day"]):
            found.append(("electrical inspection", r["day"]))
    for r in conn.execute(
        "SELECT o.completed_date AS day FROM plan_occurrences o "
        "JOIN plan_items i ON i.id=o.item_id "
        "WHERE i.site_id=? AND o.status='completed'",
        (site_id,),
    ):
        if r["day"] and outside(r["day"]):
            found.append(("plan occurrence", r["day"]))
    # A standing open occurrence due outside the site's life
    # would sit in the planned denominator with nobody able to
    # complete it, as an event occurrence due there is refused
    # at generation; closing before it (or opening after it)
    # strands it the same way. A cancelled or missed occurrence
    # due there authorizes nothing and does not block.
    for r in conn.execute(
        "SELECT o.due_date AS day FROM plan_occurrences o "
        "JOIN plan_items i ON i.id=o.item_id "
        "WHERE i.site_id=? AND o.status='open'",
        (site_id,),
    ):
        if r["day"] and outside(r["day"]):
            found.append(("plan occurrence due", r["day"]))
    for r in conn.execute(
        "SELECT substr(c.checked_at,1,10) AS day "
        "FROM lone_worker_checkins c "
        "JOIN lone_worker_shifts s ON s.id=c.shift_id "
        "WHERE s.site_id=? AND s.withdrawn=0",
        (site_id,),
    ):
        if r["day"] and outside(r["day"]):
            found.append(("lone check-in", r["day"]))
    for r in conn.execute(
        "SELECT removed_date AS day FROM chemicals "
        "WHERE site_id=? AND status='removed'",
        (site_id,),
    ):
        if r["day"] and outside(r["day"]):
            found.append(("chemical removal", r["day"]))
    # Permits name their site in text, not by id; a standing
    # permit's start is its lifecycle date, and its end is the
    # last moment it authorizes work: closing before that end
    # would leave it authorizing work at a closed establishment,
    # as issuing or extending it past closure already refuses.
    # A closed or cancelled permit's end authorizes nothing.
    site_row = conn.execute("SELECT name FROM sites WHERE id=?", (site_id,)).fetchone()
    if site_row is not None:
        for r in conn.execute(
            "SELECT substr(starts_at,1,10) AS day, "
            "substr(ends_at,1,10) AS end_day, state FROM permits "
            "WHERE site=? AND state IN ('issued','open','suspended','closed')",
            (site_row["name"],),
        ):
            if r["day"] and outside(r["day"]):
                found.append(("permit", r["day"]))
            if (
                closed
                and r["state"] in ("issued", "open", "suspended")
                and r["end_day"]
                and r["end_day"] > closed
            ):
                found.append(("permit end", r["end_day"]))
        # A confined entry hangs off its permit, which names the
        # site in text; its entry and exit days are its dates.
        for r in conn.execute(
            "SELECT substr(e.entered_at,1,10) AS entered, "
            "substr(e.exited_at,1,10) AS exited "
            "FROM confined_entries e JOIN permits p ON p.id=e.permit_pk "
            "WHERE p.site=? AND e.withdrawn=0",
            (site_row["name"],),
        ):
            if r["entered"] and outside(r["entered"]):
                found.append(("confined entry", r["entered"]))
            if r["exited"] and outside(r["exited"]):
                found.append(("confined exit", r["exited"]))
        # A standing reading was tested at the permit's site
        # too: recording one tested outside site life is
        # refused, so moving the opening past its tested day
        # would strand it the same way.
        for r in conn.execute(
            "SELECT substr(x.tested_at,1,10) AS day "
            "FROM confined_readings x "
            "JOIN confined_entries e ON e.id=x.entry_pk "
            "JOIN permits p ON p.id=e.permit_pk "
            "WHERE p.site=? AND e.withdrawn=0",
            (site_row["name"],),
        ):
            if r["day"] and outside(r["day"]):
                found.append(("confined reading", r["day"]))
        # Equipment names its site in text too; a standing
        # equipment inspection dated outside the site's life
        # strands a closure moved before it.
        key = identity_key(site_row["name"])
        for r in conn.execute(
            "SELECT i.inspection_date AS day, e.site AS site, "
            "e.kind AS kind "
            "FROM equipment_inspections i "
            "JOIN equipment_items e ON e.id=i.item_id "
            "WHERE i.void_reason='' AND e.retired_reason=''"
        ):
            if identity_key(r["site"] or "") == key and outside(r["day"]):
                label = (
                    "ladder inspection"
                    if identity_key(r["kind"] or "") == "ladder"
                    else "equipment inspection"
                )
                found.append((label, r["day"]))
        # A fire watch's work end and its sign-off are both
        # happened moments at the permit's site: signing off
        # dated after closure is refused, so closing before a
        # standing sign-off would strand it the same way.
        for r in conn.execute(
            "SELECT substr(fw.work_ended_at,1,10) AS day, "
            "substr(fw.completed_at,1,10) AS signed_off "
            "FROM fire_watches fw "
            "JOIN permits p ON p.id=fw.permit_pk "
            "WHERE p.site=? AND fw.withdrawn=0",
            (site_row["name"],),
        ):
            if r["day"] and outside(r["day"]):
                found.append(("fire watch", r["day"]))
            if r["signed_off"] and outside(r["signed_off"]):
                found.append(("fire watch sign-off", r["signed_off"]))
        # A standing timed check is a happened moment at the
        # permit's site too: recording one dated after closure
        # is refused, so closing before a standing check would
        # strand it the same way.
        for r in conn.execute(
            "SELECT substr(c.checked_at,1,10) AS day "
            "FROM fire_watch_checks c "
            "JOIN fire_watches fw ON fw.id=c.fire_watch_id "
            "JOIN permits p ON p.id=fw.permit_pk "
            "WHERE p.site=? AND fw.withdrawn=0 AND c.withdrawn=0",
            (site_row["name"],),
        ):
            if r["day"] and outside(r["day"]):
                found.append(("fire watch check", r["day"]))
        # An equipment assignment hangs off its item, which names
        # the site in text; its assigned and returned days are its
        # dates, and assigning dated after closure is refused, so
        # closing before either would strand the handover.
        for r in conn.execute(
            "SELECT a.assigned_date AS assigned, "
            "a.returned_date AS returned, e.site AS site "
            "FROM equipment_assignments a "
            "JOIN equipment_items e ON e.id=a.item_id"
        ):
            if identity_key(r["site"] or "") != key:
                continue
            if r["assigned"] and outside(r["assigned"]):
                found.append(("equipment assignment", r["assigned"]))
            if r["returned"] and outside(r["returned"]):
                found.append(("equipment return", r["returned"]))
    if opened:
        # An action's lifecycle date is its due date; open actions
        # due after a closure are faced on the closure form itself
        # (transferred or closed with evidence), so only an opening
        # moved after a due date strands one.
        for r in conn.execute(
            "SELECT due_date FROM actions WHERE site_id=? AND status<>'withdrawn'",
            (site_id,),
        ):
            if r["due_date"] < opened:
                found.append(("action", r["due_date"]))
    return sorted(found, key=lambda item: item[1])
