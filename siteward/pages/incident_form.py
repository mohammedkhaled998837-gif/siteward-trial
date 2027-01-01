"""Incident form pages: the record/edit form and its entry points."""

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from .. import rules
from .common import Connection, Fields, Files, PageMixin, Response, esc


class IncidentFormMixin(PageMixin):
    if TYPE_CHECKING:
        # Provided by IncidentSaveMixin in the combined app class;
        # declared here so this module checks on its own. A runtime
        # stub would shadow the real method, so it is type-only.
        def _save_incident(
            self,
            conn: Connection,
            f: Fields,
            incident_id: int | None = None,
        ) -> tuple[int | None, list[str]]: ...

    def _incident_form(
        self, conn: Connection, values: Mapping[str, Any] | None = None
    ) -> str:
        v: Mapping[str, Any] = values or {}

        def val(k: str) -> str:
            return esc(v.get(k)) if v.get(k) is not None else ""

        def checked(k: str) -> str:
            return " checked" if v.get(k) else ""

        def radio(name: str, option: int) -> str:
            # A mistyped answer (new_case=yes) re-renders here after
            # the save refusal; compare as text so it stays unchecked
            # instead of crashing int() into a 500. Stored rows carry
            # ints, posted forms carry strings; both match "1"/"0".
            current = v.get(name) if v else None
            sel = " checked" if str(current) == str(option) else ""
            return f"<input type='radio' name='{name}' value='{option}'{sel}>"

        worker_options = []
        for w in conn.execute("SELECT * FROM workers ORDER BY full_name"):
            sel = (
                " selected"
                if v and v.get("worker_employee_id") == w["employee_id"]
                else ""
            )
            worker_options.append(
                f"<option value='{esc(w['employee_id'])}'{sel}>"
                f"{esc(w['employee_id'])} — {esc(w['full_name'])}</option>"
            )
        workers = "".join(worker_options)
        exception_options = ["<option value=''>— none / not applicable —</option>"]
        for k, label in rules.WORK_RELATED_EXCEPTIONS.items():
            sel = " selected" if v and v.get("work_related_exception") == k else ""
            exception_options.append(f"<option value='{k}'{sel}>{esc(label)}</option>")
        exceptions = "".join(exception_options)
        special_options = ["<option value=''>— none —</option>"]
        for k, (label, section) in rules.SPECIAL_CRITERIA.items():
            sel = " selected" if v and v.get("special_criterion") == k else ""
            special_options.append(
                f"<option value='{k}'{sel}>{esc(label)} ({section})</option>"
            )
        specials = "".join(special_options)
        type_options = ["<option value=''>— choose —</option>"]
        for k, (label, _code, _col) in rules.CASE_TYPES.items():
            sel = " selected" if v and v.get("case_type") == k else ""
            type_options.append(f"<option value='{k}'{sel}>{esc(label)}</option>")
        types = "".join(type_options)
        first_aid = "".join(f"<li>{esc(item)}</li>" for item in rules.FIRST_AID_LIST)
        site_options = self.site_options(
            conn, v.get("site_id") if v else "", choose=True
        )
        decision_title = "Recordability decision — United States, OSHA 29 CFR 1904"
        return f"""
        <div class='card'><h2>Who and what happened</h2>
        <label>Worker from roster (fills name/job/dates if left blank)</label>
        <select name='worker_employee_id'><option value=''>— type below —</option>
        {workers}</select>
        <label>Employee name</label><input name='employee_name' value='{
            val("employee_name")
        }'>
        <label>Job title</label><input name='job_title' value='{val("job_title")}'>
        <label>Site / establishment</label>
        <select name='site_id' required>{site_options}</select>
        <div class='grid'><div><label>Date of injury / onset</label>
        <input type='date' name='incident_date' required value='{
            val("incident_date")
        }'></div>
        <div><label>Time of incident (HH:MM, blank if unknown)</label>
        <input name='incident_time' value='{val("incident_time")}'></div>
        <div><label>Date you learned of it</label>
        <input type='date' name='learned_date' value='{
            val("learned_date")
        }'></div></div>
        <label>Where the event occurred</label>
        <input name='location' value='{val("location")}'>
        <label>Describe the injury or illness and body part</label>
        <textarea name='description' required>{val("description")}</textarea>
        <div class='grid'><div><label>Body part affected</label>
        <input name='body_part' value='{val("body_part")}'></div>
        <div><label>Object/substance that directly harmed the employee</label>
        <input name='object_substance' value='{val("object_substance")}'></div>
        <div><label>Injury / illness type</label>
        <select name='case_type' required>{types}</select></div></div>
        <label><input type='checkbox' name='privacy_case' value='1'{
            checked("privacy_case")
        }>
        Privacy concern case — enter "Privacy Case" on the log instead of the
        name (1904.29(b)(7)–(9))</label></div>

        <div class='card'><h2>{decision_title}</h2>
        <p class='small'>Sources: <a href='{rules.SUBPART_C}'>1904.4–1904.12</a>.</p>
        <label>1. Is it a new case? (1904.6)</label>
        <p>{radio("new_case", 1)} Yes — no earlier recorded case of the same type
        on the same body part, or fully recovered and a new event/exposure
        brought it back<br>
        {radio("new_case", 0)} No — recurrence of a recorded case, no new event</p>
        <label>2. Is it work-related? (1904.5)</label>
        <p>{radio("work_related", 1)} Yes — an event/exposure in the work
        environment caused, contributed to, or significantly aggravated it<br>
        {radio("work_related", 0)} No</p>
        <label>If not work-related, which exception applies?</label>
        <select name='work_related_exception'>{exceptions}</select>
        <label>3. General recording criteria (1904.7) — tick all that apply</label>
        <p><label><input type='checkbox' name='death' value='1'{checked("death")}>
        Death (1904.7(b)(2))</label>
        <label><input type='checkbox' name='medical_beyond_first_aid' value='1'{
            checked("medical_beyond_first_aid")
        }>
        Medical treatment beyond first aid (1904.7(b)(5))</label>
        <label><input type='checkbox' name='loss_of_consciousness' value='1'{
            checked("loss_of_consciousness")
        }>
        Loss of consciousness (1904.7(b)(6))</label>
        <label><input type='checkbox' name='significant_diagnosed' value='1'{
            checked("significant_diagnosed")
        }>
        Significant injury/illness diagnosed by a physician or other licensed
        health care professional (1904.7(b)(7))</label></p>
        <details><summary>First aid is only these treatments (1904.7(b)(5)(ii)) —
        anything else is medical treatment</summary><ul>{first_aid}</ul></details>
        <div class='grid'><div><label>Calendar days away from work
        (count from the day after the injury; 1904.7(b)(3))</label>
        <input type='number' name='days_away' min='0' value='{val("days_away")}'></div>
        <div><label><input type='checkbox' name='restricted' value='1'{
            checked("restricted")
        }>
        Restricted work or job transfer (1904.7(b)(4))</label>
        <label>Calendar days of restriction / transfer</label>
        <input type='number' name='restriction_days' min='0' value='{
            val("restriction_days")
        }'></div></div>
        <label>4. Special recording criterion (1904.8–1904.11)</label>
        <select name='special_criterion'>{specials}</select>
        <label><input type='checkbox' name='undecided' value='1'>
        Save facts only — classification undecided for now</label>
        <label><input type='checkbox' name='confirm_separate_case'
        value='1'> This matches an already-recorded case but is a
        genuinely separate case</label>
        <label>Why it is a separate case (required only then)</label>
        <input name='separate_case_reason'
        value='{val("separate_case_reason")}'></div>

        <div class='card'><h2>301 incident report details</h2>
        <div class='grid'><div><label>Date of birth</label>
        <input type='date' name='date_of_birth' value='{val("date_of_birth")}'></div>
        <div><label>Date hired</label>
        <input type='date' name='hire_date' value='{val("hire_date")}'></div>
        <div><label>Sex (M/F)</label><input name='sex' maxlength='1' value='{
            val("sex")
        }'></div></div>
        <label>Employee address</label>
        <input name='employee_address' value='{val("employee_address")}'>
        <div class='grid'><div><label>Physician / health care professional</label>
        <input name='physician' value='{val("physician")}'></div>
        <div><label>Treatment facility</label>
        <input name='treatment_facility' value='{val("treatment_facility")}'></div>
        <div><label>Time employee began work (HH:MM)</label>
        <input name='time_began_work' value='{val("time_began_work")}'></div></div>
        <p><label><input type='checkbox' name='treated_in_er' value='1'{
            checked("treated_in_er")
        }>
        Treated in emergency room</label>
        <label><input type='checkbox' name='inpatient' value='1'{checked("inpatient")}>
        Hospitalized overnight as an in-patient</label>
        <label><input type='checkbox' name='amputation' value='1'{
            checked("amputation")
        }>
        Amputation</label>
        <label><input type='checkbox' name='loss_of_eye' value='1'{
            checked("loss_of_eye")
        }>
        Loss of an eye</label></p>
        <p class='small'>Severe events are reported to OSHA separately from
        recording: a work-related fatality within 8 hours; in-patient
        hospitalization, amputation, or loss of an eye within 24 hours
        (1904.39).</p>
        <label>What was the employee doing just before the incident?</label>
        <textarea name='nar_before'>{val("nar_before")}</textarea>
        <label>What happened? How did the injury/illness occur?</label>
        <textarea name='nar_what_happened'>{val("nar_what_happened")}</textarea>
        <label>What was the injury or illness?</label>
        <textarea name='nar_injury'>{val("nar_injury")}</textarea>
        <label>Date of death (if applicable)</label>
        <input type='date' name='date_of_death' value='{val("date_of_death")}'>
        <div class='grid'><div><label>301 completed by</label>
        <input name='completed_by' value='{val("completed_by")}'></div>
        <div><label>Title</label>
        <input name='completed_title' value='{val("completed_title")}'></div>
        <div><label>Phone</label>
        <input name='completed_phone' value='{val("completed_phone")}'></div>
        <div><label>Date completed</label>
        <input type='date' name='completed_date' value='{
            val("completed_date")
        }'></div></div>
        </div>"""

    def incident_new(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        error = ""
        if method == "POST":
            incident_id, errors = self._save_incident(conn, f)
            if not errors:
                return self.redirect(f"/incidents/{incident_id}")
            error = self.errors_block(errors)
        body = (
            "<h1>Record an injury or illness</h1>"
            + error
            + "<form method='post'>"
            + self._incident_form(conn, f if method == "POST" else None)
            + "<button>Save and decide recordability</button></form>"
        )
        return self.html("Record injury", body)

    def incident_edit(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        incident_id: str,
    ) -> Response:
        incident = conn.execute(
            "SELECT * FROM incidents WHERE id=?", (incident_id,)
        ).fetchone()
        if incident is None:
            return self.html("Not found", "<h1>Case not found</h1>", "404 Not Found")
        error = ""
        if method == "POST" and incident["withdrawn"]:
            # A withdrawn case is restored before it is edited, so
            # the decision is never re-walked on a case counted
            # nowhere; the withdrawal reason stands named.
            error = self.errors_block(
                [
                    (
                        f"Case #{incident_id} is withdrawn "
                        f"({incident['withdraw_reason']}); restore it "
                        "before editing. Nothing was saved."
                    )
                ]
            )
        elif method == "POST":
            saved_id, errors = self._save_incident(conn, f, int(incident_id))
            if not errors:
                return self.redirect(f"/incidents/{saved_id}")
            error = self.errors_block(errors)
        body = (
            "<h1>Edit case — re-walk the decision</h1>"
            "<p class='small'>If facts change, update them here; the "
            "300 Log entry is created or updated from the new decision "
            "(the log is kept current during the 5-year retention "
            "period, 1904.33).</p>"
            + error
            + "<form method='post'>"
            + self._incident_form(conn, dict(incident))
            + "<button>Save and re-decide</button></form>"
        )
        return self.html("Edit case", body)
