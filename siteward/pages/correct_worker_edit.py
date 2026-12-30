"""Worker record correction page."""

import unicodedata
from collections.abc import Callable
from typing import TYPE_CHECKING, cast
from urllib.parse import quote, unquote

from .. import importing, store
from ..importing import canonical_id as _canonical_id
from .common import (
    Connection,
    Fields,
    Files,
    PageMixin,
    Response,
    Row,
    esc,
    field_changes,
)

canonical_id = cast(Callable[[str | None], str], _canonical_id)


class CorrectWorkerEditMixin(PageMixin):
    if TYPE_CHECKING:

        @staticmethod
        def _too_long(label: str, value: str, limit: int) -> str | None: ...

        def _too_far_future(
            self, label: str, value: str | None, days: int | None, tail: str
        ) -> str | None: ...

    def _worker_by_url_id(self, conn: Connection, raw_id: str) -> Row | None:
        """Worker named by a /workers/<id> URL segment, or None.

        The screen links ids URL-quoted, so a slash id arrives either
        still quoted (%2F) or unquoted by the WSGI server (a literal
        slash). Exact match first, so an id that literally contains
        '%2F' is never decoded into a different worker.
        """
        worker: Row | None = conn.execute(
            "SELECT * FROM workers WHERE employee_id=?", (raw_id,)
        ).fetchone()
        if worker is None and unquote(raw_id) != raw_id:
            worker = conn.execute(
                "SELECT * FROM workers WHERE employee_id=?", (unquote(raw_id),)
            ).fetchone()
        return worker

    def worker_edit(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        employee_id: str,
    ) -> Response:
        worker = self._worker_by_url_id(conn, employee_id)
        if worker is not None:
            employee_id = worker["employee_id"]
        if worker is None:
            return self.html("Not found", "<h1>Worker not found</h1>", "404 Not Found")
        error = ""
        if method == "POST":
            new_id = importing.canonical_id(f.get("employee_id", "").strip())
            errors: list[str] = []
            if not f.get("full_name", "").strip():
                errors.append("Full name is required.")
            for label, value, raw, limit, allowed in (
                ("Employee ID", new_id, f.get("employee_id", ""), 300, "\t"),
                (
                    "Full name",
                    f.get("full_name", "").strip(),
                    f.get("full_name", ""),
                    300,
                    "\t",
                ),
                (
                    "Job title",
                    f.get("job_title", "").strip(),
                    f.get("job_title", ""),
                    300,
                    "\t",
                ),
                (
                    "Address",
                    f.get("address", "").strip(),
                    f.get("address", ""),
                    1000,
                    "\t\r\n",
                ),
            ):
                problem = self._too_long(label, value, limit)
                if problem:
                    errors.append(problem)
                # A control character (NUL, BEL, ESC, DEL, ...) is
                # a pasted binary column shift, not text; refused
                # by name like the length limit and like roster
                # import refuses it in these same fields. Tab is
                # ordinary whitespace, and newline/CR are ordinary
                # in an address entered over several lines. The
                # raw typed value is checked: stripping and ID
                # canonicalisation would otherwise compress a
                # whitespace control character (FF, VT, NEL) to a
                # space and save it silently instead of refusing.
                bad = next(
                    (
                        ch
                        for ch in raw
                        if ch not in allowed and unicodedata.category(ch) == "Cc"
                    ),
                    None,
                )
                if bad is not None:
                    errors.append(
                        f"{label} contains the control character "
                        f"U+{ord(bad):04X} — re-enter it without "
                        "control characters. Nothing was saved."
                    )
            if not f.get("site_id"):
                errors.append("Choose a site — a cleared site is not filled back in.")
            else:
                target = conn.execute(
                    "SELECT * FROM sites WHERE id=?", (f["site_id"],)
                ).fetchone()
                if target is None:
                    errors.append(
                        f"Site #{f['site_id']} does not exist — choose "
                        "an existing site from the list. Nothing was "
                        "saved."
                    )
                elif target["closed_date"] and target["id"] != worker["site_id"]:
                    # Moving a worker onto a closed establishment
                    # is a new assignment there, refused by name
                    # like a roster row for it; correcting a worker
                    # who already sits there without moving them
                    # is not.
                    errors.append(
                        f"{target['name']} is closed "
                        f"({target['closed_date']}); a worker cannot "
                        "be moved onto a closed establishment — "
                        "reopen the site first if that closure was "
                        "wrong. Nothing was saved."
                    )
            hire = f.get("hire_date", "").strip()
            dob = f.get("date_of_birth", "").strip()
            for label, value in (("hire_date", hire), ("date_of_birth", dob)):
                if value and not self.valid_date(value):
                    errors.append(
                        f"{label} '{value}' is not a valid date. Nothing was saved."
                    )
            problem = self._too_far_future(
                "hire_date",
                hire,
                store.future_horizon_days(conn),
                "this worker cannot already be hired",
            )
            if problem:
                errors.append(problem)
            if self.valid_date(dob) and dob > self.today_fn().isoformat():
                errors.append(
                    f"date_of_birth {dob} is in the future. Nothing was saved."
                )
            if self.valid_date(dob) and self.valid_date(hire) and dob >= hire:
                errors.append(
                    f"date_of_birth {dob} is not before hire_date "
                    f"{hire}. Nothing was saved."
                )
            # The three choices are read as typed: stripping first
            # would trim a whitespace control character (VT/FF/NEL)
            # around "M"/"yes"/"employee" and save a choice that
            # was never typed cleanly.
            for field in ("sex", "day_to_day_supervised", "employment_type"):
                bad = next(
                    (
                        ch
                        for ch in f.get(field, "")
                        if ch != "\t" and unicodedata.category(ch) == "Cc"
                    ),
                    None,
                )
                if bad is not None:
                    errors.append(
                        f"{field} contains the control character "
                        f"U+{ord(bad):04X} — choose it again without "
                        "control characters. Nothing was saved."
                    )
            sex = f.get("sex", "").strip().upper()
            if sex not in ("", "M", "F"):
                errors.append(
                    f"sex '{f.get('sex', '').strip()}' must be M or "
                    "F, or blank. Nothing was saved."
                )
            supervised = f.get("day_to_day_supervised", "").strip().lower()
            if supervised not in ("", "yes", "no"):
                errors.append(
                    f"day_to_day_supervised "
                    f"'{f.get('day_to_day_supervised', '').strip()}' "
                    "must be yes or no, or blank. Nothing was saved."
                )
            employment_type = f.get("employment_type", "").strip()
            if employment_type.lower() not in importing.EMPLOYMENT_TYPES:
                # Same enum as roster import: a company name (or a blank)
                # here would drop the worker from both groups, so refuse
                # by name and save nothing from this form.
                errors.append(
                    f"employment_type '{employment_type}' is not one of: "
                    + ", ".join(sorted(importing.EMPLOYMENT_TYPES))
                    + " — choose one; nothing was saved."
                    if employment_type
                    else "employment_type is required — choose one of: "
                    + ", ".join(sorted(importing.EMPLOYMENT_TYPES))
                    + "; nothing was saved."
                )
            if not new_id:
                errors.append("Employee ID is required.")
            elif new_id != employee_id and any(
                importing.identity_key(w["employee_id"])
                == importing.identity_key(new_id)
                for w in conn.execute(
                    "SELECT employee_id FROM workers WHERE employee_id<>?",
                    (employee_id,),
                )
            ):
                errors.append(
                    f"Employee ID '{new_id}' already belongs to another "
                    "worker; nothing was saved."
                )
            employment_type = employment_type.lower()
            # Absent company field (older forms) keeps the recorded
            # assignment; a present blank clears it, on purpose.
            if "company_id" in f:
                raw_company = f.get("company_id", "").strip()
                # ASCII digits only: a superscript digit passes
                # isdigit() but int() raises on it (a 500).
                company_id = (
                    int(raw_company)
                    if raw_company.isascii()
                    and raw_company.isdigit()
                    and len(raw_company) <= 18
                    else None
                )
                if raw_company and company_id is None:
                    errors.append(
                        "Choose a company from the list, or no company assigned."
                    )
            else:
                company_id = worker["company_id"]
            company = None
            if company_id is not None:
                company = conn.execute(
                    "SELECT * FROM companies WHERE id=?", (company_id,)
                ).fetchone()
                if company is None:
                    errors.append(
                        "That company no longer exists; choose another or none."
                    )
                else:
                    want = "own" if employment_type == "employee" else "subcontractor"
                    if (
                        employment_type in importing.EMPLOYMENT_TYPES
                        and company["kind"] != want
                    ):
                        errors.append(
                            f"'{company['name']}' is a {company['kind']} "
                            f"company but employment_type is "
                            f"'{employment_type}' — an employee belongs "
                            "to your own company and a subcontractor "
                            "worker to a subcontractor company."
                        )
                    if company["ended_date"] and company_id != worker["company_id"]:
                        errors.append(
                            f"'{company['name']}' ended "
                            f"{company['ended_date']}; reopen its "
                            "engagement on the Companies screen before "
                            "assigning another worker to it."
                        )
            new_name = f.get("full_name", "").strip()
            if new_name and store.name_key(new_name) != store.name_key(
                worker["full_name"]
            ):
                # A live case recorded under the old name with no
                # employee ID blocks deleting this worker; renaming
                # first would orphan it.
                orphaned = store.live_name_only_cases(conn, worker["full_name"])
                if orphaned:
                    errors.append(
                        f"Renaming {worker['full_name']} to "
                        f"{new_name} would orphan {len(orphaned)} "
                        "live injury case(s) recorded under the "
                        f"name {worker['full_name']} with no "
                        "employee ID — the case would keep counting "
                        "while naming nobody. Link the case(s) to "
                        "this worker on the case edit screen, or "
                        "withdraw them with a reason, first. "
                        "Nothing was saved."
                    )
            if hire and self.valid_date(hire):
                earlier = store.worker_records_before(
                    conn, employee_id, worker["full_name"], hire
                )
                if earlier:
                    errors.append(
                        f"hire_date {hire} is after {len(earlier)} "
                        f"existing record(s) for "
                        f"{worker['full_name']} dated before hire "
                        f"(earliest: {earlier[0][0]} "
                        f"{earlier[0][1]}); a worker cannot be "
                        "hired after their own hours or injury "
                        "case. Nothing was saved."
                    )
            if errors:
                error = self.errors_block(errors)
            else:
                new_values: dict[str, str | int | None] = {
                    "employee_id": new_id,
                    "full_name": f["full_name"].strip(),
                    "job_title": f.get("job_title", "").strip(),
                    "site_id": int(f["site_id"]),
                    "hire_date": f.get("hire_date", "").strip(),
                    "employment_type": employment_type,
                    "date_of_birth": f.get("date_of_birth", "").strip(),
                    "sex": f.get("sex", "").strip().upper(),
                    "address": f.get("address", "").strip(),
                    "day_to_day_supervised": supervised,
                    "company_id": company_id,
                }
                conn.execute(
                    "UPDATE workers SET employee_id=?, full_name=?, "
                    "job_title=?, site_id=?, hire_date=?, "
                    "employment_type=?, date_of_birth=?, sex=?, "
                    "address=?, day_to_day_supervised=?, company_id=? "
                    "WHERE employee_id=?",
                    (*new_values.values(), employee_id),
                )
                if new_id != employee_id:
                    # Hours and cases follow the corrected ID; import
                    # batch reversal records name it too, so a later
                    # reversal still finds this worker.
                    conn.execute(
                        "UPDATE hours_entries SET employee_id=? WHERE employee_id=?",
                        (new_id, employee_id),
                    )
                    conn.execute(
                        "UPDATE incidents SET worker_employee_id=? "
                        "WHERE worker_employee_id=?",
                        (new_id, employee_id),
                    )
                    # Training records and permit worker lists name
                    # the employee ID as text; they follow too, or
                    # the corrected worker loses their training and
                    # the permit names a worker who no longer exists.
                    for rec in conn.execute(
                        "SELECT id, worker_id FROM training_records"
                    ).fetchall():
                        if importing.identity_key(
                            rec["worker_id"]
                        ) == importing.identity_key(employee_id):
                            conn.execute(
                                "UPDATE training_records SET worker_id=? WHERE id=?",
                                (new_id, rec["id"]),
                            )
                    for permit in conn.execute(
                        "SELECT id, workers FROM permits"
                    ).fetchall():
                        names = [
                            n.strip() for n in (permit["workers"] or "").split(";")
                        ]
                        if any(
                            importing.identity_key(n)
                            == importing.identity_key(employee_id)
                            for n in names
                            if n
                        ):
                            conn.execute(
                                "UPDATE permits SET workers=? WHERE id=?",
                                (
                                    "; ".join(
                                        new_id
                                        if n
                                        and importing.identity_key(n)
                                        == importing.identity_key(employee_id)
                                        else n
                                        for n in names
                                        if n
                                    ),
                                    permit["id"],
                                ),
                            )
                    # PPE issues, toolbox attendance and equipment
                    # assignments name the employee ID as text too;
                    # they follow the corrected ID like training.
                    for table in (
                        "ppe_issues",
                        "toolbox_attendance",
                        "equipment_assignments",
                    ):
                        for rec in conn.execute(
                            f"SELECT id, employee_id FROM {table}"
                        ).fetchall():
                            if importing.identity_key(
                                rec["employee_id"]
                            ) == importing.identity_key(employee_id):
                                conn.execute(
                                    f"UPDATE {table} SET employee_id=? WHERE id=?",
                                    (new_id, rec["id"]),
                                )
                    for batch in conn.execute(
                        "SELECT id, reversal FROM applied_files WHERE reversal LIKE ?",
                        (f'%"{employee_id}"%',),
                    ).fetchall():
                        conn.execute(
                            "UPDATE applied_files SET reversal=? WHERE id=?",
                            (
                                batch["reversal"].replace(
                                    f'"{employee_id}"', f'"{new_id}"'
                                ),
                                batch["id"],
                            ),
                        )
                changes = field_changes(
                    dict(worker),
                    {k: v for k, v in new_values.items() if k != "company_id"},
                )
                if worker["company_id"] != company_id:

                    def company_name(cid: int | None) -> str:
                        if cid is None:
                            return "(no company assigned)"
                        row: Row | None = conn.execute(
                            "SELECT name FROM companies WHERE id=?", (cid,)
                        ).fetchone()
                        return str(row["name"]) if row else str(cid)

                    changes.append(
                        f"company {company_name(worker['company_id'])} "
                        f"-> {company_name(company_id)}"
                    )
                store.audit(
                    conn,
                    "worker",
                    new_id,
                    "edited",
                    "; ".join(changes) or "no field changed",
                )
                return self.redirect("/workers")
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
