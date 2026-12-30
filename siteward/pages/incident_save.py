"""Incident saving: validation and persistence for a case."""

from typing import TYPE_CHECKING

from .. import forms as formlib
from .. import rules, store
from .common import Connection, Fields
from .control_chars import first_control_char
from .incident_ended import ended_company_case_error
from .incident_persist import IncidentPersistMixin
from .incident_validate import IncidentValidateMixin


class IncidentSaveMixin(IncidentValidateMixin, IncidentPersistMixin):
    if TYPE_CHECKING:
        # Provided by the corrections/inspections mixins in the
        # combined app class; declared here so this module checks on
        # its own. Runtime stubs would shadow the real methods, so
        # these are type-only.
        @staticmethod
        def _too_long(label: str, value: str, limit: int) -> str | None: ...

        def _too_far_future(
            self, label: str, value: str | None, days: int | None, tail: str
        ) -> str | None: ...

    def _save_incident(
        self, conn: Connection, f: Fields, incident_id: int | None = None
    ) -> tuple[int | None, list[str]]:
        errors: list[str] = []
        flags = self._incident_flags(f, errors)
        worker = self._incident_worker(conn, f, errors)

        def pick(field: str, worker_field: str | None = None) -> str:
            value = f.get(field, "").strip()
            if not value and worker is not None and worker_field:
                picked: str = worker[worker_field] or ""
                return picked
            return value

        def pick_raw(field: str, worker_field: str | None = None) -> str:
            # The control-character guard reads the value as typed:
            # strip removes VT/FF/NEL, so guarding the stripped
            # value would silently clean a trailing one instead of
            # refusing it by name. Nothing typed (or only ordinary
            # whitespace) keeps the roster-picked fallback.
            typed = f.get(field, "")
            if typed.strip() or first_control_char(typed, "") is not None:
                return typed
            return pick(field, worker_field)

        name = pick("employee_name", "full_name")
        if not name:
            errors.append("Employee name is required (choose a worker or type it).")
        if not f.get("site_id"):
            errors.append("Choose a site.")
        if not f.get("incident_date"):
            errors.append("Date of injury/onset is required.")
        if not f.get("description", "").strip():
            errors.append("Describe the injury or illness.")
        ended_error = ended_company_case_error(
            conn,
            worker,
            name,
            f.get("incident_date", ""),
            self.valid_date(f.get("incident_date", "")),
        )
        if ended_error:
            errors.append(ended_error)
        # Same caps as the inspection/action forms: short fields
        # 300, narrative 10000, refused by name with the real
        # length, all at once.
        for label, value, raw, limit in (
            ("Employee name", name, pick_raw("employee_name", "full_name"), 300),
            (
                "Job title",
                pick("job_title", "job_title"),
                pick_raw("job_title", "job_title"),
                300,
            ),
            (
                "Where the event occurred",
                f.get("location", "").strip(),
                f.get("location", ""),
                300,
            ),
            (
                "Description",
                f.get("description", "").strip(),
                f.get("description", ""),
                10000,
            ),
            ("Body part", f.get("body_part", "").strip(), f.get("body_part", ""), 300),
            (
                "Object/substance",
                f.get("object_substance", "").strip(),
                f.get("object_substance", ""),
                300,
            ),
            (
                "Employee address",
                pick("employee_address", "address"),
                pick_raw("employee_address", "address"),
                300,
            ),
            ("Physician", f.get("physician", "").strip(), f.get("physician", ""), 300),
            (
                "Treatment facility",
                f.get("treatment_facility", "").strip(),
                f.get("treatment_facility", ""),
                300,
            ),
            (
                "What the employee was doing",
                f.get("nar_before", "").strip(),
                f.get("nar_before", ""),
                10000,
            ),
            (
                "What happened",
                f.get("nar_what_happened", "").strip(),
                f.get("nar_what_happened", ""),
                10000,
            ),
            (
                "Injury or illness narrative",
                f.get("nar_injury", "").strip(),
                f.get("nar_injury", ""),
                10000,
            ),
            (
                "301 completed by",
                f.get("completed_by", "").strip(),
                f.get("completed_by", ""),
                300,
            ),
            (
                "Completed-by title",
                f.get("completed_title", "").strip(),
                f.get("completed_title", ""),
                300,
            ),
            (
                "Completed-by phone",
                f.get("completed_phone", "").strip(),
                f.get("completed_phone", ""),
                300,
            ),
            (
                "Separate-case reason",
                f.get("separate_case_reason", "").strip(),
                f.get("separate_case_reason", ""),
                10000,
            ),
        ):
            problem = self._too_long(label, value, limit)
            if problem:
                errors.append(problem)
            # Control characters (a pasted binary column shift:
            # NUL, BEL, ESC, DEL) are refused by name like the
            # length limits; they would freeze into the 300/301
            # record. Tab is ordinary whitespace, and newline/CR
            # are ordinary in the long-text fields entered over
            # several lines.
            allowed = "\t\r\n" if limit > 300 else "\t"
            char = first_control_char(raw, allowed)
            if char is not None:
                errors.append(
                    f"{label} contains the control character "
                    f"U+{ord(char):04X} — re-enter it without "
                    "control characters. Nothing was saved."
                )
        if not store.get_setting(conn, "rule_set"):
            errors.append(
                "Choose the country / recordkeeping regime in "
                "Settings before recording a case."
            )
        if f.get("site_id"):
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (f["site_id"],)
            ).fetchone()
            if site is None:
                errors.append(
                    f"Site {f['site_id']} was not found — choose an "
                    "existing site. Nothing was saved."
                )
            elif f.get("incident_date"):
                opened = site["opened_date"] or ""
                if opened and f["incident_date"] < opened:
                    errors.append(
                        f"{site['name']} opened {opened}; a case "
                        f"dated {f['incident_date']}, before opening, "
                        "is refused."
                    )
                elif not incident_id and store.site_is_closed(site, f["incident_date"]):
                    errors.append(
                        f"{site['name']} is closed "
                        f"({site['closed_date']}); a new case dated "
                        "after closure is refused. Cases that "
                        "occurred before closure can still be "
                        "recorded and corrected."
                    )
        undecided = flags["undecided"]
        if not undecided:
            if f.get("new_case") not in ("0", "1"):
                errors.append("Answer question 1: is it a new case?")
            if f.get("work_related") not in ("0", "1"):
                errors.append("Answer question 2: is it work-related?")

        def nonneg(field: str, label: str) -> int:
            raw = f.get(field, "").strip()
            if not raw:
                errors.append(
                    f"{label} is required — enter 0 if there were none; "
                    "the program does not fill it in."
                )
                return 0
            # The one canonical whole-number guard, as for site,
            # settings and times: int() alone accepts "1_0" and
            # "+3", spellings every other count refuses by name.
            # Arabic-Indic digits are read and stored canonically.
            canonical = formlib.canonical_whole_number(raw)
            if canonical is None:
                errors.append(
                    f"{label} '{raw}' must be a plain whole number "
                    "(digits only, 0 if there were none); "
                    "nothing was saved."
                )
                return 0
            digits = canonical.lstrip("0") or "0"
            if len(digits) > 18:
                errors.append(
                    f"{label} is refused: counting may stop at 180 "
                    "calendar days, so enter the real count "
                    "(at most 3650). Nothing was saved."
                )
                return 0
            return int(digits)

        days_away = nonneg("days_away", "Days away")
        restriction_days = nonneg("restriction_days", "Restriction days")
        # Chronology: every dated fact must cohere with the incident
        # date, or the 300/301/ITA dates contradict each other.
        # Counting may stop at 180 days (1904.7), so a day count
        # above ten years can only be a typing error.
        for label, number in (
            ("Days away", days_away),
            ("Restriction days", restriction_days),
        ):
            if number > 3650:
                errors.append(
                    f"{label} {number} is refused: counting may stop "
                    "at 180 calendar days, so enter the real count "
                    "(at most 3650). Nothing was saved."
                )
        incident_date = f.get("incident_date", "").strip()
        incident_ok = bool(incident_date) and self.valid_date(incident_date)
        if incident_date and not incident_ok:
            errors.append(f"Incident date '{incident_date}' is not a valid date.")

        def dated(label: str, value: str, relation: str) -> None:
            if not value:
                return
            if not self.valid_date(value):
                errors.append(f"{label} '{value}' is not a valid date.")
            elif incident_ok and relation == "after" and value < incident_date:
                errors.append(
                    f"{label} {value} is before the incident date "
                    f"{incident_date}; nothing was saved. Correct "
                    "the date that is wrong."
                )
            elif incident_ok and relation == "before" and value > incident_date:
                errors.append(
                    f"{label} {value} is after the incident date "
                    f"{incident_date}; nothing was saved. Correct "
                    "the date that is wrong."
                )

        dated("Date learned", f.get("learned_date", "").strip(), "after")
        dated("Date completed", f.get("completed_date", "").strip(), "after")
        dated("Hire date", pick("hire_date", "hire_date"), "before")
        dob = pick("date_of_birth", "date_of_birth")
        dated("Date of birth", dob, "before")
        if dob and incident_ok and self.valid_date(dob) and dob == incident_date:
            errors.append(
                f"Date of birth {dob} is the incident date itself; "
                "nothing was saved. Correct the date that is wrong."
            )
        death_date = f.get("date_of_death", "").strip()
        if flags["death"] and not death_date:
            errors.append(
                "Death is marked but no date of death is entered; "
                "enter the date of death. Nothing was saved."
            )
        if death_date and not flags["death"]:
            errors.append(
                f"Date of death {death_date} is entered but death "
                "is not marked; mark death or clear the date. "
                "Nothing was saved."
            )
        dated("Date of death", death_date, "after")
        # A case is a recorded fact, not a plan: an incident,
        # learned, death or 301-completed date past the
        # future-date horizon the user chose in Settings (if any)
        # is refused, every such date named at once.
        for field, value, tail in (
            (
                "incident_date",
                incident_date,
                "this injury or illness cannot already have happened",
            ),
            (
                "learned_date",
                f.get("learned_date", "").strip(),
                "you cannot already have learned of it",
            ),
            ("date_of_death", death_date, "this death cannot already have happened"),
            (
                "completed_date",
                f.get("completed_date", "").strip(),
                "this 301 cannot already be completed",
            ),
        ):
            problem = self._too_far_future(
                field, value, store.future_horizon_days(conn), tail
            )
            if problem:
                errors.append(problem)
        # One whole-number guard per part: a superscript digit
        # passes isdigit() but int() raises on it, and Arabic-Indic
        # digits are stored in the canonical HH:MM spelling, never
        # verbatim.
        times: dict[str, str] = {}
        for field, label in (
            ("incident_time", "Time of incident"),
            ("time_began_work", "Time work began"),
        ):
            raw = f.get(field, "").strip()
            times[field] = ""
            if not raw:
                continue
            parts = raw.split(":")
            canonical = [formlib.canonical_whole_number(part) for part in parts]
            ok = (
                len(parts) == 2
                and all(c is not None for c in canonical)
                and len(parts[1]) == 2
                and len((canonical[0] or "").lstrip("0") or "0") <= 2
                and 0 <= int(canonical[0] or "0") <= 23
                and 0 <= int(canonical[1] or "0") <= 59
            )
            if not ok:
                errors.append(
                    f"{label} '{raw}' is not a time of day "
                    "(HH:MM, 00:00-23:59); nothing was saved."
                )
            else:
                times[field] = (
                    f"{int(canonical[0] or '0'):02d}:{int(canonical[1] or '0'):02d}"
                )
        restricted = flags["restricted"] or restriction_days > 0
        # Closed choice lists, read as typed: a value the form
        # never offered (banana, EATING, a VT-padded eating) used
        # to be stored verbatim and ignored by the decision, so
        # the case froze a bogus choice with no effect; the
        # injury/illness type was refused without naming what was
        # typed. Empty is none (required for the type); anything
        # else not offered is refused by name.
        for field, label, offered in (
            ("case_type", "Injury/illness type", rules.CASE_TYPES),
            (
                "work_related_exception",
                "Work-related exception",
                rules.WORK_RELATED_EXCEPTIONS,
            ),
            (
                "special_criterion",
                "Special recording criterion",
                rules.SPECIAL_CRITERIA,
            ),
        ):
            typed = f.get(field, "")
            if field == "case_type" and not typed:
                errors.append("Choose a valid injury/illness type.")
            elif typed and typed not in offered:
                bad = first_control_char(typed)
                shown = f"U+{ord(bad):04X}" if bad else f"'{typed}'"
                tail = (
                    "choose from the list. Nothing was saved."
                    if field == "case_type"
                    else "choose from the list or leave it empty. Nothing was saved."
                )
                errors.append(
                    f"{label} {shown} is not one of the choices offered; {tail}"
                )
        if errors:
            return None, errors
        return self._persist_incident(
            conn,
            f,
            incident_id,
            worker,
            name,
            pick,
            flags,
            times,
            days_away,
            restricted,
            restriction_days,
            undecided,
        )
