"""First-aid kit inspection register.

29 CFR 1926.50(d)(1) requires first aid supplies be easily
accessible when required, and 1926.50(d)(2) requires the
contents of the first aid kit be placed in a weatherproof
container with individual sealed packages for each type of
item, checked by the employer before being sent out on each
job and at least weekly on each job to ensure expended items
are replaced
(https://www.ecfr.gov/current/title-29/section-1926.50).
Appendix A to 1926.50 is non-mandatory: contents are assessed
for the worksite, so the manager writes the contents list and
the check interval in days; nothing is preselected. An
interval longer than 7 days is flagged against the weekly
check in (d)(2). A check is recorded complete or missing;
missing items are named and the kit stays incomplete until a
later complete check. The next due date is the last standing
check (or the placed date, for a kit never checked) plus the
interval entered.
"""

from typing import cast

from .app_helpers import withdraw_restore_form
from .common import (
    Connection,
    Fields,
    Files,
    Response,
    Row,
    duplicate_id_error,
    esc,
    interval_days_value,
    site_id_error,
)
from .first_aid_actions import (
    FirstAidActionsMixin,
    kit_flags,
    kit_interval_errors,
    last_check,
)

WEEKLY_FLAG = (
    "longer than the weekly check in 29 CFR 1926.50(d)(2) — "
    "kits are checked at least weekly on each job"
)


class FirstAidMixin(FirstAidActionsMixin):
    def _kit(self, conn: Connection, pk: str) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT k.*, s.name AS site_name FROM first_aid_kits k "
                "JOIN sites s ON s.id=k.site_id WHERE k.id=?",
                (pk,),
            ).fetchone(),
        )

    def _kit_rows(self, conn: Connection) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT k.*, s.name AS site_name FROM first_aid_kits k "
                "JOIN sites s ON s.id=k.site_id "
                "ORDER BY k.placed_date, k.id"
            ).fetchall(),
        )

    def _checks_by_kit(self, conn: Connection) -> dict[int, list[Row]]:
        grouped: dict[int, list[Row]] = {}
        for row in conn.execute(
            "SELECT * FROM first_aid_checks ORDER BY checked_date, id"
        ):
            grouped.setdefault(int(row["kit_pk"]), []).append(cast(Row, row))
        return grouped

    @staticmethod
    def _status_text(flags: dict[str, object]) -> str:
        if not flags["live"]:
            return "withdrawn"
        if flags["incomplete"]:
            return "incomplete"
        if flags["never"]:
            return "never checked"
        return "live"

    # -- list + create --------------------------------------------------
    def first_aid(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            return self._kit_create(conn, f)
        today = self.today_fn().isoformat()
        rows = self._kit_rows(conn)
        checks = self._checks_by_kit(conn)
        flagged = [
            (kit, kit_flags(kit, checks.get(int(kit["id"]), []), today)) for kit in rows
        ]
        live = [(k, fl) for k, fl in flagged if fl["live"]]
        overdue = [(k, fl) for k, fl in live if fl["overdue_days"]]
        incomplete = [(k, fl) for k, fl in live if fl["incomplete"]]
        never = [(k, fl) for k, fl in live if fl["never"]]

        def named(items: list[tuple[Row, dict[str, object]]], extra: str) -> str:
            out = ""
            for kit, flags in items:
                last = cast(Row | None, flags["last"])
                detail = extra.format(
                    due=flags["due"],
                    days=flags["overdue_days"],
                    missing=esc(last["missing_items"]) if last is not None else "",
                )
                out += (
                    f"<li><a href='/first-aid/{kit['id']}'>"
                    f"{esc(kit['kit_id'])}</a> {esc(kit['location'])} "
                    f"({esc(kit['site_name'])}), responsible "
                    f"{esc(kit['responsible'])} — {detail}</li>"
                )
            return out

        rows_html = ""
        for kit, flags in flagged:
            status = self._status_text(flags)
            flag = ""
            if flags["overdue_days"]:
                flag = (
                    f" <b class='overdue'>overdue by {flags['overdue_days']} days</b>"
                )
            elif flags["live"] and flags["due"] == today:
                flag = " <b>due today</b>"
            weekly = ""
            if int(kit["check_interval_days"]) > 7:
                weekly = f" <b class='overdue'>{WEEKLY_FLAG}</b>"
            last = cast(Row | None, flags["last"])
            last_text = (
                f"{esc(last['checked_date'])} {esc(last['result'])}"
                if last is not None
                else "never checked"
            )
            rows_html += (
                f"<tr><td><a href='/first-aid/{kit['id']}'>"
                f"{esc(kit['kit_id'])}</a></td>"
                f"<td>{esc(kit['site_name'])}</td>"
                f"<td>{esc(kit['location'])}</td>"
                f"<td>{esc(kit['contents'])}</td>"
                f"<td>{esc(kit['responsible'])}</td>"
                f"<td>{last_text}</td><td>{status}</td>"
                f"<td>{flags['due']}{flag}{weekly}</td></tr>"
            )
        body = (
            "<h1>First-aid kits</h1>"
            "<p>Each kit with the contents list and check "
            "interval in days you enter; nothing is preselected. "
            "29 CFR 1926.50(d)(2) requires kits be checked "
            "before being sent out on each job and at least "
            "weekly on each job so expended items are replaced; "
            "an interval longer than 7 days is flagged.</p>"
            f"<div class='card'>Live kits: {len(live)} · "
            f"overdue checks: {len(overdue)} · "
            f"incomplete: {len(incomplete)} · "
            f"never checked: {len(never)} (as of {today})</div>"
            + (
                "<h2>Overdue checks</h2><ul>"
                + named(
                    overdue,
                    "next check due {due}, "
                    "<b class='overdue'>overdue by {days} days</b>",
                )
                + "</ul>"
                if overdue
                else ""
            )
            + (
                "<h2>Incomplete kits</h2><ul>"
                + named(incomplete, "missing: {missing}")
                + "</ul>"
                if incomplete
                else ""
            )
            + (
                "<h2>Never checked</h2><ul>"
                + named(never, "next check due {due} from placed date")
                + "</ul>"
                if never
                else ""
            )
            + "<p><a href='/first-aid.csv'>Export CSV</a></p>"
            "<form method='post' class='card'><h2>Register kit</h2>"
            "<label>Kit ID</label><input name='kit_id'>"
            "<label>Site</label><select name='site_id'>"
            + self.site_options(conn, choose=True)
            + "</select>"
            "<label>Location</label><input name='location'>"
            "<label>Contents — the list your site uses</label>"
            "<input name='contents'>"
            "<label>Responsible person</label><input name='responsible'>"
            "<label>Placed date (YYYY-MM-DD)</label>"
            "<input name='placed_date'>"
            "<label>Check interval in days — you enter it</label>"
            "<input name='check_interval_days'>"
            "<label>Notes</label><input name='notes'>"
            "<button>Register kit</button></form>"
            "<table><tr><th>Kit</th><th>Site</th><th>Location</th>"
            "<th>Contents</th><th>Responsible</th>"
            "<th>Last check</th><th>Status</th>"
            "<th>Next check due</th></tr>" + rows_html + "</table>"
        )
        return self.html("First-aid kits", body)

    def _kit_create(self, conn: Connection, f: Fields) -> Response:
        keys = (
            "kit_id",
            "site_id",
            "location",
            "contents",
            "responsible",
            "placed_date",
            "check_interval_days",
            "notes",
        )
        values = {k: f.get(k, "").strip() for k in keys}
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in (
                "kit_id",
                "site_id",
                "location",
                "contents",
                "responsible",
                "placed_date",
            )
            if not values[k]
        ]
        if values["placed_date"] and not self.valid_date(values["placed_date"]):
            errors.append(
                f"placed_date '{values['placed_date']}' is not a valid YYYY-MM-DD date."
            )
        elif values["placed_date"] > self.today_fn().isoformat():
            # A kit is placed on a day that happened: dated after
            # today (one day late is the usual typo) it records a
            # kit nobody has placed and pushes its first check
            # due date out past the real one.
            errors.append(
                f"placed_date {values['placed_date']} is after "
                f"today {self.today_fn().isoformat()}; enter the "
                "date the kit was placed."
            )
        if self.valid_date(values["placed_date"]):
            errors += kit_interval_errors(
                values["check_interval_days"], values["placed_date"]
            )
        elif not values["check_interval_days"]:
            errors.append(
                "check_interval_days is empty; enter the interval "
                "your site uses — none is preselected."
            )
        if values["site_id"]:
            site_error = site_id_error(conn, values["site_id"])
            if site_error:
                errors.append(site_error)
            elif values["site_id"].isdigit() and self.valid_date(values["placed_date"]):
                site = conn.execute(
                    "SELECT * FROM sites WHERE id=?", (int(values["site_id"]),)
                ).fetchone()
                problem = self.lifecycle_error(
                    site, values["placed_date"], "first-aid kit"
                )
                if problem:
                    errors.append(problem)
        duplicate = duplicate_id_error(
            conn, "first_aid_kits", "kit_id", values["kit_id"], "Kit ID", "kit"
        )
        if duplicate:
            errors.append(duplicate)
        if errors:
            return self.html(
                "First-aid kits",
                self.errors_block(errors)
                + "<p><a href='/first-aid'>First-aid kits</a></p>",
            )
        cur = conn.execute(
            "INSERT INTO first_aid_kits(kit_id, site_id, location, "
            "contents, responsible, placed_date, "
            "check_interval_days, notes) VALUES(?,?,?,?,?,?,?,?)",
            (
                values["kit_id"],
                int(values["site_id"]),
                values["location"],
                values["contents"],
                values["responsible"],
                values["placed_date"],
                interval_days_value(values["check_interval_days"]),
                values["notes"],
            ),
        )
        return self.redirect(f"/first-aid/{cur.lastrowid}")

    # -- detail + actions -----------------------------------------------
    def first_aid_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        kit = self._kit(conn, pk)
        if kit is None:
            return self.html("First-aid kit", "<h1>Not found</h1>", "404 Not Found")
        if method == "POST":
            return self._kit_action(conn, kit, f)
        today = self.today_fn().isoformat()
        checks = self._checks_by_kit(conn).get(int(kit["id"]), [])
        flags = kit_flags(kit, checks, today)
        status = self._status_text(flags)
        flag = ""
        if flags["overdue_days"]:
            flag = f" <b class='overdue'>overdue by {flags['overdue_days']} days</b>"
        weekly = ""
        if int(kit["check_interval_days"]) > 7:
            weekly = f"<br><b class='overdue'>{WEEKLY_FLAG}</b>"
        last = last_check(checks)
        body = (
            f"<h1>{esc(kit['kit_id'])} — first-aid kit</h1>"
            f"<p>Site: {esc(kit['site_name'])} · "
            f"location: {esc(kit['location'])}<br>"
            f"Contents: {esc(kit['contents'])}<br>"
            f"Responsible: {esc(kit['responsible'])}<br>"
            f"Placed: {esc(kit['placed_date'])} · check every "
            f"{kit['check_interval_days']} days as entered · "
            f"next check due {flags['due']}{flag}{weekly}<br>"
            f"Status: <b>{status}</b>"
            + (f" ({esc(kit['withdraw_reason'])})" if status == "withdrawn" else "")
            + (
                f" — missing: {esc(last['missing_items'])}"
                if status == "incomplete" and last is not None
                else ""
            )
            + "</p>"
            f"<p>{esc(kit['notes'])}</p>"
            + (
                f"<p>{esc(kit['correction_note'])}</p>"
                if kit["correction_note"]
                else ""
            )
            + "<p><a href='/first-aid'>All first-aid kits</a></p>"
            "<h2>Checks</h2><ul>"
        )
        for check in checks:
            state = "withdrawn" if check["withdrawn"] else "standing"
            body += (
                f"<li>{esc(check['checked_date'])} by "
                f"{esc(check['checked_by'])} — {esc(check['result'])}"
                + (
                    f" (missing: {esc(check['missing_items'])})"
                    if check["missing_items"]
                    else ""
                )
                + f" [{state}]"
                + (
                    f" {esc(check['withdraw_reason'])}"
                    if check["withdraw_reason"]
                    else ""
                )
                + (
                    f" ({esc(check['correction_note'])})"
                    if check["correction_note"]
                    else ""
                )
                + "</li>"
            )
        body += "</ul>"
        site_options = "".join(
            f"<option value='{s['id']}'"
            + (" selected" if int(s["id"]) == int(kit["site_id"]) else "")
            + f">{esc(s['name'])}</option>"
            for s in conn.execute("SELECT id, name FROM sites ORDER BY name, id")
        )
        if not kit["withdrawn"]:
            body += (
                "<form method='post' class='card'><h2>Record check</h2>"
                "<input type='hidden' name='form' value='check'>"
                "<label>Checked date (YYYY-MM-DD)</label>"
                "<input name='checked_date'>"
                "<label>Checked by</label><input name='checked_by'>"
                "<label>Result</label><select name='result'>"
                "<option value=''>— choose —</option>"
                "<option value='complete'>complete</option>"
                "<option value='missing'>missing items</option>"
                "</select>"
                "<label>Missing items (name them)</label>"
                "<input name='missing_items'>"
                "<label>Notes</label><input name='notes'>"
                "<button>Record check</button></form>"
                "<form method='post' class='card'>"
                "<h2>Correct kit</h2>"
                "<input type='hidden' name='form' value='correct'>"
                "<label>Kit ID</label>"
                f"<input name='kit_id' value='{esc(kit['kit_id'])}'>"
                "<label>Site</label><select name='site_id'>"
                + site_options
                + "</select>"
                "<label>Location</label>"
                f"<input name='location' value='{esc(kit['location'])}'>"
                "<label>Contents</label>"
                f"<input name='contents' value='{esc(kit['contents'])}'>"
                "<label>Responsible person</label>"
                f"<input name='responsible' value='{esc(kit['responsible'])}'>"
                "<label>Placed date (YYYY-MM-DD)</label>"
                f"<input name='placed_date' value='{esc(kit['placed_date'])}'>"
                "<label>Check interval in days</label>"
                "<input name='check_interval_days' "
                f"value='{kit['check_interval_days']}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label>"
                "<input name='event_date'>"
                "<button>Correct</button></form>"
                + withdraw_restore_form("withdraw", "Withdraw kit")
            )
        else:
            body += withdraw_restore_form("restore", "Restore kit")
        for check in checks:
            form = "restore_check" if check["withdrawn"] else "withdraw_check"
            label = "Restore" if check["withdrawn"] else "Withdraw"
            body += (
                "<form method='post' class='card'>"
                f"<h2>{label} check {esc(check['checked_date'])}</h2>"
                f"<input type='hidden' name='form' value='{form}'>"
                f"<input type='hidden' name='check_id' "
                f"value='{check['id']}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label>"
                "<input name='event_date'>"
                f"<button>{label} check</button></form>"
                "<form method='post' class='card'>"
                f"<h2>Correct check {esc(check['checked_date'])}</h2>"
                "<input type='hidden' name='form' value='correct_check'>"
                f"<input type='hidden' name='check_id' "
                f"value='{check['id']}'>"
                "<label>Checked date (YYYY-MM-DD)</label>"
                f"<input name='checked_date' "
                f"value='{esc(check['checked_date'])}'>"
                "<label>Checked by</label>"
                f"<input name='checked_by' "
                f"value='{esc(check['checked_by'])}'>"
                "<label>Result</label><select name='result'>"
                "<option value='complete'"
                + (" selected" if check["result"] == "complete" else "")
                + ">complete</option>"
                "<option value='missing'"
                + (" selected" if check["result"] == "missing" else "")
                + ">missing items</option></select>"
                "<label>Missing items (name them)</label>"
                f"<input name='missing_items' "
                f"value='{esc(check['missing_items'] or '')}'>"
                "<label>Reason</label><input name='reason'>"
                "<button>Correct check</button></form>"
            )
        return self.html(f"{kit['kit_id']} — first-aid kit", body)

    def _kit_refusal(self, kit: Row, errors: list[str]) -> Response:
        return self.html(
            "First-aid kit",
            self.errors_block(errors)
            + f"<p><a href='/first-aid/{kit['id']}'>Back to kit</a></p>",
        )
