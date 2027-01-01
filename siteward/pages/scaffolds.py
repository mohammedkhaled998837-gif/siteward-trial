"""Scaffold tag/inspection register.

29 CFR 1926.451(f)(3) requires scaffolds and scaffold
components to be inspected for visible defects by a competent
person before each work shift and after any occurrence that
could affect structural integrity; a competent person is one
capable of identifying existing and predictable hazards and
authorized to take prompt corrective measures (1926.32(f))
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.451
and https://www.ecfr.gov/current/title-29/section-1926.32).
No paragraph requires a tag or sets a tag-validity interval,
so the tag and the inspection interval in days are the
manager's, entered for each scaffold with nothing
preselected, and this register does not replace the
before-shift inspection. A scaffold whose latest standing
inspection failed is listed do-not-use until a later pass;
the next inspection due date is the latest standing
inspection (or the erected date, if none) plus the entered
interval.
"""

from datetime import date, timedelta
from typing import cast

from .common import Connection, Fields, Files, Response, Row, duplicate_id_error, esc
from .scaffolds_actions import (
    ScaffoldsActionsMixin,
    next_due,
    scaffold_future_error,
    scaffold_status,
)


class ScaffoldsMixin(ScaffoldsActionsMixin):
    def _scaffold(self, conn: Connection, pk: str) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT s.*, t.name AS site_name FROM scaffolds s "
                "LEFT JOIN sites t ON t.id=s.site_id WHERE s.id=?",
                (pk,),
            ).fetchone(),
        )

    def _scaffold_rows(self, conn: Connection) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT s.*, t.name AS site_name FROM scaffolds s "
                "LEFT JOIN sites t ON t.id=s.site_id "
                "ORDER BY s.erected_date, s.id"
            ).fetchall(),
        )

    def _scaffold_latest(self, conn: Connection, scaffold_pk: object) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT * FROM scaffold_inspections WHERE scaffold_pk=? "
                "AND withdrawn=0 ORDER BY inspected_date DESC, id DESC "
                "LIMIT 1",
                (scaffold_pk,),
            ).fetchone(),
        )

    @staticmethod
    def _scaffold_interval_errors(value: str, erected_date: str) -> list[str]:
        if not value.isascii() or not value.isdigit() or not value.strip("0"):
            return [
                (
                    f"inspection_interval_days '{value}' is not a "
                    "whole number of days of at least 1; enter the "
                    "interval your site uses for this scaffold — "
                    "none is preselected."
                )
            ]
        try:
            if len(value.lstrip("0")) > 7:
                raise OverflowError
            date.fromisoformat(erected_date) + timedelta(days=int(value.lstrip("0")))
        except (OverflowError, ValueError):
            return [
                (
                    f"inspection_interval_days '{value}' puts the "
                    "next inspection due date past any date that "
                    "can be shown; enter the interval your site uses."
                )
            ]
        return []

    # -- list + create --------------------------------------------------
    def scaffolds(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            return self._scaffold_create(conn, f)
        today = self.today_fn().isoformat()
        rows = self._scaffold_rows(conn)
        entries = [(r, self._scaffold_latest(conn, r["id"])) for r in rows]
        live = [(r, latest) for r, latest in entries if not r["withdrawn"]]
        overdue = [
            (r, latest)
            for r, latest in live
            if scaffold_status(r, latest, today) == "overdue"
        ]
        do_not_use = [
            (r, latest)
            for r, latest in live
            if scaffold_status(r, latest, today) == "do not use"
        ]
        never = [(r, latest) for r, latest in live if latest is None]
        attention_html = ""
        for r, latest in do_not_use + overdue:
            status = scaffold_status(r, latest, today)
            due = next_due(r, latest)
            if status == "do not use":
                detail = (
                    f"<b class='overdue'>do not use</b> — failed "
                    f"{esc(latest['inspected_date'] if latest else '')}: "
                    f"{esc(latest['findings'] if latest else '')}"
                )
            else:
                days = (date.fromisoformat(today) - date.fromisoformat(due)).days
                detail = (
                    f"inspection due {due}, "
                    f"<b class='overdue'>overdue by {days} days</b>"
                )
            attention_html += (
                f"<li><a href='/scaffolds/{r['id']}'>{esc(r['tag_id'])}</a> "
                f"{esc(r['location'])} — {detail}</li>"
            )
        rows_html = ""
        for r, latest in entries:
            status = scaffold_status(r, latest, today)
            due = next_due(r, latest)
            flag = ""
            if status == "overdue":
                days = (date.fromisoformat(today) - date.fromisoformat(due)).days
                flag = f" <b class='overdue'>overdue by {days} days</b>"
            elif status == "due today":
                flag = " <b>due today</b>"
            rows_html += (
                f"<tr><td><a href='/scaffolds/{r['id']}'>"
                f"{esc(r['tag_id'])}</a></td>"
                f"<td>{esc(r['site_name'])}</td>"
                f"<td>{esc(r['location'])}</td>"
                f"<td>{esc(r['erected_date'])}</td>"
                f"<td>{esc(r['competent_person'])}</td>"
                f"<td>{status}</td><td>{due}{flag}</td></tr>"
            )
        body = (
            "<h1>Scaffold tags</h1>"
            "<p>Each scaffold tagged and inspected by the named "
            "competent person, on the inspection interval in "
            "days you enter for it; no interval is preselected. "
            "A scaffold whose latest inspection failed is do "
            "not use until a later pass.</p>"
            f"<div class='card'>Live scaffolds: {len(live)} · "
            f"overdue inspections: {len(overdue)} · "
            f"do not use: {len(do_not_use)} · "
            f"never inspected: {len(never)} (as of {today})</div>"
            + (
                "<h2>Needs attention</h2><ul>" + attention_html + "</ul>"
                if attention_html
                else ""
            )
            + "<p><a href='/scaffold-tags'>Printable tag cards</a> · "
            "<a href='/scaffolds.csv'>Export CSV</a></p>"
            "<form method='post' class='card'><h2>Tag a scaffold</h2>"
            "<label>Tag ID</label><input name='tag_id'>"
            "<label>Site</label><select name='site_id'>"
            "<option value=''>— choose —</option>"
            + self.site_options(conn)
            + "</select>"
            "<label>Location</label><input name='location'>"
            "<label>Description</label><input name='description'>"
            "<label>Erected date (YYYY-MM-DD)</label>"
            "<input name='erected_date'>"
            "<label>Competent person</label>"
            "<input name='competent_person'>"
            "<label>Inspection interval in days — you enter it</label>"
            "<input name='inspection_interval_days'>"
            "<label>Notes</label><input name='notes'>"
            "<button>Record scaffold</button></form>"
            "<table><tr><th>Tag</th><th>Site</th><th>Location</th>"
            "<th>Erected</th><th>Competent person</th><th>Status</th>"
            "<th>Next inspection due</th></tr>" + rows_html + "</table>"
        )
        return self.html("Scaffold tags", body)

    def _scaffold_create(self, conn: Connection, f: Fields) -> Response:
        keys = (
            "tag_id",
            "site_id",
            "location",
            "description",
            "erected_date",
            "competent_person",
            "inspection_interval_days",
            "notes",
        )
        values = {k: f.get(k, "").strip() for k in keys}
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in (
                "tag_id",
                "site_id",
                "location",
                "erected_date",
                "competent_person",
            )
            if not values[k]
        ]
        if values["erected_date"] and not self.valid_date(values["erected_date"]):
            errors.append(
                f"erected_date '{values['erected_date']}' is not a "
                "valid YYYY-MM-DD date."
            )
        elif values["erected_date"]:
            future = scaffold_future_error(
                "erected_date",
                values["erected_date"],
                self.today_fn().isoformat(),
            )
            if future:
                errors.append(future)
        if self.valid_date(values["erected_date"]):
            errors += self._scaffold_interval_errors(
                values["inspection_interval_days"], values["erected_date"]
            )
        elif not values["inspection_interval_days"]:
            errors.append(
                "inspection_interval_days is empty; enter the "
                "interval your site uses — none is preselected."
            )
        site = None
        if values["site_id"]:
            if (
                values["site_id"].isascii()
                and values["site_id"].isdigit()
                and len(values["site_id"]) <= 18
            ):
                site = conn.execute(
                    "SELECT * FROM sites WHERE id=?", (int(values["site_id"]),)
                ).fetchone()
            if site is None:
                errors.append(f"site_id '{values['site_id']}' is not a recorded site.")
            elif self.valid_date(values["erected_date"]):
                problem = self.lifecycle_error(site, values["erected_date"], "scaffold")
                if problem:
                    errors.append(problem)
        duplicate = duplicate_id_error(
            conn, "scaffolds", "tag_id", values["tag_id"], "Tag ID", "scaffold"
        )
        if duplicate:
            errors.append(duplicate)
        if not errors and site is not None:
            identical = self._scaffold_duplicate_error(
                conn,
                site_id=int(values["site_id"]),
                location=values["location"],
                description=values["description"],
                erected_date=values["erected_date"],
                competent_person=values["competent_person"],
                interval_days=int(values["inspection_interval_days"].lstrip("0")),
                notes=values["notes"],
            )
            if identical:
                errors.append(identical)
        if errors:
            return self.html(
                "Scaffold tags",
                self.errors_block(errors)
                + "<p><a href='/scaffolds'>Scaffold tags</a></p>",
            )
        cur = conn.execute(
            "INSERT INTO scaffolds(tag_id, site_id, location, "
            "description, erected_date, competent_person, "
            "inspection_interval_days, notes) VALUES(?,?,?,?,?,?,?,?)",
            (
                values["tag_id"],
                int(values["site_id"]),
                values["location"],
                values["description"],
                values["erected_date"],
                values["competent_person"],
                int(values["inspection_interval_days"].lstrip("0")),
                values["notes"],
            ),
        )
        return self.redirect(f"/scaffolds/{cur.lastrowid}")

    # -- detail + actions -----------------------------------------------
    def scaffold_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        scaffold = self._scaffold(conn, pk)
        if scaffold is None:
            return self.html("Scaffold", "<h1>Not found</h1>", "404 Not Found")
        if method == "POST":
            return self._scaffold_action(conn, scaffold, f)
        today = self.today_fn().isoformat()
        latest = self._scaffold_latest(conn, scaffold["id"])
        status = scaffold_status(scaffold, latest, today)
        due = next_due(scaffold, latest)
        inspections = conn.execute(
            "SELECT * FROM scaffold_inspections WHERE scaffold_pk=? "
            "ORDER BY inspected_date, id",
            (scaffold["id"],),
        ).fetchall()
        insp_html = ""
        for insp in inspections:
            state = "withdrawn" if insp["withdrawn"] else "standing"
            insp_html += (
                f"<li>{esc(insp['inspected_date'])} — "
                f"<b>{esc(insp['result'])}</b> by "
                f"{esc(insp['competent_person'])}: "
                f"{esc(insp['findings'])} ({state}"
                + (f": {esc(insp['withdraw_reason'])}" if insp["withdrawn"] else "")
                + ")"
                + self._inspection_form(scaffold, insp)
                + "</li>"
            )
        body = (
            f"<h1>{esc(scaffold['tag_id'])} — {esc(scaffold['location'])}</h1>"
            f"<p>Site: {esc(scaffold['site_name'])}<br>"
            f"Description: {esc(scaffold['description'])}<br>"
            f"Erected: {esc(scaffold['erected_date'])}<br>"
            f"Competent person: {esc(scaffold['competent_person'])}<br>"
            f"Inspection interval: every "
            f"{scaffold['inspection_interval_days']} days as entered · "
            f"next inspection due {due}<br>"
            f"Status: <b>{status}</b>"
            + (
                f" ({esc(scaffold['withdraw_reason'])})"
                if status == "withdrawn"
                else ""
            )
            + "</p>"
            f"<p>{esc(scaffold['notes'])}</p>"
            + (
                f"<p>{esc(scaffold['correction_note'])}</p>"
                if scaffold["correction_note"]
                else ""
            )
            + "<h2>Inspections</h2><ul>"
            + (insp_html or "<li>None recorded yet.</li>")
            + "</ul>"
            + f"<p><a href='/scaffolds/{scaffold['id']}/tag'>"
            "Printable tag card</a> · "
            "<a href='/scaffolds'>All scaffold tags</a></p>"
        )
        if not scaffold["withdrawn"]:
            body += (
                "<form method='post' class='card'>"
                "<h2>Record inspection</h2>"
                "<input type='hidden' name='form' value='inspect'>"
                "<label>Inspected date (YYYY-MM-DD)</label>"
                "<input name='inspected_date'>"
                "<label>Competent person</label>"
                "<input name='competent_person'>"
                "<label>Result</label><select name='result'>"
                "<option value=''>— choose —</option>"
                "<option value='pass'>pass</option>"
                "<option value='fail'>fail</option></select>"
                "<label>Findings</label><input name='findings'>"
                "<button>Record inspection</button></form>"
                "<form method='post' class='card'>"
                "<h2>Correct inspection interval</h2>"
                "<input type='hidden' name='form' value='correct'>"
                "<label>Inspection interval in days</label>"
                "<input name='inspection_interval_days'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct</button></form>"
                "<form method='post' class='card'>"
                "<h2>Replace tag</h2>"
                "<input type='hidden' name='form' value='correct_tag'>"
                "<label>Replacement tag</label><input name='tag_id'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Replace tag</button></form>"
                "<form method='post' class='card'>"
                "<h2>Correct competent person</h2>"
                "<input type='hidden' name='form' value='correct_competent'>"
                "<label>Competent person</label>"
                f"<input name='competent_person' "
                f"value='{esc(scaffold['competent_person'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct competent person</button></form>"
                "<form method='post' class='card'>"
                "<h2>Correct location</h2>"
                "<input type='hidden' name='form' value='correct_location'>"
                "<label>Location</label>"
                f"<input name='location' value='{esc(scaffold['location'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct location</button></form>"
                "<form method='post' class='card'>"
                "<h2>Correct description</h2>"
                "<input type='hidden' name='form' "
                "value='correct_description'>"
                "<label>Description</label>"
                f"<input name='description' value='{esc(scaffold['description'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct description</button></form>"
                "<form method='post' class='card'>"
                "<h2>Correct erected date</h2>"
                "<input type='hidden' name='form' value='correct_erected'>"
                "<label>Erected date (YYYY-MM-DD)</label>"
                f"<input name='erected_date' "
                f"value='{esc(scaffold['erected_date'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct erected date</button></form>"
                "<form method='post' class='card'>"
                "<h2>Correct site</h2>"
                "<input type='hidden' name='form' value='correct_site'>"
                "<label>Site</label><select name='site_id'>"
                "<option value=''>— choose —</option>"
                + self.site_options(conn, scaffold["site_id"])
                + "</select>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct site</button></form>"
                "<form method='post' class='card'>"
                "<h2>Withdraw scaffold</h2>"
                "<input type='hidden' name='form' value='withdraw'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Withdraw</button></form>"
            )
        else:
            body += (
                "<form method='post' class='card'>"
                "<h2>Restore scaffold</h2>"
                "<input type='hidden' name='form' value='restore'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Restore</button></form>"
            )
        return self.html(f"{scaffold['tag_id']} — scaffold", body)

    @staticmethod
    def _inspection_form(scaffold: Row, insp: Row) -> str:
        if scaffold["withdrawn"]:
            return ""
        form = "restore_inspection" if insp["withdrawn"] else "withdraw_inspection"
        label = "Restore inspection" if insp["withdrawn"] else "Withdraw inspection"
        correct = ""
        if not insp["withdrawn"]:
            correct = (
                "<form method='post'>"
                "<input type='hidden' name='form' value='correct_inspection'>"
                f"<input type='hidden' name='inspection_id' value='{insp['id']}'>"
                "<label>Result</label><select name='result'>"
                "<option value=''>— choose —</option>"
                "<option value='pass'>pass</option>"
                "<option value='fail'>fail</option></select>"
                "<label>Findings</label>"
                f"<input name='findings' value='{esc(insp['findings'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct inspection</button></form>"
            )
        return (
            correct + "<form method='post'>"
            f"<input type='hidden' name='form' value='{form}'>"
            f"<input type='hidden' name='inspection_id' value='{insp['id']}'>"
            "<label>Reason</label><input name='reason'>"
            "<label>Actor</label><input name='actor'>"
            "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
            f"<button>{label}</button></form>"
        )

    def _scaffold_refusal(self, scaffold: Row, errors: list[str]) -> Response:
        return self.html(
            "Scaffold",
            self.errors_block(errors)
            + f"<p><a href='/scaffolds/{scaffold['id']}'>Back to scaffold</a></p>",
        )
