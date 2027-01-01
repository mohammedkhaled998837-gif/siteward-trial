"""Drill detail page, split from drills."""

from typing import TYPE_CHECKING

from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import DRILL_KINDS, missing, next_due

_KINDS = DRILL_KINDS


class DrillsDetailMixin(PageMixin):
    if TYPE_CHECKING:

        def _drill(self, conn: Connection, pk: str) -> Row | None: ...

        def _finding_rows(self, conn: Connection, drill_pk: object) -> list[Row]: ...

        @staticmethod
        def _finding_overdue(finding: Row, today: str) -> bool: ...

        def _muster_rows(self, conn: Connection, drill_pk: object) -> list[Row]: ...

        def _drill_withdraw(
            self, conn: Connection, d: Row, f: Fields, form: str
        ) -> Response: ...

        def _drill_refusal(self, d: Row, errors: list[str]) -> Response: ...

        def _muster_add(self, conn: Connection, d: Row, f: Fields) -> Response: ...

        def _muster_transition(
            self, conn: Connection, d: Row, f: Fields, form: str
        ) -> Response: ...

        def _drill_finding(self, conn: Connection, d: Row, f: Fields) -> Response: ...

        def _drill_finding_correct(
            self, conn: Connection, d: Row, f: Fields
        ) -> Response: ...

        def _drill_convert(self, conn: Connection, d: Row, f: Fields) -> Response: ...

        def _drill_correct(self, conn: Connection, d: Row, f: Fields) -> Response: ...

    def drill_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        d = self._drill(conn, pk)
        if d is None:
            return self.html("Emergency drill", "<h1>Not found</h1>", "404 Not Found")
        if method == "POST":
            return self._drill_action(conn, d, f)
        today = self.today_fn().isoformat()
        finds = self._finding_rows(conn, d["id"])
        overdue = sum(1 for x in finds if self._finding_overdue(x, today))
        body = (
            f"<h1>{esc(d['drill_id'])} — {esc(d['kind'])} drill</h1>"
            f"<p>Site: {esc(d['site_name'])} · Date: {esc(d['drill_date'])}"
            f" · Conducted by: {esc(d['conducted_by'])}<br>"
            f"Scenario: {esc(d['scenario'])} · Assembly point: "
            f"{esc(d['assembly_point'])}<br>"
            f"Status: <b>{'withdrawn' if d['withdrawn'] else 'held'}</b>"
            + (f" ({esc(d['withdraw_reason'])})" if d["withdrawn"] else "")
            + f"<br>Evacuation: {d['evacuation_seconds']} seconds · "
            f"expected {d['expected_headcount']} · accounted "
            f"{d['accounted_headcount']} · missing {missing(d)}<br>"
            f"Cadence: every {d['cadence_days']} days as entered · "
            f"next drill due {next_due(d)}<br>"
            f"Findings: {len(finds)} · overdue findings: {overdue} "
            f"(as of {today})</p>"
            f"<p>{esc(d['notes'])}</p>"
            + (f"<p>{esc(d['correction_note'])}</p>" if d["correction_note"] else "")
            + f"<p><a href='/drills/{d['id']}.csv'>Download CSV</a> · "
            f"<a href='/drills/{d['id']}/muster.csv'>Muster CSV</a> · "
            "<a href='/drills'>All drills</a></p>"
            + self._muster_section(conn, d)
            + "<h2>Findings</h2>"
            "<table><tr><th>Finding</th><th>Owner</th><th>Due</th>"
            "<th>Corrective action</th><th></th></tr>"
        )
        for x in finds:
            late = self._finding_overdue(x, today) and not d["withdrawn"]
            if x["action_id"]:
                link = (
                    f"<a href='/actions/{x['action_id']}'>"
                    f"{esc(x['action_title'])}</a> ({esc(x['action_status'])})"
                )
                convert = ""
            else:
                link = "not converted"
                convert = (
                    "<form method='post'>"
                    "<input type='hidden' name='form' value='convert'>"
                    f"<input type='hidden' name='finding_id' value='{x['id']}'>"
                    "<input name='title' placeholder='Action title'>"
                    "<input name='owner' placeholder='Owner'>"
                    "<input name='due_date' placeholder='YYYY-MM-DD'>"
                    "<label><input type='checkbox' "
                    "name='confirm_duplicate_action' value='1'> "
                    "Separate work from an identical open action</label>"
                    "<input name='duplicate_action_reason' "
                    "placeholder='Why it is separate work'>"
                    "<button>Convert to action</button></form>"
                    "<form method='post'>"
                    "<input type='hidden' name='form' value='finding_correct'>"
                    f"<input type='hidden' name='finding_id' value='{x['id']}'>"
                    f"<input name='finding' value='{esc(x['finding'])}' "
                    "placeholder='Finding'>"
                    f"<input name='owner' value='{esc(x['owner'])}' "
                    "placeholder='Owner'>"
                    f"<input name='due_date' value='{esc(x['due_date'])}' "
                    "placeholder='YYYY-MM-DD'>"
                    "<input name='reason' placeholder='Reason'>"
                    "<input name='actor' placeholder='Actor'>"
                    "<input name='event_date' placeholder='YYYY-MM-DD'>"
                    "<button>Correct finding</button></form>"
                )
            body += (
                f"<tr><td>{esc(x['finding'])}</td><td>{esc(x['owner'])}</td>"
                f"<td>{esc(x['due_date'])}"
                + (" <b class='overdue'>overdue</b>" if late else "")
                + f"</td><td>{link}</td><td>{convert}</td></tr>"
            )
        body += "</table>"
        if not d["withdrawn"]:
            body += (
                "<form method='post' class='card'><h2>Add finding</h2>"
                "<input type='hidden' name='form' value='finding'>"
                "<label>Finding</label><input name='finding'>"
                "<label>Owner</label><input name='owner'>"
                "<label>Due date (YYYY-MM-DD)</label><input name='due_date'>"
                "<button>Add finding</button></form>"
                "<form method='post' class='card'><h2>Correct time/headcount</h2>"
                "<input type='hidden' name='form' value='correct'>"
                "<label>Site</label><select name='site_id'>"
                + self.site_options(conn, selected=d["site_id"])
                + "</select>"
                "<label>Drill date (YYYY-MM-DD)</label>"
                f"<input name='drill_date' value='{esc(d['drill_date'])}'>"
                "<label>Kind</label><select name='kind'>"
                + "".join(
                    f"<option value='{k}'"
                    + (" selected" if k == d["kind"] else "")
                    + f">{k}</option>"
                    for k in _KINDS
                )
                + "</select>"
                "<label>Conducted by</label>"
                f"<input name='conducted_by' value='{esc(d['conducted_by'])}'>"
                "<label>Scenario</label>"
                f"<input name='scenario' value='{esc(d['scenario'])}'>"
                "<label>Assembly point</label>"
                f"<input name='assembly_point' value='{esc(d['assembly_point'])}'>"
                "<label>Evacuation seconds</label>"
                f"<input name='evacuation_seconds' value='{d['evacuation_seconds']}'>"
                "<label>Expected headcount</label>"
                f"<input name='expected_headcount' value='{d['expected_headcount']}'>"
                "<label>Accounted headcount</label>"
                f"<input name='accounted_headcount' value='{d['accounted_headcount']}'>"
                "<label>Cadence days</label>"
                f"<input name='cadence_days' value='{d['cadence_days']}'>"
                "<label>Notes</label>"
                f"<input name='notes' value='{esc(d['notes'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct</button></form>"
                "<form method='post' class='card'><h2>Withdraw drill</h2>"
                "<input type='hidden' name='form' value='withdraw'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Withdraw</button></form>"
            )
        else:
            body += (
                "<form method='post' class='card'><h2>Restore drill</h2>"
                "<input type='hidden' name='form' value='restore'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Restore</button></form>"
            )
        return self.html(f"{d['drill_id']} — emergency drill", body)

    def _muster_section(self, conn: Connection, d: Row) -> str:
        entries = self._muster_rows(conn, d["id"])
        standing = [e for e in entries if not e["withdrawn"]]
        accounted = sum(1 for e in standing if e["status"] == "accounted")
        missing_named = len(standing) - accounted
        points: dict[str, list[int]] = {}
        for e in standing:
            counts = points.setdefault(e["muster_point"], [0, 0])
            counts[0 if e["status"] == "accounted" else 1] += 1
        matches = len(standing) == int(d["expected_headcount"]) and accounted == int(
            d["accounted_headcount"]
        )
        html = (
            "<h2>Muster headcount by name</h2>"
            f"<p>Named {len(standing)} · accounted {accounted} · "
            f"missing {missing_named} — "
            + (
                "matches the drill headcount."
                if matches
                else "does not match the drill headcount "
                f"(expected {d['expected_headcount']}, accounted "
                f"{d['accounted_headcount']}); check who is uncounted "
                "or counted twice."
            )
            + "</p>"
        )
        for point in sorted(points):
            acc, mis = points[point]
            html += f"<p>{esc(point)}: accounted {acc} · missing {mis}</p>"
        html += (
            "<table><tr><th>Person</th><th>Muster point</th><th>Status</th>"
            "<th>Counted by</th><th>Counted at</th><th>History</th><th></th></tr>"
        )
        for e in entries:
            state = "withdrawn" if e["withdrawn"] else e["status"]
            actions = ""
            if not d["withdrawn"]:
                if e["withdrawn"]:
                    actions = (
                        "<form method='post'>"
                        "<input type='hidden' name='form' value='muster_restore'>"
                        f"<input type='hidden' name='entry_id' value='{e['id']}'>"
                        "<input name='reason' placeholder='Reason'>"
                        "<input name='actor' placeholder='Actor'>"
                        "<input name='event_date' placeholder='YYYY-MM-DD'>"
                        "<button>Restore</button></form>"
                    )
                else:
                    actions = (
                        "<form method='post'>"
                        "<input type='hidden' name='form' value='muster_correct'>"
                        f"<input type='hidden' name='entry_id' value='{e['id']}'>"
                        f"<input name='person_name' value='{esc(e['person_name'])}' "
                        "placeholder='Person name'>"
                        f"<input name='muster_point' value='{esc(e['muster_point'])}' "
                        "placeholder='Muster point'>"
                        f"<input name='counted_by' value='{esc(e['counted_by'])}' "
                        "placeholder='Counted by'>"
                        f"<input name='counted_at' value='{esc(e['counted_at'])}' "
                        "placeholder='Counted at HH:MM'>"
                        "<select name='status'><option value=''>— choose —</option>"
                        "<option value='accounted'>accounted</option>"
                        "<option value='missing'>missing</option></select>"
                        "<input name='reason' placeholder='Reason'>"
                        "<input name='actor' placeholder='Actor'>"
                        "<input name='event_date' placeholder='YYYY-MM-DD'>"
                        "<button>Correct entry</button></form>"
                        "<form method='post'>"
                        "<input type='hidden' name='form' value='muster_withdraw'>"
                        f"<input type='hidden' name='entry_id' value='{e['id']}'>"
                        "<input name='reason' placeholder='Reason'>"
                        "<input name='actor' placeholder='Actor'>"
                        "<input name='event_date' placeholder='YYYY-MM-DD'>"
                        "<button>Withdraw</button></form>"
                    )
            html += (
                f"<tr><td>{esc(e['person_name'])}</td>"
                f"<td>{esc(e['muster_point'])}</td><td>{esc(state)}</td>"
                f"<td>{esc(e['counted_by'])}</td><td>{esc(e['counted_at'])}</td>"
                f"<td>{esc(e['history'])}"
                + (f" {esc(e['withdraw_reason'])}" if e["withdrawn"] else "")
                + f"</td><td>{actions}</td></tr>"
            )
        html += "</table>"
        if not d["withdrawn"]:
            html += (
                "<form method='post' class='card'><h3>Count a person</h3>"
                "<input type='hidden' name='form' value='muster'>"
                "<label>Person name</label><input name='person_name'>"
                "<label>Muster point</label><input name='muster_point'>"
                "<label>Status</label><select name='status'>"
                "<option value=''>— choose —</option>"
                "<option value='accounted'>accounted</option>"
                "<option value='missing'>missing</option></select>"
                "<label>Counted by</label><input name='counted_by'>"
                "<label>Counted at (HH:MM)</label><input name='counted_at'>"
                "<button>Record muster entry</button></form>"
            )
        return html

    def _drill_action(self, conn: Connection, d: Row, f: Fields) -> Response:
        form = f.get("form", "")
        if form in ("withdraw", "restore"):
            return self._drill_withdraw(conn, d, f, form)
        if d["withdrawn"]:
            return self._drill_refusal(
                d,
                [
                    (
                        f"Drill {d['drill_id']} is withdrawn "
                        f"({d['withdraw_reason']}); restore it before "
                        "adding findings, corrections or actions."
                    )
                ],
            )
        if form == "muster":
            return self._muster_add(conn, d, f)
        if form in ("muster_correct", "muster_withdraw", "muster_restore"):
            return self._muster_transition(conn, d, f, form)
        if form == "finding":
            return self._drill_finding(conn, d, f)
        if form == "finding_correct":
            return self._drill_finding_correct(conn, d, f)
        if form == "convert":
            return self._drill_convert(conn, d, f)
        if form == "correct":
            return self._drill_correct(conn, d, f)
        return self._drill_refusal(d, [f"Unknown form '{form}'."])
