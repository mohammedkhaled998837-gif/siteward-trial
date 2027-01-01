"""Worker edit form render, split move-only."""

from urllib.parse import quote

from .. import importing
from .common import Connection, PageMixin, Response, Row, esc


class CorrectWorkerFormMixin(PageMixin):
    def _worker_edit_form(
        self, conn: Connection, worker: Row, employee_id: str, error: str
    ) -> Response:
        w = dict(worker)
        current_type = (w["employment_type"] or "").strip()
        employment_options = "".join(
            f"<option value='{t}'"
            f"{' selected' if current_type.lower() == t else ''}>{t}</option>"
            for t in sorted(importing.EMPLOYMENT_TYPES)
        )
        if current_type.lower() not in importing.EMPLOYMENT_TYPES:
            # A value stored before this check stays visible and selected,
            # so saving without choosing a real type is refused by name
            # instead of silently keeping or guessing one.
            employment_options = (
                f"<option value='{esc(current_type)}' selected>"
                f"{esc(current_type) or '(blank)'} — not a valid "
                "employment_type, choose one</option>" + employment_options
            )
        body = (
            f"<h1>Edit worker {esc(employee_id)}</h1>"
            + error
            + f"""
        <form method='post' class='card'>
        <label>Employee ID (correcting it moves this worker's hours rows
        and injury cases to the new ID)</label>
        <input name='employee_id' required value='{esc(employee_id)}'>
        <label>Full name</label>
        <input name='full_name' required value='{esc(w["full_name"])}'>
        <label>Job title</label>
        <input name='job_title' value='{esc(w["job_title"])}'>
        <label>Site</label>
        <select name='site_id'>{self.site_options(conn, w["site_id"])}</select>
        <label>Hire date</label>
        <input type='date' name='hire_date' value='{esc(w["hire_date"])}'>
        <label>Employment type</label>
        <select name='employment_type'>{employment_options}</select>
        <label>Company (payroll company; correcting it moves this
        worker's hours and cases between company rows, main total
        unchanged)</label>
        <select name='company_id'>
        {self.company_options(conn, w["company_id"])}</select>
        <label>Date of birth</label>
        <input type='date' name='date_of_birth' value='{esc(w["date_of_birth"])}'>
        <label>Sex (M/F)</label><input name='sex' maxlength='1' value='{esc(w["sex"])}'>
        <label>Address</label><input name='address' value='{esc(w["address"])}'>
        <label>Day-to-day supervised (yes/no)</label>
        <input name='day_to_day_supervised' value='{esc(w["day_to_day_supervised"])}'>
        <button>Save worker</button></form>
        <form method='post' class='card'
        action='/workers/{quote(employee_id, safe="")}/delete'>
        <p>Delete this worker record. This cannot be undone from the
        screen: their imported hours rows are also removed, and rates
        lose those hours. A worker with injury cases (including a
        case recorded under their name with no employee ID),
        training records, or named on a permit, cannot be deleted — a case
        would keep counting in the injury rate while its hours left
        the denominator, and the case, training and permit history
        would be left naming a worker who no longer exists, for a
        later re-import of the same ID to inherit. To fix a wrong
        employee ID, correct it above instead — that keeps the hours,
        cases, training and permit lists.</p>
        <button>Delete worker</button></form>"""
        )
        return self.html("Edit worker", body)
