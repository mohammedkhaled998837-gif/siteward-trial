"""Near miss and hazard report pages.

A near miss (nobody was hurt, but somebody could have been) and a
hazard report (a condition somebody spotted) are recorded the same
way and can each be converted into exactly one corrective action.
The report keeps its own identity and count; the action is linked,
never a second copy of the report, and converting twice is refused
naming the action that already exists.
"""

from .. import store
from ..importing_common import canonical_id, identity_key
from .common import Connection, Fields, Files, Response, esc
from .hazards_actions import HazardsActionsMixin
from .hazards_common import IMPORT_COLUMNS as IMPORT_COLUMNS
from .hazards_common import KINDS as KINDS
from .hazards_common import _csv_cell as _csv_cell
from .hazards_common import _status as _status
from .hazards_common import (
    hazard_corrections,
    identical_live_hazard,
    median_open_age,
    median_open_age_text,
)
from .hazards_import import HazardsImportMixin


class HazardsMixin(HazardsActionsMixin, HazardsImportMixin):
    def _hazard_errors(
        self, conn: Connection, values: dict[str, str], *, with_id: bool
    ) -> list[str]:
        errors: list[str] = []
        if with_id:
            if not values["report_id"]:
                errors.append("Report id is required; it is the report's identity.")
            elif any(
                identity_key(row[0]) == identity_key(values["report_id"])
                for row in conn.execute("SELECT report_id FROM hazard_reports")
            ):
                errors.append(
                    f"Report id '{values['report_id']}' is already recorded; "
                    "the same report is never recorded twice. Nothing was saved."
                )
        if values["kind"] not in KINDS:
            errors.append(
                "Choose the kind: near miss (it nearly happened) or hazard "
                "(a condition somebody spotted). Nothing was preselected."
            )
        site = None
        if not values["site_id"]:
            errors.append("Choose a site.")
        else:
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (values["site_id"],)
            ).fetchone()
            if site is None:
                errors.append(
                    f"Site #{values['site_id']} does not exist — choose an "
                    "existing site from the list. Nothing was saved."
                )
        if not values["reported_date"]:
            errors.append("Reported date is required.")
        elif not self.valid_date(values["reported_date"]):
            errors.append(
                f"Reported date '{values['reported_date']}' is not a valid date."
            )
        elif values["reported_date"] > self.today_fn().isoformat():
            # A report records what was seen: dated after today
            # (one day late is the usual typo) it ages backwards
            # and reads as already reported before anyone saw it.
            errors.append(
                f"reported_date {values['reported_date']} is after today "
                f"{self.today_fn().isoformat()}; a report is recorded "
                "after it is made, so enter the date it was reported. "
                "Nothing was saved."
            )
        if site is not None and self.valid_date(values["reported_date"]):
            problem = self.lifecycle_error(site, values["reported_date"], "report")
            if problem:
                errors.append(problem)
        if not values["location"]:
            errors.append("Location is required: where was it?")
        if not values["description"]:
            errors.append("What happened / what was seen is required.")
        if (
            values["kind"] in KINDS
            and site is not None
            and self.valid_date(values["reported_date"])
            and values["location"]
            and values["description"]
        ):
            standing_id = identical_live_hazard(conn, values)
            if standing_id:
                errors.append(
                    f"This is identical to live report "
                    f"'{standing_id}', already recorded; "
                    "the same report is never recorded twice. "
                    "Nothing was saved."
                )
        for label, value, limit in (
            ("Report id", values["report_id"], 100),
            ("Reporter", values["reporter"], 300),
            ("Location", values["location"], 300),
            ("Description", values["description"], 10000),
            ("Immediate action", values["immediate_action"], 10000),
        ):
            if len(value) > limit:
                errors.append(
                    f"{label} is {len(value)} characters; the limit is "
                    f"{limit} characters."
                )
        return errors

    @staticmethod
    def _hazard_values(f: Fields) -> dict[str, str]:
        return {
            "report_id": canonical_id(f.get("report_id", "")),
            "kind": f.get("kind", "").strip(),
            "site_id": f.get("site_id", "").strip(),
            "reported_date": f.get("reported_date", "").strip(),
            "reporter": f.get("reporter", "").strip(),
            "location": f.get("location", "").strip(),
            "description": f.get("description", "").strip(),
            "immediate_action": f.get("immediate_action", "").strip(),
        }

    def _hazard_form(
        self, conn: Connection, values: dict[str, str], *, with_id: bool
    ) -> str:
        kind_options = "<option value=''>— choose —</option>" + "".join(
            f"<option value='{kind}'"
            f"{' selected' if values['kind'] == kind else ''}>{label}</option>"
            for kind, label in KINDS.items()
        )
        id_field = (
            "<label>Report id (your identity for this report)</label>"
            f"<input name='report_id' required value='{esc(values['report_id'])}'>"
            if with_id
            else ""
        )
        return f"""
        {id_field}
        <label>Kind</label><select name='kind' required>{kind_options}</select>
        <label>Site</label><select name='site_id' required>
        {self.site_options(conn, values["site_id"], choose=True)}</select>
        <label>Reported date</label>
        <input type='date' name='reported_date' required
        value='{esc(values["reported_date"])}'>
        <label>Reporter (leave blank if not named)</label>
        <input name='reporter' value='{esc(values["reporter"])}'>
        <label>Location</label>
        <input name='location' required value='{esc(values["location"])}'>
        <label>What happened / what was seen</label>
        <textarea name='description' required>{esc(values["description"])}</textarea>
        <label>Immediate action taken</label>
        <textarea name='immediate_action'>{esc(values["immediate_action"])}</textarea>
        """

    def hazards(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        error = ""
        values = self._hazard_values(f)
        if method == "POST":
            errors = self._hazard_errors(conn, values, with_id=True)
            if errors:
                error = self.errors_block(errors)
            else:
                cur = conn.execute(
                    "INSERT INTO hazard_reports(report_id,kind,site_id,"
                    "reported_date,reporter,location,description,"
                    "immediate_action) VALUES(?,?,?,?,?,?,?,?)",
                    (
                        values["report_id"],
                        values["kind"],
                        values["site_id"],
                        values["reported_date"],
                        values["reporter"],
                        values["location"],
                        values["description"],
                        values["immediate_action"],
                    ),
                )
                store.audit(
                    conn,
                    "hazard_report",
                    cur.lastrowid,
                    "recorded",
                    f"{values['report_id']} ({values['kind']})",
                    on=self.today_fn(),
                )
                return self.redirect(f"/hazards/{cur.lastrowid}")
        live = conn.execute(
            "SELECT h.kind, COUNT(*) n, "
            "SUM(a.id IS NOT NULL AND a.status!='withdrawn') converted "
            "FROM hazard_reports h LEFT JOIN actions a ON a.id=h.action_id "
            "WHERE h.withdrawn=0 GROUP BY h.kind"
        ).fetchall()
        by_kind = {row["kind"]: row for row in live}
        near = by_kind["near_miss"]["n"] if "near_miss" in by_kind else 0
        hazard = by_kind["hazard"]["n"] if "hazard" in by_kind else 0
        converted = sum(row["converted"] or 0 for row in live)
        total = near + hazard
        withdrawn = conn.execute(
            "SELECT COUNT(*) FROM hazard_reports WHERE withdrawn=1"
        ).fetchone()[0]
        median_age, open_count = median_open_age(conn, self.today_fn())
        median_sentence = (
            f"Median age of the {open_count} live open report(s): "
            f"{median_open_age_text(median_age)} day(s) since reported "
            "(the middle age, so one long-open report does not move "
            "it the way a mean would; withdrawn reports and reports "
            "carried by a live corrective action are outside it, "
            "and no age is a deadline)."
            if median_age is not None
            else "Median age of the live open reports: undefined "
            "(no live open report; never 0)."
        )
        rows = ""
        for r in conn.execute(
            "SELECT h.*, s.name site_name, a.status action_status "
            "FROM hazard_reports h "
            "JOIN sites s ON s.id=h.site_id "
            "LEFT JOIN actions a ON a.id=h.action_id "
            "ORDER BY h.reported_date, h.id"
        ):
            action = (
                f" · <a href='/actions/{r['action_id']}'>action #{r['action_id']}</a>"
                if r["action_id"]
                else ""
            )
            if r["withdrawn"] and r["withdraw_reason"]:
                action += f" · {esc(r['withdraw_reason'])}"
            rows += (
                f"<tr><td><a href='/hazards/{r['id']}'>"
                f"{esc(r['report_id'])}</a></td>"
                f"<td>{esc(KINDS.get(r['kind'], r['kind']))}</td>"
                f"<td>{esc(r['site_name'])}</td>"
                f"<td>{esc(r['reported_date'])}</td>"
                f"<td>{esc(r['reporter'] or 'not named')}</td>"
                f"<td>{esc(r['location'])}</td>"
                f"<td>{esc(r['description'])}</td>"
                f"<td>{_status(r)}{action}</td></tr>"
            )
        body = (
            "<h1>Near misses &amp; hazard reports</h1>"
            f"<p>{total} live report(s): {near} near miss(es), "
            f"{hazard} hazard(s) — {total - converted} open, "
            f"{converted} converted to a corrective action. "
            f"{withdrawn} withdrawn report(s) are counted in neither. "
            + median_sentence
            + "</p>"
            "<p><a href='/hazards.csv'>Export CSV</a></p>"
            + error
            + "<div class='card'><table><tr><th>Report</th><th>Kind</th>"
            "<th>Site</th><th>Reported</th><th>Reporter</th>"
            f"<th>Location</th><th>What happened / was seen</th>"
            f"<th>Status</th></tr>{rows}</table></div>"
            "<form method='post' class='card'><h2>Record a report</h2>"
            + self._hazard_form(conn, values, with_id=True)
            + "<button>Record report</button></form>"
            "<form method='post' action='/hazards/import' "
            "enctype='multipart/form-data' class='card'>"
            "<h2>Import reports (CSV)</h2>"
            "<p>Columns: " + ", ".join(IMPORT_COLUMNS) + ". The site is "
            "named as recorded. Any error imports nothing and every "
            "error is named with its line.</p>"
            "<label>File encoding</label><select name='encoding' required>"
            "<option value=''>— choose —</option>"
            "<option value='utf-8'>UTF-8</option>"
            "<option value='windows-1256'>Windows-1256 (Arabic Excel)</option>"
            "</select>"
            "<label>File</label><input type='file' name='file' required>"
            "<button>Import reports</button></form>"
        )
        return self.html("Near misses & hazard reports", body)

    def hazard_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        report_pk: str,
    ) -> Response:
        row = conn.execute(
            "SELECT h.*, s.name site_name, a.status action_status "
            "FROM hazard_reports h "
            "JOIN sites s ON s.id=h.site_id "
            "LEFT JOIN actions a ON a.id=h.action_id WHERE h.id=?",
            (report_pk,),
        ).fetchone()
        if row is None:
            return self.html("Report", "<h1>Report not found</h1>", "404 Not Found")
        values = {
            "report_id": row["report_id"],
            "kind": row["kind"],
            "site_id": str(row["site_id"]),
            "reported_date": row["reported_date"],
            "reporter": row["reporter"],
            "location": row["location"],
            "description": row["description"],
            "immediate_action": row["immediate_action"],
        }
        status = _status(row)
        parts = [
            (
                f"<h1>{esc(row['report_id'])} — "
                f"{esc(KINDS.get(row['kind'], row['kind']))}</h1>"
            ),
            (
                "<div class='card'>"
                f"<p>Site: {esc(row['site_name'])} · Reported: "
                f"{esc(row['reported_date'])} · Reporter: "
                f"{esc(row['reporter'] or 'not named')} · Status: {status}</p>"
                f"<p>Location: {esc(row['location'])}</p>"
                f"<p>{esc(row['description'])}</p>"
                f"<p>Immediate action: "
                f"{esc(row['immediate_action'] or '—')}</p></div>"
            ),
        ]
        parts.extend(
            f"<p>{esc(c['event'].capitalize())} {esc(c['event_date'])}: "
            f"{esc(c['detail'])}</p>"
            for c in hazard_corrections(conn, row["id"])
        )
        if row["action_id"] and row["action_status"] == "withdrawn":
            parts.append(
                f"<p>Its <a href='/actions/{row['action_id']}'>"
                f"corrective action #{row['action_id']}</a> was "
                "withdrawn, so this report is open again until that "
                "action is restored on its screen; no live action "
                "carries the work.</p>"
            )
        elif row["action_id"]:
            parts.append(
                f"<p>Converted to <a href='/actions/{row['action_id']}'>"
                f"corrective action #{row['action_id']}</a>. The report "
                "is counted once here and the work once there.</p>"
            )
        elif not row["withdrawn"]:
            parts.append(
                f"<form method='post' action='/hazards/{row['id']}/convert' "
                "class='card'><h2>Convert to a corrective action</h2>"
                "<label>What must be done</label>"
                "<input name='title' required>"
                "<label>Owner (named person)</label>"
                "<input name='owner' required>"
                "<label>Due date</label>"
                "<input type='date' name='due_date' required>"
                "<label><input type='checkbox' "
                "name='confirm_duplicate_action' value='1'> An "
                "identical open action exists but this is "
                "genuinely separate work</label>"
                "<input name='duplicate_action_reason' "
                "placeholder='Why it is separate work "
                "(required only then)'>"
                "<button>Convert</button></form>"
            )
        if row["withdrawn"]:
            parts.append(
                f"<p>Withdrawn: {esc(row['withdraw_reason'])}</p>"
                f"<form method='post' action='/hazards/{row['id']}/restore' "
                "class='card'><button>Restore report</button></form>"
            )
        else:
            parts.append(
                f"<form method='post' action='/hazards/{row['id']}/edit' "
                "class='card'><h2>Correct this report</h2>"
                + self._hazard_form(conn, values, with_id=False)
                + "<label>Reason for the correction</label>"
                "<input name='reason' required>"
                "<button>Save correction</button></form>"
            )
            if not row["action_id"] or row["action_status"] == "withdrawn":
                parts.append(
                    f"<form method='post' action='/hazards/{row['id']}/withdraw' "
                    "class='card'><h2>Withdraw this report</h2>"
                    "<label>Reason</label><input name='reason' required>"
                    "<button>Withdraw</button></form>"
                )
        parts.append("<p><a href='/hazards'>All reports</a></p>")
        return self.html(f"Report {row['report_id']}", "".join(parts))
