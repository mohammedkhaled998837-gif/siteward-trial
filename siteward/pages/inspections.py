"""inspections pages."""

import unicodedata
from datetime import date
from urllib.parse import quote

from .. import store
from ..importing_common import identity_key
from .action_form_common import control_char, fetch_site, too_long
from .common import (
    Connection,
    Fields,
    Files,
    PageMixin,
    Response,
    _photo_content_type,
    esc,
)


class InspectionsMixin(PageMixin):
    @staticmethod
    def _too_long(label: str, value: str, limit: int) -> str | None:
        return too_long(label, value, limit)

    @staticmethod
    def _control_char(label: str, value: str, long_text: bool = False) -> str | None:
        return control_char(
            label,
            value,
            long_text,
            tail=" — re-enter it without control characters. Nothing was saved.",
        )

    @staticmethod
    def _status_choice(value: str, empty_message: str) -> str | None:
        # Status is a closed choice (planned/done), read as typed:
        # an unoffered value (banana, DONE, a VT-padded planned)
        # is refused naming Status and what was typed, instead of
        # a bare "choose" that hides where the fault is. Empty
        # stays the required-choice refusal.
        if value in ("planned", "done"):
            return None
        if not value:
            return empty_message
        problem = InspectionsMixin._control_char("Status", value)
        if problem:
            return problem
        return (
            f"Status '{value}' is not one of the choices "
            "offered; choose planned or done. Nothing was saved."
        )

    def inspections(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
    ) -> Response:
        error = ""
        if method == "POST":
            errors = []
            if not f.get("site_id"):
                errors.append("Choose a site.")
            if not f.get("inspection_date"):
                errors.append("Inspection date is required.")
            if not f.get("inspector", "").strip():
                errors.append("Inspector name is required.")
            problem = self._status_choice(
                f.get("status", ""),
                "Choose whether this round is planned or already done.",
            )
            if problem:
                errors.append(problem)
            for label, value, limit, allowed in (
                ("Inspector", f.get("inspector", ""), 300, "\t"),
                ("Area / trade", f.get("area", ""), 300, "\t"),
                ("Notes", f.get("notes", ""), 10000, "\t\r\n"),
            ):
                # The length cap measures the stripped value as
                # before; the control-character guard reads the
                # value as typed, because strip removes VT/FF/NEL
                # and would silently edit a pasted binary column
                # shift into clean text instead of naming it.
                problem = self._too_long(label, value.strip(), limit)
                if problem:
                    errors.append(problem)
                problem = self._control_char(label, value, allowed == "\t\r\n")
                if problem:
                    errors.append(problem)
            if f.get("inspection_date") and not self.valid_date(f["inspection_date"]):
                errors.append(
                    f"inspection_date '{f['inspection_date']}' is not a valid date."
                )
            site = fetch_site(conn, f["site_id"]) if f.get("site_id") else None
            if f.get("site_id") and site is None:
                errors.append(
                    f"site {f['site_id']} does not exist; choose "
                    "a site from the list. Nothing was saved."
                )
            elif site is not None and f.get("inspection_date"):
                problem = self.lifecycle_error(site, f["inspection_date"], "inspection")
                if problem:
                    errors.append(problem)
            if f.get("status") == "done" and self.valid_date(
                f.get("inspection_date", "")
            ):
                # A round recorded done far in the future is
                # refused only past a horizon the user chose in
                # Settings; planned rounds may be future.
                horizon = store.future_horizon_days(conn)
                if (
                    horizon is not None
                    and (
                        date.fromisoformat(f["inspection_date"]) - self.today_fn()
                    ).days
                    > horizon
                ):
                    errors.append(
                        f"inspection_date {f['inspection_date']} is "
                        f"more than {horizon} days in the future, "
                        "the future-date horizon you chose in "
                        "Settings, so this round cannot already be "
                        "done. Plan it instead, or correct the date."
                    )
            if (
                site is not None
                and self.valid_date(f.get("inspection_date", ""))
                and f.get("inspector", "").strip()
                and f.get("status") in ("planned", "done")
            ):
                # The identical live round resubmitted is the same
                # round entered twice: it would double the live
                # round count. A withdrawn round does not block
                # re-recording.
                for other in conn.execute(
                    "SELECT * FROM inspections WHERE site_id=? "
                    "AND inspection_date=? AND status=? "
                    "AND withdrawn=0 ORDER BY id",
                    (site["id"], f["inspection_date"], f["status"]),
                ):
                    if (
                        identity_key(str(other["inspector"]))
                        == identity_key(f.get("inspector", ""))
                        and identity_key(str(other["area"] or ""))
                        == identity_key(f.get("area", ""))
                        and identity_key(str(other["notes"] or ""))
                        == identity_key(f.get("notes", ""))
                    ):
                        errors.append(
                            f"This round is already recorded as "
                            f"inspection #{other['id']} on "
                            f"{other['inspection_date']} by "
                            f"{other['inspector']} with the same site, "
                            f"date, inspector, area, status and notes; "
                            f"the same round is never recorded twice. "
                            f"Nothing was saved."
                        )
                        break
            if errors:
                error = self.errors_block(errors)
            else:
                cur = conn.execute(
                    "INSERT INTO inspections(site_id,inspection_date,inspector,"
                    "area,status,notes) VALUES(?,?,?,?,?,?)",
                    (
                        f["site_id"],
                        f["inspection_date"],
                        f["inspector"].strip(),
                        f.get("area", "").strip(),
                        f["status"],
                        f.get("notes", "").strip(),
                    ),
                )
                conn.execute(
                    "UPDATE inspections SET round_id=? WHERE id=?",
                    (cur.lastrowid, cur.lastrowid),
                )
                return self.redirect(f"/inspections/{cur.lastrowid}")
        rows = "".join(
            f"<tr><td><a"
            f" href='/inspections/{i['id']}'>{esc(i['inspection_date'])}</a></td>"
            f"<td>{esc(i['site_name'])}</td><td>{esc(i['area'])}</td>"
            f"<td>{esc(i['inspector'])}</td>"
            f"<td>{esc(i['status'])} · version {i['version']}"
            f"{' · ' + esc(i['review_status']) if i['review_status'] else ''}"
            f"{' (withdrawn)' if i['withdrawn'] else ''}</td>"
            f"<td>{i['open_obs']} open</td></tr>"
            for i in conn.execute(
                "SELECT i.*, s.name site_name, "
                "(SELECT COUNT(*) FROM observations o WHERE "
                "o.inspection_id=i.id AND o.status='open') open_obs "
                "FROM inspections i JOIN sites s ON s.id=i.site_id "
                "ORDER BY i.inspection_date DESC, i.id DESC"
            )
        )
        body = "<h1>Inspection rounds</h1>" + error
        body += (
            "<div class='card'><table><tr><th>Date</th><th>Site</th>"
            "<th>Area / trade</th><th>Inspector</th><th>Status</th>"
            f"<th>Observations</th></tr>{rows}</table></div>"
        )
        body += f"""
        <form method='post' class='card'><h2>Start / plan an inspection</h2>
        <label>Site</label><select name='site_id' required>
        {self.site_options(conn, choose=True)}</select>
        <label>Date</label>
        <input type='date' name='inspection_date' required>
        <label>Inspector</label><input name='inspector' required>
        <label>Area / trade covered</label><input name='area'>
        <label>Status</label><select name='status' required>
          <option value=''>— choose —</option>
          <option value='planned'>Planned</option>
          <option value='done'>Done</option></select>
        <label>Notes</label><textarea name='notes'></textarea>
        <button>Save inspection</button></form>"""
        return self.html("Inspections", body)

    def observation_close(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        observation_id: str,
    ) -> Response:
        obs = conn.execute(
            "SELECT * FROM observations WHERE id=?", (observation_id,)
        ).fetchone()
        if obs is None:
            return self.html(
                "Not found", "<h1>Observation not found</h1>", "404 Not Found"
            )
        note = f.get("closure_note", "").strip()
        if method == "POST" and obs["inspection_id"]:
            insp = conn.execute(
                "SELECT * FROM inspections WHERE id=?", (obs["inspection_id"],)
            ).fetchone()
            if insp is not None and self.round_read_only(insp):
                return self.round_refusal(insp)
        if method == "POST":
            # Closing is recorded with its note; a blank note, an
            # already-closed observation, or a withdrawn one is
            # refused by name — never a silent redirect that looks
            # like it closed, and never overwriting the recorded
            # closure note.
            if obs["withdrawn"]:
                return self.html(
                    "Observation",
                    self.errors_block(
                        [
                            (
                                "This observation is withdrawn, so it cannot "
                                "be closed. Restore it first if it was "
                                "withdrawn by mistake."
                            )
                        ]
                    ),
                    "400 Bad Request",
                )
            if obs["status"] == "closed":
                return self.html(
                    "Observation",
                    self.errors_block(
                        [
                            (
                                "This observation is already closed with "
                                f"the note '{obs['closure_note']}'. Reopen "
                                "it first if that closure was wrong; the "
                                "recorded note was not overwritten."
                            )
                        ]
                    ),
                    "400 Bad Request",
                )
            if not note:
                return self.html(
                    "Observation",
                    self.errors_block(
                        [
                            (
                                "Closure note is required: write what was "
                                "done about this observation. It stays "
                                "open until then."
                            )
                        ]
                    ),
                    "400 Bad Request",
                )
            # Guard as typed: strip would hide a trailing VT/FF/NEL.
            problem = self._too_long("Closure note", note, 10000) or (
                self._control_char("Closure note", f.get("closure_note", ""), True)
            )
            if problem:
                return self.html(
                    "Observation",
                    self.errors_block([problem]),
                    "400 Bad Request",
                )
        if method == "POST" and note:
            conn.execute(
                "UPDATE observations SET status='closed', closure_note=? WHERE id=?",
                (note, observation_id),
            )
            store.audit(
                conn, "observation", observation_id, "closed", note, on=self.today_fn()
            )
        target = (
            f"/inspections/{obs['inspection_id']}"
            if obs["inspection_id"]
            else "/inspections"
        )
        return self.redirect(target)

    def photo(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        photo_id: str,
    ) -> Response:
        row = conn.execute("SELECT * FROM photos WHERE id=?", (photo_id,)).fetchone()
        if row is None:
            return "404 Not Found", [("Content-Type", "text/plain")], b"not found"
        download = q.get("download") or ""
        # Read as typed: a control character in the flag would be
        # invisible in the refusal below, so name the field and
        # its character code; tab stays whitespace. Absent or
        # empty stays inline, as before.
        control = next(
            (
                char
                for char in download
                if char != "\t" and unicodedata.category(char) == "Cc"
            ),
            None,
        )
        if control is not None:
            return self.html(
                "Photo",
                "<h1>Photo</h1>"
                + self.errors_block(
                    [
                        (
                            "download contains the control character "
                            f"U+{ord(control):04X}; use download=1 to "
                            "download or no flag to view. "
                            "No photo is shown."
                        )
                    ]
                ),
                "400 Bad Request",
            )
        if download not in ("", "1"):
            # Only download=1 downloads: any other typed value is
            # refused by name, never silently attachment.
            return self.html(
                "Photo",
                "<h1>Photo</h1>"
                + self.errors_block(
                    [
                        (
                            f"download '{download}' is not a download "
                            "flag; use download=1 to download or no "
                            "flag to view. No photo is shown."
                        )
                    ]
                ),
                "400 Bad Request",
            )
        disposition = "attachment" if download == "1" else "inline"
        # Never serve the stored browser-declared type (rows stored
        # before this fix may carry text/html); derive from the bytes.
        return (
            "200 OK",
            [
                ("Content-Type", _photo_content_type(row["data"])),
                ("X-Content-Type-Options", "nosniff"),
                (
                    "Content-Disposition",
                    f'{disposition}; filename="{quote(row["filename"])}"',
                ),
            ],
            bytes(row["data"]),
        )

    # -- corrective actions ---------------------------------------------------
