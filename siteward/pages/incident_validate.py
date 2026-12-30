"""Incident tick-box parsing and roster worker lookup for a case save."""

from .common import Connection, Fields, Row
from .incident_duplicate import identity_key as _identity_key


class IncidentValidateMixin:
    def _incident_flags(self, f: Fields, errors: list[str]) -> dict[str, bool]:
        # Tick-boxes send value 1 when ticked and are absent when
        # not; any other typed value (death=0, privacy_case=no)
        # must not be read as ticked and record the opposite of
        # what was typed. Refuse it by name, saving nothing.
        flags: dict[str, bool] = {}
        for field, label in (
            ("privacy_case", "Privacy concern case"),
            ("death", "Death"),
            ("medical_beyond_first_aid", "Medical treatment beyond first aid"),
            ("loss_of_consciousness", "Loss of consciousness"),
            ("significant_diagnosed", "Significant diagnosed injury/illness"),
            ("restricted", "Restricted work or job transfer"),
            ("undecided", "Classification undecided"),
            ("confirm_separate_case", "Confirm separate case"),
            ("treated_in_er", "Treated in emergency room"),
            ("inpatient", "Hospitalized overnight as an in-patient"),
            ("amputation", "Amputation"),
            ("loss_of_eye", "Loss of an eye"),
        ):
            typed = f.get(field, "")
            if typed not in ("", "1"):
                errors.append(
                    f"{label} '{typed}' is not a tick-box value; "
                    "tick the box or leave it unticked. "
                    "Nothing was saved."
                )
            flags[field] = typed == "1"
        return flags

    def _incident_worker(
        self, conn: Connection, f: Fields, errors: list[str]
    ) -> Row | None:
        worker: Row | None = None
        if f.get("worker_employee_id"):
            worker = conn.execute(
                "SELECT * FROM workers WHERE employee_id=?", (f["worker_employee_id"],)
            ).fetchone()
            if worker is None:
                # A case/zero-width/NFD variant is the same worker,
                # never a ghost; a truly unknown id is refused by
                # name instead of stored as a dead link.
                key = _identity_key(f["worker_employee_id"])
                matches = [
                    w
                    for w in conn.execute("SELECT * FROM workers")
                    if _identity_key(w["employee_id"]) == key
                ]
                if len(matches) == 1:
                    worker = matches[0]
                elif len(matches) > 1:
                    errors.append(
                        f"Worker '{f['worker_employee_id']}' matches "
                        f"{len(matches)} roster rows that differ only "
                        "by case or invisible characters; merge them "
                        "on the Workers screen first. Nothing was "
                        "saved."
                    )
                else:
                    errors.append(
                        f"Worker '{f['worker_employee_id']}' does not "
                        "exist on the roster; choose a worker from "
                        "the list, or clear the choice and type the "
                        "name. Nothing was saved."
                    )
        return worker
