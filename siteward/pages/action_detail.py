"""action detail page."""

from datetime import date, timedelta
from typing import TYPE_CHECKING

from .. import forms as formlib
from .. import store
from .common import (
    Connection,
    Fields,
    Files,
    PageMixin,
    Response,
    Row,
    esc,
)


class ActionDetailMixin(PageMixin):
    if TYPE_CHECKING:
        # Provided by InspectionsMixin in the combined app.
        @staticmethod
        def _too_long(label: str, value: str, limit: int) -> str | None: ...

        @staticmethod
        def _control_char(
            label: str, value: str, long_text: bool = False
        ) -> str | None: ...

    def action_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        action_id: str,
    ) -> Response:
        action = conn.execute(
            "SELECT a.*, s.name site_name FROM actions a "
            "JOIN sites s ON s.id=a.site_id WHERE a.id=?",
            (action_id,),
        ).fetchone()
        if action is None:
            return self.html("Not found", "<h1>Action not found</h1>", "404 Not Found")
        error = ""
        if method == "POST" and f.get("form") not in ("close", "reopen"):
            # Every POST to this page names its form; an unknown or
            # missing value must not fall through to a silent page
            # render that looks like a submission.
            typed = f.get("form")
            named = (
                f"form '{typed}' is not a form on this page"
                if typed
                else "no form was named"
            )
            return self.html(
                "Action",
                self.errors_block(
                    [
                        (
                            f"{named}; this page closes (close) or reopens "
                            "(reopen) the action, and nothing was saved."
                        )
                    ]
                ),
                "400 Bad Request",
            )
        if method == "POST" and f.get("form") == "close":
            note = f.get("evidence_note", "").strip()
            verified = f.get("verified_by", "").strip()
            errors = []
            evidence = files.get("evidence")
            if evidence is not None and not evidence[2]:
                errors.append(
                    f"Evidence file '{evidence[0]}' is empty "
                    "(0 bytes), so it proves nothing. Attach the "
                    "original photo/document or remove the empty "
                    "file; nothing was saved."
                )
            elif not note and evidence is None:
                errors.append(
                    "Evidence is required: attach a photo/document "
                    "or describe the evidence."
                )
            if not verified:
                errors.append("Who verified the fix is required.")
            for label, value, limit in (
                ("Closing note / evidence description", note, 10000),
                ("Verified by", verified, 300),
            ):
                problem = self._too_long(label, value, limit)
                if problem:
                    errors.append(problem)
            for label, value, long_text in (
                # Raw values: strip removes whitespace control
                # characters (VT/FF/NEL), hiding them from the guard.
                (
                    "Closing note / evidence description",
                    f.get("evidence_note", ""),
                    True,
                ),
                ("Verified by", f.get("verified_by", ""), False),
            ):
                problem = self._control_char(label, value, long_text)
                if problem:
                    errors.append(problem)
            if action["status"] == "closed":
                errors.append(
                    f"This action is already closed "
                    f"({action['closed_date']}, verified by "
                    f"{action['verified_by']}); the recorded evidence "
                    "was not overwritten. Reopen it with a reason "
                    "first if the fix was rejected."
                )
            elif action["status"] != "open":
                errors.append(
                    f"This action is {action['status']}, not open, "
                    "so it cannot be closed."
                )
            if errors:
                error = self.errors_block(errors)
            else:
                cur = conn.execute(
                    "UPDATE actions SET status='closed', closed_date=?, "
                    "evidence_note=?, verified_by=? WHERE id=? "
                    "AND status='open'",
                    (self.today_fn().isoformat(), note, verified, action_id),
                )
                if cur.rowcount != 1:
                    return self.html(
                        "Action",
                        self.errors_block(
                            [
                                (
                                    "This action was already closed by "
                                    "another submission; the recorded "
                                    "evidence was not overwritten."
                                )
                            ]
                        ),
                    )
                if "evidence" in files:
                    filename, ctype, data = files["evidence"]
                    conn.execute(
                        "INSERT INTO photos(action_id,kind,filename,"
                        "content_type,data) VALUES(?,?,?,?,?)",
                        (action_id, "evidence", filename, ctype, data),
                    )
                store.log_action(
                    conn, int(action_id), "closed", f"Verified by {verified}. {note}"
                )
                store.audit(
                    conn,
                    "action",
                    action_id,
                    "closed",
                    f"Verified by {verified}. {note}",
                )
                return self.redirect(f"/actions/{action_id}")
        if method == "POST" and f.get("form") == "reopen":
            reason = f.get("reason", "").strip()
            errors = []
            if not reason:
                errors.append("Reason for reopening is required.")
            problem = self._too_long("Reason for reopening", reason, 10000)
            if problem:
                errors.append(problem)
            problem = self._control_char(
                "Reason for reopening", f.get("reason", ""), True
            )
            if problem:
                errors.append(problem)
            if action["status"] != "closed":
                errors.append(
                    f"Only a closed action can be reopened; this "
                    f"action is {action['status']}, so nothing was "
                    "changed and no reopening was recorded."
                )
            if errors:
                error = self.errors_block(errors)
            else:
                cur = conn.execute(
                    "UPDATE actions SET status='open', closed_date='', "
                    "verified_by='', evidence_note='' "
                    "WHERE id=? AND status='closed'",
                    (action_id,),
                )
                if cur.rowcount != 1:
                    error = self.errors_block(
                        [
                            (
                                "Only a closed action can be reopened; this "
                                "action was already changed by another "
                                "submission, so nothing was changed."
                            )
                        ]
                    )
                else:
                    store.log_action(conn, int(action_id), "reopened", reason)
                    store.audit(conn, "action", action_id, "reopened", reason)
                    return self.redirect(f"/actions/{action_id}")
        action = conn.execute(
            "SELECT a.*, s.name site_name FROM actions a "
            "JOIN sites s ON s.id=a.site_id WHERE a.id=?",
            (action_id,),
        ).fetchone()
        today = self.today_fn().isoformat()
        overdue = action["status"] == "open" and action["due_date"] < today
        evidence_rows = conn.execute(
            "SELECT id, filename FROM photos WHERE action_id=?", (action_id,)
        ).fetchall()
        history = conn.execute(
            "SELECT * FROM action_history WHERE action_id=? ORDER BY id", (action_id,)
        ).fetchall()
        body = f"<h1>{esc(action['title'])}</h1>" + error
        body += f"""
        <div class='card'><p>{esc(action["description"])}</p>
        <p>Site: {esc(action["site_name"])} · Owner: {esc(action["owner"])}
        · Due: <span class='{"overdue" if overdue else ""}'>
        {esc(action["due_date"])}{" (overdue)" if overdue else ""}</span>
        · Status: {esc(action["status"])}</p>"""
        if action["observation_id"]:
            body += (
                f"<p>From observation #{action['observation_id']} "
                f"(<a href='/inspections'>inspections</a>)</p>"
            )
        if action["incident_id"]:
            body += (
                f"<p>From <a href='/incidents/{action['incident_id']}'>"
                "injury case</a></p>"
            )
        if action["status"] == "closed":
            body += (
                f"<p>Closed {esc(action['closed_date'])}, verified by "
                f"{esc(action['verified_by'])}. Evidence: "
                f"{esc(action['evidence_note'])}</p>"
            )
        body += "".join(
            f"<p><a href='/photos/{p['id']}'>{esc(p['filename'])}</a></p>"
            for p in evidence_rows
        )
        body += "</div>"
        # Effectiveness check: company process, not a
        # Part 1904 rule. Match text and follow-up window are the
        # manager's named choices — nothing preselected or defaulted.
        match_text = (
            q.get("match_text", [""])[0]
            if isinstance(q.get("match_text"), list)
            else q.get("match_text", "")
        )
        window_raw = (
            q.get("window_days", [""])[0]
            if isinstance(q.get("window_days"), list)
            else q.get("window_days", "")
        )
        body += f"""
        <form method='get' class='card'>
        <h2>Effectiveness — did the fix hold?</h2>
        <p class='small'>Counts observations and recordable injury
        cases at this site whose text contains your match text,
        after the closure date and inside your follow-up window.
        Matching not-recordable and classification-undecided cases
        are shown separately, never folded into the case count.
        The match text and window are your choices; the program
        invents neither.</p>
        <label>Match text (your words, e.g. guardrail)</label>
        <input name='match_text' value='{esc(match_text)}'>
        <label>Follow-up window in days after closure (your choice)</label>
        <input name='window_days' value='{esc(window_raw)}'>
        <button>Check effectiveness</button></form>"""
        if "match_text" in q or "window_days" in q:
            eff_errors = []
            # Read the match text as typed: strip() would trim a
            # whitespace control character (VT/FF/NEL) away and match
            # the clean words in silence.
            match_control = self._control_char("Match text", str(match_text))
            if match_control is not None:
                eff_errors.append(
                    match_control.replace(
                        "nothing was saved.", "nothing was checked."
                    ).replace("Nothing was saved.", "Nothing was checked.")
                )
            elif not match_text.strip(" \t"):
                eff_errors.append(
                    "Match text is required: write the words that "
                    "mark a recurrence; nothing was guessed."
                )
            window_days: int | None = None
            # Read the window as typed: strip + int() would trim a
            # whitespace control character (VT/FF/NEL) away and accept
            # spellings like "6_0"/"+60" as a clean window in silence.
            control = self._control_char("Follow-up window", str(window_raw))
            if control is not None:
                eff_errors.append(
                    control.replace(
                        "nothing was saved.", "nothing was checked."
                    ).replace("Nothing was saved.", "Nothing was checked.")
                )
            elif not str(window_raw).strip():
                eff_errors.append(
                    "Follow-up window in days is required: choose "
                    "how long after closure to look; no window was "
                    "assumed."
                )
            else:
                # Spellings int() silently accepts ("6_0", "+60")
                # are not a whole number here; Arabic-Indic digits
                # read canonically.
                canonical = formlib.canonical_whole_number(str(window_raw))
                if canonical is None or int(canonical) <= 0:
                    eff_errors.append(
                        "Follow-up window must be a whole number of "
                        f"days above zero, not {window_raw!r}."
                    )
                else:
                    window_days = int(canonical)
            if action["status"] != "closed":
                eff_errors.append(
                    f"This action is {action['status']}, not closed, "
                    "so there is no closure to check yet."
                )
            elif window_days is not None:
                closed_day = date.fromisoformat(action["closed_date"])
                if window_days > (date.max - closed_day).days:
                    eff_errors.append(
                        f"Follow-up window {window_days} days is too "
                        f"large: from closure {action['closed_date']} "
                        "it ends after 9999-12-31, the last date the "
                        "calendar can name. Choose a smaller window; "
                        "nothing was checked."
                    )
            if eff_errors:
                body += self.errors_block(eff_errors)
            else:
                closed = date.fromisoformat(action["closed_date"])
                until = closed + timedelta(
                    days=window_days if window_days is not None else 0
                )
                # Match text is literal words, never a LIKE pattern:
                # escape %, _ and the escape character itself.
                literal = (
                    match_text.strip()
                    .lower()
                    .replace("!", "!!")
                    .replace("%", "!%")
                    .replace("_", "!_")
                )
                needle = f"%{literal}%"
                obs = conn.execute(
                    "SELECT observed_date, description FROM "
                    "observations WHERE site_id=? AND withdrawn=0 "
                    "AND observed_date>? AND observed_date<=? AND "
                    "(lower(description) LIKE ? ESCAPE '!' OR "
                    "lower(location) LIKE ? ESCAPE '!') "
                    "ORDER BY observed_date",
                    (
                        action["site_id"],
                        action["closed_date"],
                        until.isoformat(),
                        needle,
                        needle,
                    ),
                ).fetchall()
                matched = conn.execute(
                    "SELECT incident_date, description, decided, "
                    "recordable FROM incidents "
                    "WHERE site_id=? AND withdrawn=0 AND "
                    "incident_date>? AND incident_date<=? AND "
                    "(lower(description) LIKE ? ESCAPE '!' OR "
                    "lower(location) LIKE ? ESCAPE '!' OR "
                    "lower(object_substance) LIKE ? ESCAPE '!') "
                    "ORDER BY incident_date",
                    (
                        action["site_id"],
                        action["closed_date"],
                        until.isoformat(),
                        needle,
                        needle,
                        needle,
                    ),
                ).fetchall()
                cases = [c for c in matched if c["decided"] and c["recordable"]]
                not_recordable = [
                    c for c in matched if c["decided"] and not c["recordable"]
                ]
                undecided = [c for c in matched if not c["decided"]]

                def dates(rows: list[Row]) -> str:
                    return ", ".join(r["incident_date"] for r in rows)

                obs_dates = ", ".join(o["observed_date"] for o in obs)
                body += f"""
        <div class='card'><h2>Effectiveness result</h2>
        <p>Match text: {esc(match_text.strip())} · site:
        {esc(action["site_name"])} · closed {esc(action["closed_date"])}
        · window {window_days} days (to {until.isoformat()})</p>
        <p>matching observations since: {len(obs)}
        ({esc(obs_dates) if obs_dates else "none"})</p>
        <p>matching cases: {len(cases)}
        ({esc(dates(cases)) if cases else "none"}) — recordable
        cases only</p>
        <p>matching not-recordable cases: {len(not_recordable)}
        ({esc(dates(not_recordable)) if not_recordable else "none"})</p>
        <p>matching classification-undecided cases: {len(undecided)}
        ({esc(dates(undecided)) if undecided else "none"})</p>"""
                if undecided:
                    body += (
                        "<p class='warn'>Matching cases above "
                        "still have undecided classification; "
                        "decide them before concluding the fix "
                        "held.</p>"
                    )
                if obs or cases:
                    body += (
                        "<p class='warn'><strong>closed but "
                        "recurred</strong> — reopen below with "
                        "the recurrence named in the reason; "
                        "the closure evidence and history stay "
                        "on this record.</p>"
                    )
                body += "</div>"
        if action["status"] == "open":
            body += """
        <form method='post' enctype='multipart/form-data' class='card'>
        <input type='hidden' name='form' value='close'>
        <h2>Close with evidence</h2>
        <label>Evidence photo or document</label>
        <input type='file' name='evidence'>
        <label>Closing note / evidence description</label>
        <textarea name='evidence_note'></textarea>
        <label>Verified by</label><input name='verified_by' required>
        <button>Close action</button></form>"""
        elif action["status"] == "closed":
            body += """
        <form method='post' class='card'>
        <input type='hidden' name='form' value='reopen'>
        <h2>Reopen (fix rejected)</h2>
        <label>Reason</label><input name='reason' required>
        <button>Reopen action</button></form>"""
        body += f"""
        <form method='post' action='/actions/{action["id"]}/edit' class='card'>
        <h2>Correct / reassign</h2>
        <label>What must be done</label>
        <input name='title' required value='{esc(action["title"])}'>
        <label>Detail</label>
        <textarea name='description'>{esc(action["description"])}</textarea>
        <label>Site</label><select name='site_id'>
        {self.site_options(conn, action["site_id"])}</select>
        <label>Owner</label><input name='owner' required value='{esc(action["owner"])}'>
        <label>Due date</label>
        <input type='date' name='due_date' required value='{esc(action["due_date"])}'>
        <label><input type='checkbox' name='confirm_duplicate_action'
        value='1'> This edit makes it identical to another open action
        but it is genuinely separate work</label>
        <label>Why it is separate work (required only then)</label>
        <input name='duplicate_action_reason'>
        <button>Save correction</button></form>"""
        if action["status"] == "withdrawn":
            body += (
                f"<form method='post' "
                f"action='/actions/{action['id']}/restore'>"
                "<button>Restore action</button></form>"
            )
        else:
            body += f"""
        <form method='post' action='/actions/{action["id"]}/withdraw' class='card'>
        <label>Withdraw this action — reason</label><input name='reason' required>
        <button>Withdraw action</button></form>"""
        body += (
            "<div class='card'><h2>History</h2><ul>"
            + "".join(
                f"<li>{esc(h['event_date'])} — {esc(h['event'])}: "
                f"{esc(h['detail'])}</li>"
                for h in history
            )
            + "</ul></div>"
        )
        return self.html(action["title"], body)

    # -- incidents ------------------------------------------------------------
