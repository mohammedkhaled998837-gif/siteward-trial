"""Incident persistence: decision, duplicate guard and the row write."""

from collections.abc import Callable, Mapping
from typing import Any, cast

from .. import rules, store
from .common import Connection, Fields, Row, field_changes
from .incident_duplicate import IncidentDuplicateMixin


class IncidentPersistMixin(IncidentDuplicateMixin):
    def _persist_incident(
        self,
        conn: Connection,
        f: Fields,
        incident_id: int | None,
        worker: Row | None,
        name: str,
        pick: Callable[[str, str | None], str],
        flags: dict[str, bool],
        times: dict[str, str],
        days_away: int,
        restricted: bool,
        restriction_days: int,
        undecided: bool,
    ) -> tuple[int | None, list[str]]:
        values: dict[str, str | int | None] = {
            "worker_employee_id": worker["employee_id"] if worker is not None else "",
            "employee_name": name,
            "job_title": pick("job_title", "job_title"),
            "site_id": int(f["site_id"]),
            "incident_date": f["incident_date"],
            "incident_time": times["incident_time"],
            "learned_date": f.get("learned_date", "").strip(),
            "location": f.get("location", "").strip(),
            "description": f["description"].strip(),
            "body_part": f.get("body_part", "").strip(),
            "object_substance": f.get("object_substance", "").strip(),
            "case_type": f.get("case_type", "injury"),
            "privacy_case": 1 if flags["privacy_case"] else 0,
            "date_of_birth": pick("date_of_birth", "date_of_birth"),
            "hire_date": pick("hire_date", "hire_date"),
            "sex": pick("sex", "sex").upper(),
            "employee_address": pick("employee_address", "address"),
            "physician": f.get("physician", "").strip(),
            "treatment_facility": f.get("treatment_facility", "").strip(),
            "treated_in_er": 1 if flags["treated_in_er"] else 0,
            "inpatient": 1 if flags["inpatient"] else 0,
            "time_began_work": times["time_began_work"],
            "nar_before": f.get("nar_before", "").strip(),
            "nar_what_happened": f.get("nar_what_happened", "").strip(),
            "nar_injury": f.get("nar_injury", "").strip(),
            "date_of_death": f.get("date_of_death", "").strip(),
            "death": 1 if flags["death"] else 0,
            "days_away": days_away,
            "restricted": 1 if restricted else 0,
            "restriction_days": restriction_days,
            "medical_beyond_first_aid": 1 if flags["medical_beyond_first_aid"] else 0,
            "loss_of_consciousness": 1 if flags["loss_of_consciousness"] else 0,
            "significant_diagnosed": 1 if flags["significant_diagnosed"] else 0,
            "special_criterion": f.get("special_criterion", ""),
            "work_related_exception": f.get("work_related_exception", ""),
            "completed_by": f.get("completed_by", "").strip(),
            "completed_title": f.get("completed_title", "").strip(),
            "completed_phone": f.get("completed_phone", "").strip(),
            "completed_date": f.get("completed_date", "").strip(),
            "amputation": 1 if flags["amputation"] else 0,
            "loss_of_eye": 1 if flags["loss_of_eye"] else 0,
        }
        # Special criteria carry their own log type / privacy rule.
        forced_type = {
            "needlestick": "injury",
            "hearing_loss": "hearing_loss",
            "tuberculosis": "respiratory",
        }.get(cast(str, values["special_criterion"]))
        if forced_type:
            values["case_type"] = forced_type
        if values["special_criterion"] == "needlestick":
            values["privacy_case"] = 1
        if undecided:
            values.update(
                decided=0,
                new_case=None,
                work_related=None,
                recordable=None,
                outcome="",
                decision_reasons="",
            )
        else:
            decision = rules.decide(
                new_case=f["new_case"] == "1",
                work_related=f["work_related"] == "1",
                work_related_exception=cast(str, values["work_related_exception"]),
                death=bool(values["death"]),
                days_away=days_away,
                restricted=restricted,
                restriction_days=restriction_days,
                medical_beyond_first_aid=bool(values["medical_beyond_first_aid"]),
                loss_of_consciousness=bool(values["loss_of_consciousness"]),
                significant_diagnosed=bool(values["significant_diagnosed"]),
                special_criterion=cast(str, values["special_criterion"]),
            )
            values.update(
                decided=1,
                new_case=int(f["new_case"]),
                work_related=int(f["work_related"]),
                recordable=1 if decision.recordable else 0,
                outcome=decision.outcome,
                decision_reasons="\n".join(decision.reasons),
            )
        cols = list(values)
        existing = None
        if incident_id:
            existing = conn.execute(
                "SELECT * FROM incidents WHERE id=?", (incident_id,)
            ).fetchone()

        duplicate = self._duplicate_case(conn, incident_id, values, existing)
        reason = ""
        if duplicate is not None:
            label = duplicate["case_number"] or f"#{duplicate['id']}"
            if not flags["confirm_separate_case"]:
                return None, [
                    (
                        f"This looks already recorded as case {label} "
                        f"({values['employee_name']}, "
                        f"{values['incident_date']}, same description). "
                        "Nothing was saved, so the 300 Log and rates are "
                        "not double-counted. If it is a genuinely "
                        "separate case, tick the confirmation at the "
                        "bottom of the form and write why."
                    )
                ]
            reason = f.get("separate_case_reason", "").strip()
            if not reason:
                return None, [
                    (
                        "A reason is required to record a second case "
                        f"matching case {label}: write why it is a "
                        "separate case."
                    )
                ]
        if incident_id:
            # The edit form checked the case exists before saving.
            assert existing is not None
            # field_changes only looks keys up in old, which a Row
            # supports the same way a mapping does.
            field_edits = field_changes(
                cast("Mapping[str, Any]", existing),
                values,
                [k for k in values if k != "decision_reasons"],
            )
            if (
                not field_edits
                and duplicate is None
                and not (values.get("recordable") and not existing["case_number"])
            ):
                label = existing["case_number"] or f"#{incident_id}"
                return None, [
                    (
                        f"Case {label} already stands with these "
                        "values; no field changed, so nothing was "
                        "saved."
                    )
                ]
            case_number = existing["case_number"]
            if values.get("recordable") and not case_number:
                case_number = store.next_case_number(
                    conn,
                    cast(int, values["site_id"]),
                    int(cast(str, values["incident_date"])[:4]),
                )
            elif case_number and (
                cast(int, values["site_id"]) != existing["site_id"]
                or cast(str, values["incident_date"])[:4]
                != str(existing["incident_date"])[:4]
            ):
                # Case numbers run per establishment per year, so a
                # case corrected onto another establishment's log,
                # or into another year's log, takes that log's
                # next free number: keeping the old one would put
                # two cases under one number on the destination
                # log (or a prior year's number on this year's),
                # and column (A) would no longer identify one
                # case. The row still stands at the old site/year
                # here, so it never counts itself. If the next
                # free number is the old one, it stands.
                case_number = store.next_case_number(
                    conn,
                    cast(int, values["site_id"]),
                    int(cast(str, values["incident_date"])[:4]),
                )
            conn.execute(
                f"UPDATE incidents SET {','.join(c + '=?' for c in cols)},"
                "case_number=? WHERE id=?",
                [values[c] for c in cols] + [case_number, incident_id],
            )

            def decision_label(decided: object, recordable: object) -> str:
                if not decided:
                    return "undecided"
                return "recordable" if recordable else "not recordable"

            changes = [
                "decision "
                + decision_label(existing["decided"], existing["recordable"])
                + " -> "
                + decision_label(values["decided"], values["recordable"])
            ]
            changes += field_edits
            if case_number != existing["case_number"]:
                changes.append(
                    f"case number {existing['case_number']} -> {case_number}"
                )
            store.audit(
                conn,
                "incident",
                incident_id,
                "edited",
                "; ".join(changes),
                on=self.today_fn(),
            )
            if duplicate is not None:
                store.audit(
                    conn,
                    "incident",
                    incident_id,
                    "separate case confirmed",
                    f"Edited to match case "
                    f"{duplicate['case_number'] or duplicate['id']} "
                    f"on worker, date and description; kept as "
                    f"separate because: {reason}",
                    on=self.today_fn(),
                )
            return incident_id, []
        case_number = ""
        if values.get("recordable"):
            case_number = store.next_case_number(
                conn,
                cast(int, values["site_id"]),
                int(cast(str, values["incident_date"])[:4]),
            )
        cur = conn.execute(
            f"INSERT INTO incidents({','.join(cols)},case_number) "
            f"VALUES({','.join('?' * (len(cols) + 1))})",
            [values[c] for c in cols] + [case_number],
        )
        if duplicate is not None:
            store.audit(
                conn,
                "incident",
                cur.lastrowid,
                "separate case confirmed",
                f"Matches case "
                f"{duplicate['case_number'] or duplicate['id']} "
                f"on worker, date and description; recorded as "
                f"separate because: {reason}",
                on=self.today_fn(),
            )
        return cur.lastrowid, []
