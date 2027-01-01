"""Job hazard analysis pages: list, create, steps, review, sign-off,
revision, withdraw/restore, and CSV export.

The shape follows OSHA's job hazard analysis guidance: break the job
into steps, look for the hazard at each step, choose controls by the
hierarchy of controls, then review the analysis and update it as the
job changes (https://www.osha.gov/sites/default/files/
Job_Hazard_Analysis_Worksheet.pdf).  The sign-off records the site,
the person signing, and the date — the written-certification fields
of 29 CFR 1910.132(d)(2) where a PPE hazard assessment applies
(https://www.osha.gov/laws-regs/regulations/standardnumber/1910/
1910.132).  No source sets a review period, so the manager enters
the review-due date; nothing is preselected.
"""

from typing import cast

from ..importing_common import identity_key
from .app_helpers import withdraw_restore_form
from .common import (
    Connection,
    Fields,
    Files,
    Response,
    Row,
    duplicate_id_error,
    esc,
    written_id_value,
)
from .jha_actions import CONTROL_KINDS, JhaActionsMixin


class JhaMixin(JhaActionsMixin):
    # -- list + create -------------------------------------------------
    def jha_list(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            return self._jha_create(conn, f)
        today = self.today_fn().isoformat()
        rows = conn.execute(
            "SELECT j.*, s.name AS site_name FROM job_hazard_analyses j "
            "JOIN sites s ON s.id=j.site_id ORDER BY j.jha_id"
        ).fetchall()
        counts: dict[str, int] = {}
        overdue = 0
        rows_html = ""
        for j in rows:
            counts[j["status"]] = counts.get(j["status"], 0) + 1
            late = j["status"] != "withdrawn" and j["review_due_date"] < today
            overdue += 1 if late else 0
            steps = conn.execute(
                "SELECT COUNT(*) FROM jha_steps WHERE jha_id=?", (j["id"],)
            ).fetchone()[0]
            rows_html += (
                f"<tr><td><a href='/jha/{j['id']}'>{esc(j['jha_id'])}</a></td>"
                f"<td>{esc(j['site_name'])}</td><td>{esc(j['task'])}</td>"
                f"<td>{esc(j['status'])} (revision {j['revision']})</td>"
                f"<td>{steps}</td>"
                f"<td>{esc(j['review_due_date'])}"
                + (" <b class='overdue'>overdue review</b>" if late else "")
                + f"</td><td>{esc(j['signer'])}</td></tr>"
            )
        summary = (
            " · ".join(
                f"{s}: {counts[s]}"
                for s in ("draft", "reviewed", "signed", "withdrawn")
                if s in counts
            )
            or "none yet"
        )
        body = (
            "<h1>Job hazard analyses</h1>"
            "<p>One analysis per task at a site: job steps in order, the "
            "hazard at each step, and the control chosen for it. A signed "
            "analysis is revised with a reason, never edited in silence; "
            "the earlier revision stays in its history.</p>"
            f"<div class='card'><b>By status:</b> {summary} · "
            f"overdue review: {overdue} (as of {today})</div>"
            "<form method='post' class='card'><h2>New job hazard analysis</h2>"
            "<label>JHA ID</label><input name='jha_id'>"
            "<label>Site</label><select name='site_id'>"
            + self.site_options(conn, choose=True)
            + "</select>"
            "<label>Task</label><input name='task'>"
            "<label>Location</label><input name='location'>"
            "<label>Prepared by</label><input name='prepared_by'>"
            "<label>Prepared date (YYYY-MM-DD)</label>"
            "<input name='prepared_date'>"
            "<label>Review due date — you enter it; no period is "
            "preselected (YYYY-MM-DD)</label>"
            "<input name='review_due_date'>"
            "<button>Create draft</button></form>"
            "<table><tr><th>JHA</th><th>Site</th><th>Task</th>"
            "<th>Status</th><th>Steps</th><th>Review due</th>"
            "<th>Signed by</th></tr>" + rows_html + "</table>"
        )
        return self.html("Job hazard analyses", body)

    def _jha_create(self, conn: Connection, f: Fields) -> Response:
        values = {
            k: f.get(k, "").strip()
            for k in (
                "jha_id",
                "site_id",
                "task",
                "location",
                "prepared_by",
                "prepared_date",
                "review_due_date",
            )
        }
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in (
                "jha_id",
                "site_id",
                "task",
                "prepared_by",
                "prepared_date",
                "review_due_date",
            )
            if not values[k]
        ]
        site: Row | None = None
        if values["site_id"]:
            site_number = written_id_value(values["site_id"])
            if site_number is not None:
                site = conn.execute(
                    "SELECT * FROM sites WHERE id=?", (site_number,)
                ).fetchone()
            if site is None:
                errors.append(f"site_id '{values['site_id']}' is not a recorded site.")
        for k in ("prepared_date", "review_due_date"):
            if values[k] and not self.valid_date(values[k]):
                errors.append(f"{k} '{values[k]}' is not a valid YYYY-MM-DD date.")
        future = self.future_event_date_error(values["prepared_date"], "prepared_date")
        if future:
            errors.append(future)
        if (
            self.valid_date(values["prepared_date"])
            and self.valid_date(values["review_due_date"])
            and values["review_due_date"] < values["prepared_date"]
        ):
            errors.append(
                f"review_due_date {values['review_due_date']} is before "
                f"prepared_date {values['prepared_date']}."
            )
        if site is not None and self.valid_date(values["prepared_date"]):
            problem = self.lifecycle_error(site, values["prepared_date"], "JHA")
            if problem:
                errors.append(problem)
        duplicate = duplicate_id_error(
            conn,
            "job_hazard_analyses",
            "jha_id",
            values["jha_id"],
            "JHA ID",
            "analysis",
            extra=" Open it and revise it instead.",
        )
        if duplicate:
            errors.append(duplicate)
        if site is not None and self.valid_date(values["prepared_date"]):
            # The identical live analysis resubmitted under a new
            # id is the same analysis entered twice: it would
            # double the live count. A withdrawn analysis does
            # not block re-recording.
            for other in conn.execute(
                "SELECT * FROM job_hazard_analyses WHERE site_id=? "
                "AND prepared_date=? AND status != 'withdrawn' "
                "ORDER BY id",
                (site["id"], values["prepared_date"]),
            ):
                if str(other["jha_id"]).lower() == values["jha_id"].lower():
                    continue
                if (
                    identity_key(str(other["task"])) == identity_key(values["task"])
                    and identity_key(str(other["location"] or ""))
                    == identity_key(values["location"])
                    and identity_key(str(other["prepared_by"]))
                    == identity_key(values["prepared_by"])
                    and str(other["review_due_date"]) == values["review_due_date"]
                ):
                    errors.append(
                        f"This analysis is already recorded as "
                        f"{other['jha_id']} with the same site, task, "
                        f"location, preparer, prepared date and "
                        f"review due date; the same analysis is "
                        f"never recorded twice. Nothing was saved."
                    )
                    break
        if errors:
            return self.html(
                "Job hazard analyses",
                self.errors_block(errors)
                + "<p><a href='/jha'>Job hazard analyses</a></p>",
            )
        cur = conn.execute(
            "INSERT INTO job_hazard_analyses(jha_id, site_id, task, "
            "location, prepared_by, prepared_date, review_due_date) "
            "VALUES(?,?,?,?,?,?,?)",
            (
                values["jha_id"],
                site["id"] if site is not None else 0,
                values["task"],
                values["location"],
                values["prepared_by"],
                values["prepared_date"],
                values["review_due_date"],
            ),
        )
        self._jha_history(
            conn,
            int(cur.lastrowid or 0),
            1,
            "created",
            values["prepared_by"],
            values["prepared_date"],
            f"Draft created for task '{values['task']}'.",
        )
        return self.redirect(f"/jha/{cur.lastrowid}")

    # -- detail + actions ----------------------------------------------
    def _jha(self, conn: Connection, jha_pk: str) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT j.*, s.name AS site_name FROM job_hazard_analyses j "
                "JOIN sites s ON s.id=j.site_id WHERE j.id=?",
                (jha_pk,),
            ).fetchone(),
        )

    def _jha_history(
        self,
        conn: Connection,
        jha_pk: int,
        revision: int,
        event: str,
        actor: str,
        event_date: str,
        detail: str,
    ) -> None:
        conn.execute(
            "INSERT INTO jha_history(jha_id, revision, event, actor, "
            "event_date, detail) VALUES(?,?,?,?,?,?)",
            (jha_pk, revision, event, actor, event_date, detail),
        )

    def jha_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        jha_pk: str,
    ) -> Response:
        j = self._jha(conn, jha_pk)
        if j is None:
            return self.html(
                "Job hazard analysis", "<h1>Not found</h1>", "404 Not Found"
            )
        if method == "POST":
            return self._jha_action(conn, j, f)
        steps = conn.execute(
            "SELECT * FROM jha_steps WHERE jha_id=? ORDER BY step_no", (j["id"],)
        ).fetchall()
        history = conn.execute(
            "SELECT * FROM jha_history WHERE jha_id=? ORDER BY id", (j["id"],)
        ).fetchall()
        today = self.today_fn().isoformat()
        late = j["status"] != "withdrawn" and j["review_due_date"] < today
        body = (
            f"<h1>{esc(j['jha_id'])} — {esc(j['task'])}</h1>"
            f"<p>Site: {esc(j['site_name'])} · Location: {esc(j['location'])}<br>"
            f"Status: <b>{esc(j['status'])}</b> (revision {j['revision']}) · "
            f"Prepared by {esc(j['prepared_by'])} on {esc(j['prepared_date'])}<br>"
            f"Reviewed by {esc(j['reviewer'] or '—')} on "
            f"{esc(j['review_date'] or '—')} · "
            f"Signed by {esc(j['signer'] or '—')} on {esc(j['sign_date'] or '—')}<br>"
            f"Review due {esc(j['review_due_date'])}"
            + (" <b class='overdue'>overdue review</b>" if late else "")
            + f"</p><p><a href='/jha/{j['id']}.csv'>Download CSV</a> · "
            "<a href='/jha'>All job hazard analyses</a></p>"
            "<h2>Job steps, hazards and controls</h2>"
            "<table><tr><th>#</th><th>Job step</th><th>Hazard</th>"
            "<th>Control kind</th><th>Controls</th><th>Responsible</th></tr>"
            + "".join(
                f"<tr><td>{s['step_no']}</td><td>{esc(s['step'])}</td>"
                f"<td>{esc(s['hazard'])}</td><td>{esc(s['control_kind'])}</td>"
                f"<td>{esc(s['controls'])}</td><td>{esc(s['responsible'])}</td></tr>"
                for s in steps
            )
            + "</table>"
        )
        if j["status"] in ("draft", "reviewed"):
            body += (
                "<form method='post' class='card'><h2>Add a job step</h2>"
                "<input type='hidden' name='form' value='add_step'>"
                "<label>Job step</label><input name='step'>"
                "<label>Hazard</label><input name='hazard'>"
                "<label>Control kind (hierarchy of controls)</label>"
                "<select name='control_kind'>"
                "<option value=''>— choose —</option>"
                + "".join(f"<option>{k}</option>" for k in CONTROL_KINDS)
                + "</select>"
                "<label>Controls</label><input name='controls'>"
                "<label>Responsible</label><input name='responsible'>"
                "<button>Add step</button></form>"
            )
        if j["status"] in ("draft", "reviewed"):
            body += (
                "<form method='post' class='card'><h2>Review</h2>"
                "<input type='hidden' name='form' value='review'>"
                "<label>Reviewer</label><input name='reviewer'>"
                "<label>Review date (YYYY-MM-DD)</label>"
                "<input name='review_date'>"
                "<label>Review notes</label><input name='review_notes'>"
                "<button>Record review</button></form>"
            )
        if j["status"] == "reviewed":
            body += (
                "<form method='post' class='card'><h2>Sign off</h2>"
                "<input type='hidden' name='form' value='sign'>"
                "<label>Signer</label><input name='signer'>"
                "<label>Sign date (YYYY-MM-DD)</label><input name='sign_date'>"
                "<button>Sign</button></form>"
            )
        if j["status"] == "signed":
            body += (
                "<form method='post' class='card'><h2>Revise</h2>"
                "<p>The signed revision stays in the history below; "
                "revising starts a new draft revision that must be "
                "reviewed and signed again.</p>"
                "<input type='hidden' name='form' value='revise'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Revised by</label><input name='revised_by'>"
                "<label>Revised date (YYYY-MM-DD)</label>"
                "<input name='revised_date'>"
                "<label>New review due date (YYYY-MM-DD)</label>"
                "<input name='review_due_date'>"
                "<button>Start revision</button></form>"
            )
        if j["reviewer"] and j["status"] != "withdrawn":
            body += (
                "<form method='post' class='card'>"
                "<h2>Correct reviewer name</h2>"
                "<p>A spelling correction only: status, revision, "
                "review date and sign-off stay as recorded, and the "
                "old name stays in the history below.</p>"
                "<input type='hidden' name='form' value='correct_reviewer'>"
                f"<label>Reviewer</label><input name='reviewer' "
                f"value='{esc(j['reviewer'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label>"
                "<input name='event_date'>"
                "<button>Correct reviewer name</button></form>"
            )
        if j["status"] != "withdrawn":
            body += (
                "<form method='post' class='card'>"
                "<h2>Correct location</h2>"
                "<p>A spelling correction only: status, revision, "
                "task, review and sign-off stay as recorded, and the "
                "old location stays in the history below.</p>"
                "<input type='hidden' name='form' value='correct_location'>"
                f"<label>Location</label><input name='location' "
                f"value='{esc(j['location'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label>"
                "<input name='event_date'>"
                "<button>Correct location</button></form>"
            )
        if j["status"] != "withdrawn":
            body += (
                "<form method='post' class='card'>"
                "<h2>Correct preparer name</h2>"
                "<p>A spelling correction only: status, revision, "
                "review, sign-off and review-due date stand, and the "
                "old name stays named in the history.</p>"
                "<input type='hidden' name='form' "
                "value='correct_prepared_by'>"
                "<label>Prepared by</label>"
                f"<input name='prepared_by' value=\"{esc(j['prepared_by'])}\">"
                "<label>Reason</label><input name='reason'>"
                "<button>Correct name</button></form>"
            )
            if j["signer"]:
                body += (
                    "<form method='post' class='card'>"
                    "<h2>Correct signer name</h2>"
                    "<p>A spelling correction only: status, revision, "
                    "review, sign-off and review-due date stand, and the "
                    "old name stays named in the history.</p>"
                    "<input type='hidden' name='form' "
                    "value='correct_signer'>"
                    "<label>Signer</label>"
                    f"<input name='signer' value=\"{esc(j['signer'])}\">"
                    "<label>Reason</label><input name='reason'>"
                    "<button>Correct name</button></form>"
                )
            body += withdraw_restore_form("withdraw", "Withdraw")
        else:
            body += withdraw_restore_form("restore", "Restore")
        body += (
            "<h2>Revision history</h2><table><tr><th>Revision</th>"
            "<th>Event</th><th>Actor</th><th>Date</th><th>Detail</th></tr>"
            + "".join(
                f"<tr><td>{h['revision']}</td><td>{esc(h['event'])}</td>"
                f"<td>{esc(h['actor'])}</td><td>{esc(h['event_date'])}</td>"
                f"<td>{esc(h['detail'])}</td></tr>"
                for h in history
            )
            + "</table>"
        )
        return self.html(f"{j['jha_id']} — job hazard analysis", body)
