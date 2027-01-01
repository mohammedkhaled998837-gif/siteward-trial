"""inspection detail page."""

from .common import Connection, Fields, Files, Response, Row, esc
from .inspection_detail_post import InspectionDetailPostMixin


class InspectionDetailMixin(InspectionDetailPostMixin):
    def inspection_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        inspection_id: str,
    ) -> Response:
        insp = conn.execute(
            "SELECT i.*, s.name site_name FROM inspections i "
            "JOIN sites s ON s.id=i.site_id WHERE i.id=?",
            (inspection_id,),
        ).fetchone()
        if insp is None:
            return self.html(
                "Not found", "<h1>Inspection not found</h1>", "404 Not Found"
            )
        response, error = self._inspection_detail_post(
            conn, method, f, files, inspection_id, insp
        )
        if response is not None:
            return response
        observations = conn.execute(
            "SELECT * FROM observations WHERE inspection_id=? ORDER BY id",
            (inspection_id,),
        ).fetchall()
        body = (
            f"<h1>Inspection — {esc(insp['site_name'])}, "
            f"{esc(insp['inspection_date'])}</h1>"
            f"<p>Inspector: {esc(insp['inspector'])} · Area: "
            f"{esc(insp['area'])} · Status: {esc(insp['status'])} · "
            f"version {insp['version']}"
            + (
                f" · review: {esc(insp['review_status'])}"
                if insp["review_status"]
                else ""
            )
            + "</p>"
            + error
        )
        versions = conn.execute(
            "SELECT * FROM inspections WHERE round_id=? ORDER BY version",
            (insp["round_id"] or insp["id"],),
        ).fetchall()
        if len(versions) > 1:
            body += (
                "<div class='card'><h2>Round versions</h2><ul>"
                + "".join(
                    f"<li><a href='/inspections/{v['id']}'>"
                    f"version {v['version']}</a> — "
                    f"{esc(v['review_status'] or v['status'])}"
                    + (" (withdrawn)" if v["withdrawn"] else "")
                    + (
                        f", submitted by {esc(v['submitted_by'])}"
                        if v["submitted_by"]
                        else ""
                    )
                    + "</li>"
                    for v in versions
                )
                + "</ul></div>"
            )
        if insp["review_status"] == "returned":
            body += (
                f"<div class='warn'><b>Returned by "
                f"{esc(insp['returned_by'])} "
                f"({esc(insp['returned_date'])}):</b> "
                f"{esc(insp['return_reason'])}. Rework the "
                "observations below, then resubmit — the "
                "resubmission becomes a new version beside this "
                "one, and actions spawned from this version are "
                "not duplicated.</div>"
            )
        if insp["version"] > 1:
            previous = next(
                (v for v in versions if v["version"] == insp["version"] - 1), None
            )
            if previous is not None:
                before = {
                    o["id"]: o
                    for o in conn.execute(
                        "SELECT * FROM observations WHERE inspection_id=?",
                        (previous["id"],),
                    )
                }
                added, changed, withdrawn_obs = [], [], []
                for obs in observations:
                    origin = obs["origin_observation_id"]
                    if origin and origin in before:
                        old = before[origin]
                        if obs["withdrawn"] and not old["withdrawn"]:
                            withdrawn_obs.append(obs["description"])
                        elif (
                            obs["description"] != old["description"]
                            or obs["location"] != old["location"]
                            or obs["severity"] != old["severity"]
                        ):
                            changed.append(
                                f"{old['description']} -> {obs['description']}"
                            )
                    elif not origin:
                        added.append(obs["description"])

                def diff_list(title: str, items: list[str]) -> str:
                    return (
                        (
                            f"<p><b>{title}:</b></p><ul>"
                            + "".join(f"<li>{esc(i)}</li>" for i in items)
                            + "</ul>"
                        )
                        if items
                        else f"<p><b>{title}:</b> none.</p>"
                    )

                body += (
                    "<div class='card'><h2>What changed in the "
                    f"rework (version {previous['version']} -> "
                    f"version {insp['version']})</h2>"
                    + diff_list("Added", added)
                    + diff_list("Changed", changed)
                    + diff_list("Withdrawn", withdrawn_obs)
                    + "</div>"
                )
                spawned = conn.execute(
                    "SELECT a.* FROM actions a JOIN observations o "
                    "ON o.id=a.observation_id WHERE o.inspection_id=?",
                    (previous["id"],),
                ).fetchall()
                if spawned:
                    fields = ""
                    for action in spawned:
                        fields += f"""
                        <p><b>{esc(action["title"])}</b> (owner
                        {esc(action["owner"])}, due
                        {esc(action["due_date"])}, status
                        {esc(action["status"])})</p>
                        <label>Decision for this spawned action</label>
                        <select name='action_choice_{action["id"]}' required>
                          <option value=''>— choose —</option>
                          <option value='keep'>Keep as it is</option>
                          <option value='amend'>Amend title/owner/due</option>
                          <option value='withdraw'>Withdraw with reason</option>
                        </select>
                        <label>Amended title</label>
                        <input name='action_title_{action["id"]}'
                        value='{esc(action["title"])}'>
                        <label>Amended owner</label>
                        <input name='action_owner_{action["id"]}'
                        value='{esc(action["owner"])}'>
                        <label>Amended due date</label>
                        <input type='date' name='action_due_{action["id"]}'
                        value='{esc(action["due_date"])}'>
                        <label>Withdraw reason</label>
                        <input name='action_reason_{action["id"]}'>
                        <label>Correction reason (required only to
                        change an earlier decision)</label>
                        <input name='action_correction_reason_{action["id"]}'>"""
                    body += f"""
                    <form method='post'
                    action='/inspections/{insp["id"]}/spawned-actions'
                    class='card'><h2>Actions spawned from version
                    {previous["version"]}</h2>
                    <p>Each is kept, amended, or withdrawn by your
                    choice — the rework never duplicates them.</p>
                    {fields}<button>Save action decisions</button></form>"""
        if insp["status"] == "done" and not insp["review_status"]:
            body += f"""
        <form method='post' action='/inspections/{insp["id"]}/submit'
        class='card'><h2>Submit round for review</h2>
        <label>Submitted by</label><input name='submitted_by' required>
        <button>Submit round</button></form>"""
        if insp["submitted_by"]:
            body += f"""
        <div class='card'><p>Submitted by {esc(insp["submitted_by"])}
        on {esc(insp["submitted_date"])}</p>
        <form method='post'
        action='/inspections/{insp["id"]}/correct-submitter'>
        <h2>Correct submitter name</h2>
        <label>Submitted by</label>
        <input name='submitted_by' required
        value='{esc(insp["submitted_by"])}'>
        <label>Reason for the correction</label>
        <input name='reason' required>
        <button>Save correction</button></form></div>"""
        if insp["review_status"] == "submitted":
            body += f"""
        <form method='post' action='/inspections/{insp["id"]}/return'
        class='card'><h2>Return this round for rework</h2>
        <label>Reason (written, required)</label>
        <input name='reason' required>
        <label>Returned by</label><input name='returned_by' required>
        <button>Return round</button></form>"""
        if insp["review_status"] == "returned":
            body += f"""
        <form method='post' action='/inspections/{insp["id"]}/resubmit'
        class='card'><h2>Resubmit reworked round</h2>
        <label>Submitted by</label><input name='submitted_by' required>
        <button>Resubmit as version {insp["version"] + 1}</button></form>
        <form method='post'
        action='/inspections/{insp["id"]}/recall-return' class='card'>
        <h2>Recall the return</h2>
        <p>Only before rework starts.</p>
        <label>Reason</label><input name='reason' required>
        <button>Recall return</button></form>"""
        if insp["version"] > 1 and not insp["withdrawn"]:
            body += f"""
        <form method='post'
        action='/inspections/{insp["id"]}/withdraw-rework' class='card'>
        <h2>Withdraw this rework</h2>
        <label>Reason</label><input name='reason' required>
        <button>Withdraw rework back to version
        {insp["version"] - 1}</button></form>"""
        # An observation with a linked corrective action already
        # has an owner, open or closed: it must not be counted
        # as needing one, nor invite a duplicate action. A
        # withdrawn action owns nothing, so it does not count.
        linked_actions: dict[int, list[Row]] = {}
        for action in conn.execute(
            "SELECT a.* FROM actions a JOIN observations o "
            "ON o.id=a.observation_id WHERE o.inspection_id=? "
            "AND a.status<>'withdrawn' ORDER BY a.id",
            (inspection_id,),
        ):
            linked_actions.setdefault(int(action["observation_id"]), []).append(action)
        need_owner = [
            o
            for o in observations
            if o["status"] == "open"
            and not o["withdrawn"]
            and int(o["id"]) not in linked_actions
        ]
        if insp["status"] == "done" and need_owner:
            body += (
                "<div class='warn'><b>Still open after this round:</b> "
                f"{len(need_owner)} observation(s) below need an owner "
                "(corrective action) or an on-the-spot closure.</div>"
            )
        for o in observations:
            photos = conn.execute(
                "SELECT id, filename FROM photos WHERE observation_id=?", (o["id"],)
            ).fetchall()
            imgs = "".join(
                f"<p><img class='photo' src='/photos/{p['id']}' "
                f"alt='{esc(p['filename'])}'><br>"
                f"<span class='small'>{esc(p['filename'])}</span> "
                f"<a href='/photos/{p['id']}?download=1'>"
                "Download original</a></p>"
                f"<form method='post' action='/photos/{p['id']}/delete'>"
                "<span class='small'>Deleting removes the stored "
                "original and cannot be undone from the screen. </span>"
                "<button>Delete photo</button></form>"
                for p in photos
            )
            linked = linked_actions.get(int(o["id"]), [])
            if linked:
                # The linked action is the owner and its status is
                # the standing of this observation; inviting a
                # second action would duplicate the work.
                action_html = "".join(
                    f"<p>Corrective action "
                    f"<a href='/actions/{a['id']}'>#{a['id']} "
                    f"{esc(a['title'])}</a> — owner {esc(a['owner'])}, "
                    f"due {esc(a['due_date'])}, status "
                    f"{esc(a['status'])}.</p>"
                    for a in linked
                )
            else:
                action_html = (
                    f"<p><a href='/actions/new?observation_id={o['id']}'>"
                    "Create corrective action</a></p>"
                )
            body += f"""
            <div class='card'><p><b>{esc(o["description"])}</b></p>
            <p class='small'>{esc(o["observed_date"])} · {esc(o["location"])}
            · severity: {esc(o["severity"])} · observer: {esc(o["observer"])}
            · status: {esc(o["status"])}{" (withdrawn)" if o["withdrawn"] else ""}
            {("· closed: " + esc(o["closure_note"])) if o["closure_note"] else ""}</p>
            {imgs}
            {action_html}"""
            if self.round_read_only(insp):
                body += "</div>"
                continue
            if o["status"] == "open":
                body += f"""
            <form method='post' action='/observations/{o["id"]}/close'>
            <label>Fixed on the spot — what was done?</label>
            <input name='closure_note' required>
            <button>Close observation</button></form>"""
            else:
                body += f"""
            <form method='post' action='/observations/{o["id"]}/reopen'>
            <label>Reopen reason</label><input name='reason'>
            <button>Reopen observation</button></form>"""
            body += f"""
            <details><summary>Correct / withdraw observation</summary>
            <form method='post' action='/observations/{o["id"]}/edit'>
            <label>Description</label>
            <textarea name='description' required>{esc(o["description"])}</textarea>
            <label>Where</label><input name='location' value='{esc(o["location"])}'>
            <label>Severity</label><input name='severity' value='{esc(o["severity"])}'>
            <label>Observer</label><input name='observer' value='{esc(o["observer"])}'>
            <label>Date</label>
            <input type='date' name='observed_date' value='{esc(o["observed_date"])}'>
            <button>Save correction</button></form>
            <form method='post' action='/observations/{o["id"]}/withdraw'>
            <label>Withdraw reason</label><input name='reason'>
            <button>Withdraw observation</button></form>
            {
                '<form method="post" action="/observations/'
                + str(o["id"])
                + '/restore">'
                "<label>Restore reason</label><input name='reason'>"
                "<button>Restore observation</button></form>"
                if o["withdrawn"]
                else ""
            }
            </details></div>"""
        history = conn.execute(
            "SELECT entity, entity_id, event, detail, event_date "
            "FROM audit_log WHERE event IN ('withdrawn', 'restored') "
            "AND ((entity='inspection' AND entity_id=?) "
            "OR (entity='observation' AND entity_id IN "
            "(SELECT CAST(id AS TEXT) FROM observations "
            "WHERE inspection_id=?))) ORDER BY id",
            (str(insp["id"]), inspection_id),
        ).fetchall()
        if history:
            body += "<div class='card'><h2>Withdraw / restore history</h2><ul>"
            for event in history:
                label = (
                    "Inspection"
                    if event["entity"] == "inspection"
                    else f"Observation #{event['entity_id']}"
                )
                detail = f": {esc(event['detail'])}" if event["detail"] else ""
                body += (
                    f"<li>{label} {esc(event['event'])} "
                    f"{esc(event['event_date'])}{detail}</li>"
                )
            body += "</ul></div>"
        if self.round_read_only(insp):
            body += (
                "<div class='warn'><b>Preserved version:</b> "
                "read-only. Correct it only through the current "
                "version or a new return.</div>"
            )
            return self.html("Inspection", body)
        date_value = esc(insp["inspection_date"])
        inspector_value = esc(insp["inspector"])
        planned_selected = " selected" if insp["status"] == "planned" else ""
        done_selected = " selected" if insp["status"] == "done" else ""
        body += f"""
        <form method='post' action='/inspections/{insp["id"]}/edit' class='card'>
        <h2>Correct this inspection</h2>
        <label>Site</label><select name='site_id'>
        {self.site_options(conn, insp["site_id"])}</select>
        <label>Date</label>
        <input type='date' name='inspection_date' value='{date_value}'>
        <label>Inspector</label><input name='inspector' value='{inspector_value}'>
        <label>Area / trade</label><input name='area' value='{esc(insp["area"])}'>
        <label>Status</label><select name='status'>
        <option value='planned'{planned_selected}>Planned</option>
        <option value='done'{done_selected}>Done</option></select>
        <label>Notes</label><textarea name='notes'>{esc(insp["notes"])}</textarea>
        <button>Save correction</button></form>"""
        if insp["withdrawn"]:
            body += (
                f"<form method='post' "
                f"action='/inspections/{insp['id']}/restore'>"
                "<label>Restore reason</label><input name='reason'>"
                "<button>Restore inspection</button></form>"
            )
        else:
            body += f"""
        <form method='post' action='/inspections/{insp["id"]}/withdraw' class='card'>
        <label>Withdraw this inspection — reason</label><input name='reason'>
        <button>Withdraw inspection</button></form>"""
        body += f"""
        <form method='post' enctype='multipart/form-data' class='card'>
        <input type='hidden' name='form' value='observation'>
        <h2>Add observation</h2>
        <label>Date</label>
        <input type='date' name='observed_date' value='{esc(insp["inspection_date"])}'>
        <label>Observer</label><input name='observer' value='{esc(insp["inspector"])}'>
        <label>Where</label><input name='location'>
        <label>Severity (your company's label)</label><input name='severity'>
        <label>What was seen</label><textarea name='description' required></textarea>
        <label>Photo (JPEG/PNG from a phone camera)</label>
        <input type='file' name='photo' accept='image/*'>
        <button>Add observation</button></form>"""
        if insp["status"] != "done":
            body += """
        <form method='post' class='card'>
        <input type='hidden' name='form' value='finish'>
        <button>Finish round</button></form>"""
        return self.html("Inspection", body)
