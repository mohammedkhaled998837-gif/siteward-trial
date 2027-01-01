"""Incident viewing pages: list, case detail and Form 301."""

from collections.abc import Iterable
from typing import TYPE_CHECKING

from .. import rules, store
from .common import Connection, Fields, Files, PageMixin, Response, Row, esc


class IncidentDetailMixin(PageMixin):
    if TYPE_CHECKING:
        # Provided by the reports mixin in the combined app class;
        # declared here so this module checks on its own. A runtime
        # stub would shadow the real method, so it is type-only.
        def _log_view_warning(self, conn: Connection, cases: Iterable[Row]) -> str: ...

        # Provided by InspectionsMixin in the combined app.
        @staticmethod
        def _control_char(
            label: str, value: str, long_text: bool = False
        ) -> str | None: ...

    def incidents(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        rows = ""
        for i in conn.execute(
            "SELECT i.*, s.name site_name FROM incidents i "
            "JOIN sites s ON s.id=i.site_id "
            "ORDER BY i.incident_date DESC, i.id DESC"
        ):
            if i["withdrawn"]:
                decision = "withdrawn"
            elif not i["decided"]:
                decision = "undecided"
            elif i["recordable"]:
                decision = f"recordable ({i['case_number']})"
            else:
                decision = "not recordable"
            name = "Privacy Case" if i["privacy_case"] else i["employee_name"]
            rows += (
                f"<tr><td><a"
                f" href='/incidents/{i['id']}'>{esc(i['incident_date'])}</a></td>"
                f"<td>{esc(name)}</td><td>{esc(i['site_name'])}</td>"
                f"<td>{esc(i['description'])}</td><td>{esc(decision)}</td></tr>"
            )
        body = (
            "<h1>Injuries &amp; illnesses</h1>"
            "<p><a href='/incidents/new'>Record an injury or illness</a></p>"
            "<div class='card'><table><tr><th>Date</th><th>Employee</th>"
            f"<th>Site</th><th>Description</th><th>Decision</th></tr>{rows}"
            "</table></div>"
        )
        return self.html("Injuries & illnesses", body)

    def incident_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        incident_id: str,
    ) -> Response:
        i = conn.execute(
            "SELECT i.*, s.name site_name FROM incidents i "
            "JOIN sites s ON s.id=i.site_id WHERE i.id=?",
            (incident_id,),
        ).fetchone()
        if i is None:
            return self.html("Not found", "<h1>Case not found</h1>", "404 Not Found")
        if not i["decided"]:
            banner = (
                "<div class='warn'><b>Classification undecided.</b> "
                f"<a href='/incidents/{i['id']}/edit'>Walk the "
                "decision questions</a>.</div>"
            )
        elif i["recordable"] and self._log_view_warning(conn, [i]):
            banner = (
                "<div class='err'><b>Recordable</b> — case "
                f"{esc(i['case_number'])}; see the 1904.31 "
                "log-view warning below before putting it on "
                f"the OSHA 300 Log for {esc(i['site_name'])}.</div>"
            )
        elif i["recordable"]:
            banner = (
                "<div class='err'><b>Recordable</b> — case "
                f"{esc(i['case_number'])} on the OSHA 300 Log for "
                f"{esc(i['site_name'])}.</div>"
            )
        else:
            banner = "<div class='ok'><b>Not recordable.</b></div>"
        severe = ""
        severe_hours = rules.severe_event_hours(i)
        if severe_hours == 8:
            severe = (
                "<div class='err'><b>Report to OSHA within 8 hours</b> "
                "of finding out about a work-related fatality "
                "(1904.39): nearest Area Office, 1-800-321-6742, or "
                "OSHA's online reporting application.</div>"
            )
        elif severe_hours == 24:
            severe = (
                "<div class='err'><b>Report to OSHA within 24 hours</b> "
                "(1904.39): in-patient hospitalization, amputation, "
                "or loss of an eye — nearest Area Office, "
                "1-800-321-6742, or OSHA's online reporting "
                "application.</div>"
            )
        reasons = "".join(
            f"<p>{esc(r)}</p>" for r in i["decision_reasons"].split("\n") if r
        )
        forced = {
            "needlestick": ("injury", True),
            "hearing_loss": ("hearing_loss", False),
            "tuberculosis": ("respiratory", False),
        }.get(i["special_criterion"])
        if forced:
            label, section = rules.SPECIAL_CRITERIA[i["special_criterion"]]
            reasons += (
                f"<p><b>Case type set by the special criterion:</b> "
                f"{esc(label)} ({esc(section)}) sets the log type to "
                f"{esc(rules.CASE_TYPES[forced[0]][0])}"
                + (" and makes this a privacy-concern case" if forced[1] else "")
                + ", whatever type was chosen on the form.</p>"
            )
        name = "Privacy Case" if i["privacy_case"] else i["employee_name"]
        body = (
            f"<h1>{esc(name)} — {esc(i['incident_date'])}</h1>"
            + banner
            + severe
            + (
                self._log_view_warning(conn, [i])
                if i["recordable"] and not i["withdrawn"]
                else ""
            )
        )
        # Counted days are the log's K/L counts, from the one
        # shared rule every log/report surface reads: the 180 cap
        # applies to the combination, and a (G)/(J) case's stored
        # days never enter K/L. Capping each column alone here
        # showed 100 + 100 counted beside a log line of 100 + 80.
        counted_away, counted_restricted = rules.case_day_counts(
            i["outcome"], i["days_away"], i["restriction_days"]
        )

        def entered_note(entered: int, counted: int) -> str:
            if entered == counted:
                return ""
            return (
                f" (entered {entered}; counted as on the log, "
                "where counting stops at 180 combined)"
            )

        body += f"""
        <div class='card'>{reasons}
        <p class='small'>Rule set: United States — OSHA 29 CFR 1904
        (<a href='{rules.SUBPART_C}'>recording criteria</a>).</p>
        <table>
        <tr><th>Site</th><td>{esc(i["site_name"])}</td>
        <th>Job title</th><td>{esc(i["job_title"])}</td></tr>
        <tr><th>Time of incident</th>
        <td>{esc(i["incident_time"]) or "unknown (cannot be determined)"}</td>
        <th>Learned</th><td>{esc(i["learned_date"])}</td></tr>
        <tr><th>Location</th><td>{esc(i["location"])}</td>
        <th>Type</th><td>{esc(rules.CASE_TYPES.get(i["case_type"], ("",))[0])}</td></tr>
        <tr><th>Description</th><td colspan='3'>{esc(i["description"])}</td></tr>
        <tr><th>Days away (counted)</th><td>{counted_away}{
            entered_note(i["days_away"], counted_away)
        }</td>
        <th>Restriction days (counted)</th><td>{counted_restricted}{
            entered_note(i["restriction_days"], counted_restricted)
        }</td></tr>
        </table>
        <p>{
            f"<a href='/incidents/{i['id']}/301'>Printable 301 incident report</a> · "
            if i["recordable"] and not i["withdrawn"]
            else "No Form 301 — not a recordable case. · "
        }
        <a href='/incidents/{i["id"]}/edit'>Edit / re-walk decision</a> ·
        <a href='/actions/new?incident_id={i["id"]}'>Create corrective action</a></p>
        </div>"""
        if i["withdrawn"]:
            body += (
                f"<div class='warn'>Withdrawn: "
                f"{esc(i['withdraw_reason'])}. It is off the log and "
                "out of the rates.</div>"
                f"<form method='post' action='/incidents/{i['id']}/restore'>"
                "<button>Restore case</button></form>"
            )
        else:
            body += f"""
        <form method='post' action='/incidents/{i["id"]}/withdraw' class='card'>
        <label>Withdraw this case (entered in error) — reason</label>
        <input name='reason' required>
        <button>Withdraw case</button></form>"""
        # The cycle stays in history: restoring clears the standing
        # reason, never the record that the case was withdrawn and
        # why, so a restored case does not read as never withdrawn.
        events = conn.execute(
            "SELECT event, event_date, detail FROM audit_log WHERE "
            "entity='incident' AND entity_id=? AND "
            "event IN ('withdrawn','restored') ORDER BY id",
            (str(i["id"]),),
        ).fetchall()
        if events:
            body += (
                "<div class='card'><h2>Withdraw and restore history</h2>"
                + "".join(
                    f"<div>{esc(e['event'])} {esc(e['event_date'])}"
                    + (f": {esc(e['detail'])}" if e["detail"] else "")
                    + "</div>"
                    for e in events
                )
                + "</div>"
            )
        return self.html("Case", body)

    def incident_301(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        incident_id: str,
    ) -> Response:
        i = conn.execute(
            "SELECT i.*, s.name site_name FROM incidents i "
            "JOIN sites s ON s.id=i.site_id WHERE i.id=?",
            (incident_id,),
        ).fetchone()
        if i is None:
            return self.html("Not found", "<h1>Case not found</h1>", "404 Not Found")
        if not i["recordable"] or i["withdrawn"]:
            if i["withdrawn"]:
                why = (
                    "This case was withdrawn"
                    + (f": {esc(i['withdraw_reason'])}" if i["withdraw_reason"] else "")
                    + ". It is off the OSHA 300 Log."
                )
            elif not i["decided"]:
                why = (
                    "Classification is undecided. Walk the decision "
                    "questions first; a 301 is completed only for a "
                    "recordable case (1904.29)."
                )
            else:
                why = (
                    "This case is not recordable, so it does not go on "
                    "the OSHA 300 Log and no OSHA Form 301 is "
                    "completed for it (1904.29)."
                )
            reasons = "".join(
                f"<p>{esc(r)}</p>"
                for r in (i["decision_reasons"] or "").split("\n")
                if r
            )
            body = (
                f"<h1>No Form 301 for this case</h1>"
                f"<div class='warn'><b>{why}</b></div>{reasons}"
                f"<p><a href='/incidents/{i['id']}'>Back to the case</a>"
                f" · <a href='/incidents/{i['id']}/edit'>Edit / "
                "re-walk decision</a></p>"
            )
            return self.html("No Form 301", body)
        company = store.get_setting(conn, "company_name")
        rows = [
            ("Case number", i["case_number"]),
            ("Employee name", i["employee_name"]),
            ("Employee address", i["employee_address"]),
            ("Date of birth", i["date_of_birth"]),
            ("Date hired", i["hire_date"]),
            ("Sex", i["sex"]),
            ("Physician / health care professional", i["physician"]),
            ("Treatment facility", i["treatment_facility"]),
            ("Treated in emergency room", "Yes" if i["treated_in_er"] else "No"),
            ("Hospitalized overnight as in-patient", "Yes" if i["inpatient"] else "No"),
            ("Date of injury/illness", i["incident_date"]),
            ("Time employee began work", i["time_began_work"]),
            ("Time of incident", i["incident_time"] or "unknown"),
            ("What the employee was doing just before", i["nar_before"]),
            ("What happened", i["nar_what_happened"]),
            ("What the injury or illness was", i["nar_injury"] or i["description"]),
            (
                "Object/substance that directly harmed the employee",
                i["object_substance"],
            ),
            ("Date of death", i["date_of_death"]),
            ("Completed by", i["completed_by"]),
            ("Title", i["completed_title"]),
            ("Phone", i["completed_phone"]),
            ("Date completed", i["completed_date"]),
        ]
        privacy_note = ""
        if i["privacy_case"]:
            privacy_note = (
                "<div class='warn'><b>Privacy-concern case.</b> The "
                "employee's name is omitted from the OSHA 300 Log "
                '(entered as "Privacy Case") and kept on the separate '
                "confidential privacy case list (1904.29(b)(7)–(9)). "
                "This 301 is the incident report for the case; access to "
                "301 information is limited under 1904.35.</div>"
            )
        body = f"""
        <h1>OSHA Form 301 — Injury and Illness Incident Report</h1>
        {privacy_note}
        <p>{esc(company)} · {esc(i["site_name"])} ·
        <a href='{rules.OSHA_FORMS}'>OSHA recordkeeping forms</a> ·
        <a href='{rules.SUBPART_D}'>1904.29</a></p>
        <table>{
            "".join(f"<tr><th>{esc(k)}</th><td>{esc(v)}</td></tr>" for k, v in rows)
        }</table>
        <p class='noprint'><button onclick='window.print()'>Print</button></p>"""
        return self.html("Form 301", body)

    # -- month-end report -------------------------------------------------------
