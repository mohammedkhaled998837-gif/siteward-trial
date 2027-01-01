"""Safety committee meeting detail page and its form dispatch."""

from .app_helpers import withdraw_restore_form
from .committee_actions import CommitteeActionsMixin
from .committee_common import _next_due
from .common import Connection, Fields, Files, Response, Row, esc


class CommitteeDetailMixin(CommitteeActionsMixin):
    # -- detail + actions -----------------------------------------------
    def committee_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        m = self._meeting(conn, pk)
        if m is None:
            return self.html(
                "Safety committee meeting", "<h1>Not found</h1>", "404 Not Found"
            )
        if method == "POST":
            return self._committee_action(conn, m, f)
        today = self.today_fn().isoformat()
        attendees = conn.execute(
            "SELECT * FROM committee_attendees WHERE meeting_id=? "
            "ORDER BY present DESC, name",
            (m["id"],),
        ).fetchall()
        present = sum(1 for a in attendees if a["present"])
        absent = len(attendees) - present
        decs = self._decision_rows(conn, m["id"])
        overdue = sum(1 for d in decs if self._overdue(d, today))
        body = (
            f"<h1>{esc(m['meeting_id'])} — safety committee</h1>"
            f"<p>Site: {esc(m['site_name'])} · Date: {esc(m['meeting_date'])}"
            f" · Chair: {esc(m['chair'])}<br>"
            f"Status: <b>{'withdrawn' if m['withdrawn'] else 'held'}</b>"
            + (f" ({esc(m['withdraw_reason'])})" if m["withdrawn"] else "")
            + f"<br>Cadence: every {m['cadence_days']} days as entered · "
            f"next meeting due {_next_due(m)}<br>"
            f"Attendees: present {present} · absent {absent}<br>"
            f"Decisions: {len(decs)} · overdue decisions: {overdue} "
            f"(as of {today})</p>"
            f"<p>{esc(m['notes'])}</p>"
            f"<p><a href='/committee/{m['id']}.csv'>Download CSV</a> · "
            "<a href='/committee'>All meetings</a></p>"
            "<h2>Attendees</h2><table><tr><th>Name</th><th>Role</th>"
            "<th>Present</th></tr>"
            + "".join(
                f"<tr><td>{esc(a['name'])}</td><td>{esc(a['role'])}</td>"
                f"<td>{'present' if a['present'] else 'absent'}</td></tr>"
                for a in attendees
            )
            + "</table><h2>Decisions</h2>"
            "<table><tr><th>Decision</th><th>Owner</th><th>Due</th>"
            "<th>Corrective action</th><th></th></tr>"
        )
        for d in decs:
            late = self._overdue(d, today) and not m["withdrawn"]
            if d["action_id"]:
                link = (
                    f"<a href='/actions/{d['action_id']}'>"
                    f"{esc(d['action_title'])}</a> ({esc(d['action_status'])})"
                )
                convert = ""
            else:
                link = "not converted"
                convert = (
                    "<form method='post'>"
                    "<input type='hidden' name='form' value='convert'>"
                    f"<input type='hidden' name='decision_id' value='{d['id']}'>"
                    "<input name='title' placeholder='Action title'>"
                    "<input name='owner' placeholder='Owner'>"
                    "<input name='due_date' placeholder='YYYY-MM-DD'>"
                    "<label><input type='checkbox' "
                    "name='confirm_duplicate_action' value='1'> An "
                    "identical open action exists but this is "
                    "genuinely separate work</label>"
                    "<input name='duplicate_action_reason' "
                    "placeholder='Why it is separate work "
                    "(required only then)'>"
                    "<button>Convert to action</button></form>"
                )
            correct_owner = ""
            if not m["withdrawn"]:
                correct_owner = (
                    "<form method='post'>"
                    "<input type='hidden' name='form' "
                    "value='correct_decision_text'>"
                    f"<input type='hidden' name='decision_id' value='{d['id']}'>"
                    f"<input name='decision' value='{esc(d['decision'])}'>"
                    "<input name='reason' placeholder='Reason'>"
                    "<button>Correct decision</button></form>"
                    "<form method='post'>"
                    "<input type='hidden' name='form' "
                    "value='correct_decision_owner'>"
                    f"<input type='hidden' name='decision_id' value='{d['id']}'>"
                    f"<input name='owner' value='{esc(d['owner'])}'>"
                    "<input name='reason' placeholder='Reason'>"
                    "<button>Correct owner</button></form>"
                    "<form method='post'>"
                    "<input type='hidden' name='form' "
                    "value='correct_decision_due'>"
                    f"<input type='hidden' name='decision_id' value='{d['id']}'>"
                    f"<input name='due_date' value='{esc(d['due_date'])}'>"
                    "<input name='reason' placeholder='Reason'>"
                    "<button>Correct due date</button></form>"
                )
            body += (
                f"<tr><td>{esc(d['decision'])}</td><td>{esc(d['owner'])}</td>"
                f"<td>{esc(d['due_date'])}"
                + (" <b class='overdue'>overdue</b>" if late else "")
                + f"</td><td>{link}</td><td>{convert}{correct_owner}</td></tr>"
            )
        body += "</table>"
        corrections = conn.execute(
            "SELECT event_date, detail FROM audit_log WHERE "
            "entity='committee_meeting' AND entity_id=? AND "
            "event IN ('chair_corrected','decision_owner_corrected',"
            "'withdrawn','restored',"
            "'decision_text_corrected','decision_due_corrected') "
            "ORDER BY event_date, id",
            (str(m["id"]),),
        ).fetchall()
        if corrections:
            body += (
                "<div class='card'><h2>Corrections</h2>"
                + "".join(
                    f"<div>corrected {esc(e['event_date'])}: {esc(e['detail'])}</div>"
                    for e in corrections
                )
                + "</div>"
            )
        if not m["withdrawn"]:
            body += (
                "<form method='post' class='card'><h2>Add attendee</h2>"
                "<input type='hidden' name='form' value='attendee'>"
                "<label>Name</label><input name='name'>"
                "<label>Role</label><input name='role'>"
                "<label>Present or absent</label><select name='present'>"
                "<option value=''>— choose —</option>"
                "<option value='present'>present</option>"
                "<option value='absent'>absent</option></select>"
                "<button>Add attendee</button></form>"
                "<form method='post' class='card'><h2>Add decision</h2>"
                "<input type='hidden' name='form' value='decision'>"
                "<label>Decision</label><input name='decision'>"
                "<label>Owner</label><input name='owner'>"
                "<label>Due date (YYYY-MM-DD)</label><input name='due_date'>"
                "<button>Add decision</button></form>"
                "<form method='post' class='card'>"
                "<h2>Correct chair</h2>"
                "<input type='hidden' name='form' value='correct_chair'>"
                f"<label>Chair</label><input name='chair' "
                f"value='{esc(m['chair'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<button>Correct chair</button></form>"
                + withdraw_restore_form("withdraw", "Withdraw meeting")
            )
        else:
            body += withdraw_restore_form("restore", "Restore meeting")
        return self.html(f"{m['meeting_id']} — safety committee", body)

    def _committee_action(self, conn: Connection, m: Row, f: Fields) -> Response:
        form = f.get("form", "")
        if form in ("withdraw", "restore"):
            return self._committee_withdraw(conn, m, f, form)
        if m["withdrawn"]:
            return self._committee_refusal(
                m,
                [
                    (
                        f"Meeting {m['meeting_id']} is withdrawn "
                        f"({m['withdraw_reason']}); restore it before "
                        "adding attendees, decisions or actions."
                    )
                ],
            )
        if form == "attendee":
            return self._committee_attendee(conn, m, f)
        if form == "decision":
            return self._committee_decision(conn, m, f)
        if form == "convert":
            return self._committee_convert(conn, m, f)
        if form == "correct_chair":
            return self._committee_correct_chair(conn, m, f)
        if form == "correct_decision_owner":
            return self._committee_correct_decision_owner(conn, m, f)
        if form == "correct_decision_text":
            return self._committee_correct_decision_text(conn, m, f)
        if form == "correct_decision_due":
            return self._committee_correct_decision_due(conn, m, f)
        return self._committee_refusal(m, [f"Unknown form '{form}'."])
