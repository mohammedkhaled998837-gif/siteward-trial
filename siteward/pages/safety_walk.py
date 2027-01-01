"""Management safety walk: findings with a named owner, the action
agreed and the due date the manager sets, closed with evidence.

29 CFR 1926.20(b)(2) requires programs to provide for frequent and
regular inspections of the job sites, materials, and equipment to
be made by competent persons designated by the employers
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.20).
That text sets no walk frequency, no severity scale and no closing
deadline, so the walk date, the priority wording and each due date
are entered by the manager for each walk — nothing is assumed or
preselected.  The same finding live twice on one walk (same
location and description) is refused by name so one finding is
never counted twice, and an open finding past its due date is
named overdue with the days.
"""

from typing import cast

from .common import (
    Connection,
    Fields,
    Files,
    Response,
    Row,
    duplicate_id_error,
    esc,
    recorded_site,
)
from .safety_walk_actions import (
    FINDING_KEYS,
    SafetyWalkActionsMixin,
    closed_share,
    finding_status,
)


class SafetyWalkMixin(SafetyWalkActionsMixin):
    def _walk(self, conn: Connection, pk: str) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT w.*, s.name AS site_name FROM safety_walks w "
                "JOIN sites s ON s.id=w.site_id WHERE w.id=?",
                (pk,),
            ).fetchone(),
        )

    def _walk_rows(self, conn: Connection) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT w.*, s.name AS site_name FROM safety_walks w "
                "JOIN sites s ON s.id=w.site_id ORDER BY w.id DESC"
            ).fetchall(),
        )

    def _walk_findings(self, conn: Connection, walk_pk: object) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT * FROM safety_findings WHERE walk_id=? ORDER BY id",
                (walk_pk,),
            ).fetchall(),
        )

    def _all_live_findings(self, conn: Connection) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT f.* FROM safety_findings f "
                "JOIN safety_walks w ON w.id=f.walk_id "
                "WHERE w.withdrawn=0 AND f.withdrawn=0 ORDER BY f.id"
            ).fetchall(),
        )

    # -- list + create ----------------------------------------------------
    def safety_walk(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            return self._walk_create(conn, f)
        walks = self._walk_rows(conn)
        live = [w for w in walks if not w["withdrawn"]]
        findings = self._all_live_findings(conn)
        open_ = [x for x in findings if not x["closed_date"]]
        closed = [x for x in findings if x["closed_date"]]
        overdue = [x for x in open_ if self._finding_overdue_days(x) > 0]
        summary = (
            f"<div class='card'><b>Live walks: {len(live)}</b> · "
            f"open findings: {len(open_)} · closed: {len(closed)} · "
            f"overdue: {len(overdue)} · "
            f"closed share: {closed_share(findings)}</div>"
        )
        rows_html = ""
        for w in walks:
            wf = self._walk_findings(conn, w["id"])
            live_f = [x for x in wf if not x["withdrawn"]]
            w_open = sum(1 for x in live_f if not x["closed_date"])
            w_over = sum(1 for x in live_f if self._finding_overdue_days(x) > 0)
            flag = f" <b class='overdue'>{w_over} overdue</b>" if w_over else ""
            rows_html += (
                f"<tr><td><a href='/safety-walk/{w['id']}'>"
                f"{esc(w['walk_id'])}</a></td>"
                f"<td>{esc(w['site_name'])}</td>"
                f"<td>{esc(w['walk_date'])}</td>"
                f"<td>{esc(w['walked_by'])}</td>"
                f"<td>{esc(w['area'])}</td>"
                f"<td>{w_open} open / {len(live_f)} findings{flag}</td>"
                f"<td>{closed_share(wf)}</td>"
                f"<td>{'withdrawn' if w['withdrawn'] else 'live'}</td></tr>"
            )
        body = (
            "<h1>Management safety walks</h1>"
            "<p>Management walks the site and records what they "
            "found: each finding with a named owner, the action "
            "agreed and the due date set on the walk. No frequency, "
            "priority scale or deadline is assumed — those are "
            "entered here.</p>"
            + summary
            + "<p><a href='/safety-walk.csv'>Export CSV</a></p>"
            "<form method='post' class='card'><h2>New safety walk</h2>"
            "<label>Walk ID</label><input name='walk_id'>"
            "<label>Site</label><select name='site_id'>"
            + self.site_options(conn, choose=True)
            + "</select>"
            "<label>Walk date (YYYY-MM-DD)</label><input name='walk_date'>"
            "<label>Walked by</label><input name='walked_by'>"
            "<label>Area covered</label><input name='area'>"
            "<label>Notes</label><input name='notes'>"
            "<button>Record walk</button></form>"
            "<table><tr><th>Walk</th><th>Site</th><th>Date</th>"
            "<th>Walked by</th><th>Area</th><th>Findings</th>"
            "<th>Closed share</th><th>Status</th></tr>" + rows_html + "</table>"
        )
        return self.html("Management safety walks", body)

    def _walk_create(self, conn: Connection, f: Fields) -> Response:
        keys = ("walk_id", "site_id", "walk_date", "walked_by", "area", "notes")
        values = {k: f.get(k, "").strip() for k in keys}
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in keys
            if k != "notes" and not values[k]
        ]
        if values["walk_date"] and not self.valid_date(values["walk_date"]):
            errors.append(
                f"walk_date '{values['walk_date']}' is not a valid YYYY-MM-DD date."
            )
        errors += self._walk_future_error("walk_date", values["walk_date"])
        site: Row | None = None
        if values["site_id"]:
            site, site_problem = recorded_site(conn, values["site_id"])
            if site_problem:
                errors.append(site_problem)
        if (
            site is not None
            and values["walk_date"]
            and self.valid_date(values["walk_date"])
        ):
            problem = self.lifecycle_error(site, values["walk_date"], "safety walk")
            if problem:
                errors.append(problem)
        duplicate = duplicate_id_error(
            conn, "safety_walks", "walk_id", values["walk_id"], "Walk ID", "walk"
        )
        if duplicate:
            errors.append(duplicate)
        if (
            site is not None
            and values["walk_date"]
            and self.valid_date(values["walk_date"])
            and values["walked_by"]
            and values["area"]
        ):
            clash = self._identical_live_walk(
                conn,
                site["id"],
                values["walk_date"],
                values["walked_by"],
                values["area"],
                values["notes"],
                exclude_walk_id=values["walk_id"],
            )
            if clash is not None:
                errors.append(self._identical_walk_error(clash))
        if errors or site is None:
            return self.html(
                "Management safety walks",
                self.errors_block(errors)
                + "<p><a href='/safety-walk'>Safety walks</a></p>",
            )
        cur = conn.execute(
            "INSERT INTO safety_walks(walk_id, site_id, walk_date, "
            "walked_by, area, notes) VALUES(?,?,?,?,?,?)",
            (
                values["walk_id"],
                site["id"],
                values["walk_date"],
                values["walked_by"],
                values["area"],
                values["notes"],
            ),
        )
        return self.redirect(f"/safety-walk/{cur.lastrowid}")

    # -- walk screen + add finding + walk actions -------------------------
    def safety_walk_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        walk = self._walk(conn, pk)
        if walk is None:
            return self.html("Safety walk", "<h1>Not found</h1>", "404 Not Found")
        if method == "POST":
            form = f.get("form", "")
            if form == "add_finding":
                return self._finding_add(conn, walk, f)
            if form == "correct":
                if walk["withdrawn"]:
                    return self._walk_refusal(
                        walk,
                        [
                            (
                                f"Walk {walk['walk_id']} is withdrawn "
                                f"({walk['withdraw_reason']}); restore it "
                                "before correcting it."
                            )
                        ],
                    )
                return self._walk_correct(conn, walk, f)
            if form == "withdraw":
                return self._walk_withdraw(conn, walk, f)
            if form == "restore":
                return self._walk_restore(conn, walk, f)
            return self._walk_refusal(walk, [f"Unknown form '{form}'."])
        findings = self._walk_findings(conn, walk["id"])
        live_f = [x for x in findings if not x["withdrawn"]]
        open_ = sum(1 for x in live_f if not x["closed_date"])
        rows_html = ""
        for x in findings:
            action = f"/safety-walk/{walk['id']}/finding/{x['id']}"
            days = self._finding_overdue_days(x)
            flag = f" <b class='overdue'>{days} days overdue</b>" if days else ""
            if x["withdrawn"]:
                forms = self._reason_form(action, "Restore finding")
            elif walk["withdrawn"]:
                forms = ""
            elif x["closed_date"]:
                forms = self._reason_form(action, "Reopen finding") + (
                    self._finding_correct_form(action, x)
                )
            else:
                forms = (
                    "<form method='post' "
                    f"action='{action}' class='card'>"
                    "<h2>Close finding</h2>"
                    "<input type='hidden' name='form' value='close'>"
                    "<label>Closed by</label><input name='closed_by'>"
                    "<label>Closed date (YYYY-MM-DD)</label>"
                    "<input name='closed_date'>"
                    "<label>Evidence it is done</label>"
                    "<input name='evidence'>"
                    "<button>Close finding</button></form>"
                    + self._finding_correct_form(action, x)
                    + self._reason_form(action, "Withdraw finding")
                )
            rows_html += (
                f"<tr><td>{esc(x['finding_id'])}</td>"
                f"<td>{esc(x['location'])}</td>"
                f"<td>{esc(x['description'])}</td>"
                f"<td>{esc(x['priority'])}</td>"
                f"<td>{esc(x['owner'])}</td>"
                f"<td>{esc(x['action_agreed'])}</td>"
                f"<td>{esc(x['due_date'])}{flag}</td>"
                f"<td>{finding_status(x)}"
                + (
                    f" {esc(x['closed_date'])} by {esc(x['closed_by'])}: "
                    f"{esc(x['evidence'])}"
                    if x["closed_date"]
                    else ""
                )
                + (f" ({esc(x['withdraw_reason'])})" if x["withdrawn"] else "")
                + "</td></tr>"
                + (
                    f"<tr><td colspan='8'>{esc(x['correction_note'])}</td></tr>"
                    if x["correction_note"]
                    else ""
                )
                + (f"<tr><td colspan='8'>{forms}</td></tr>" if forms else "")
            )
        body = (
            f"<h1>{esc(walk['walk_id'])} — {esc(walk['site_name'])} "
            "safety walk</h1>"
            f"<div class='card'>Walked {esc(walk['walk_date'])} by "
            f"{esc(walk['walked_by'])} · area {esc(walk['area'])}<br>"
            f"<b>{open_} open / {len(live_f)} findings</b> · "
            f"closed share: {closed_share(findings)} · "
            f"Status: <b>{'withdrawn' if walk['withdrawn'] else 'live'}</b>"
            + (f" ({esc(walk['withdraw_reason'])})" if walk["withdrawn"] else "")
            + "</div>"
            + (f"<p>{esc(walk['notes'])}</p>" if walk["notes"] else "")
            + (
                f"<p>{esc(walk['correction_note'])}</p>"
                if walk["correction_note"]
                else ""
            )
            + "<table><tr><th>Finding</th><th>Location</th>"
            "<th>What was found</th><th>Priority</th><th>Owner</th>"
            "<th>Action agreed</th><th>Due</th><th>Status</th></tr>"
            + rows_html
            + "</table>"
            "<p><a href='/safety-walk'>All safety walks</a> · "
            "<a href='/safety-walk.csv'>Export CSV</a></p>"
        )
        if walk["withdrawn"]:
            body += self._reason_form("", "Restore walk")
        else:
            body += (
                "<form method='post' class='card'><h2>Add finding</h2>"
                "<input type='hidden' name='form' value='add_finding'>"
                "<label>Finding ID</label><input name='finding_id'>"
                "<label>Location</label><input name='location'>"
                "<label>What was found</label><input name='description'>"
                "<label>Priority (as your site words it)</label>"
                "<input name='priority'>"
                "<label>Owner (named person)</label><input name='owner'>"
                "<label>Action agreed</label><input name='action_agreed'>"
                "<label>Due date (YYYY-MM-DD, as set on the walk)</label>"
                "<input name='due_date'>"
                "<button>Add finding</button></form>"
                "<form method='post' class='card'>"
                "<h2>Correct walk</h2>"
                "<input type='hidden' name='form' value='correct'>"
                "<label>Walk date (YYYY-MM-DD)</label>"
                f"<input name='walk_date' value='{esc(walk['walk_date'])}'>"
                "<label>Walked by</label>"
                f"<input name='walked_by' value='{esc(walk['walked_by'])}'>"
                "<label>Area covered</label>"
                f"<input name='area' value='{esc(walk['area'])}'>"
                "<label>Notes</label>"
                f"<input name='notes' value='{esc(walk['notes'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct walk</button></form>"
                + self._reason_form("", "Withdraw walk")
            )
        return self.html(f"{walk['walk_id']} — safety walk", body)

    @staticmethod
    def _finding_correct_form(action: str, x: Row) -> str:
        labels = {
            "location": "Location",
            "description": "What was found",
            "priority": "Priority",
            "owner": "Owner",
            "action_agreed": "Action agreed",
            "due_date": "Due date (YYYY-MM-DD)",
        }
        fields = "".join(
            f"<label>{labels[k]}</label><input name='{k}' value='{esc(x[k])}'>"
            for k in FINDING_KEYS
        )
        if x["closed_date"]:
            fields += (
                "<label>Closed by</label>"
                f"<input name='closed_by' value='{esc(x['closed_by'])}'>"
            )
        return (
            f"<form method='post' action='{action}' class='card'>"
            "<h2>Correct finding</h2>"
            "<input type='hidden' name='form' value='correct'>"
            + fields
            + "<label>Reason</label><input name='reason'>"
            "<label>Actor</label><input name='actor'>"
            "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
            "<button>Correct finding</button></form>"
        )

    def _finding_add(self, conn: Connection, walk: Row, f: Fields) -> Response:
        values = {k: f.get(k, "").strip() for k in FINDING_KEYS}
        finding_id = f.get("finding_id", "").strip()
        errors = []
        if walk["withdrawn"]:
            errors.append(
                f"Walk {walk['walk_id']} is withdrawn "
                f"({walk['withdraw_reason']}); restore it before "
                "adding findings."
            )
        if not finding_id:
            errors.append(
                "finding_id is empty; enter it — it is never filled in for you."
            )
        errors += self._finding_errors(conn, walk, values, 0)
        duplicate = duplicate_id_error(
            conn, "safety_findings", "finding_id", finding_id, "Finding ID", "finding"
        )
        if duplicate:
            errors.append(duplicate)
        if errors:
            return self._walk_refusal(walk, errors)
        conn.execute(
            "INSERT INTO safety_findings(finding_id, walk_id, location, "
            "description, priority, owner, action_agreed, due_date) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (
                finding_id,
                walk["id"],
                values["location"],
                values["description"],
                values["priority"],
                values["owner"],
                values["action_agreed"],
                values["due_date"],
            ),
        )
        return self.redirect(f"/safety-walk/{walk['id']}")
