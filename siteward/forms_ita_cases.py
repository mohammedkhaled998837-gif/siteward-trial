"""ITA case CSV export, split from forms.py move-only."""

import csv
import io
from collections.abc import Callable, Iterable
from datetime import datetime
from typing import cast

from .ita_templates import (
    OFFICIAL_300_301_HEADER,
    check_300_301_header,
)
from .rules import CASE_TYPES, Record, case_day_counts

ITA_CASE_COLUMNS = OFFICIAL_300_301_HEADER


OUTCOME_CODE = {"G": 1, "H": 2, "I": 3, "J": 4}


_check_300_301_header = cast(
    "Callable[[tuple[str, ...]], list[str]]", check_300_301_header
)


def _mdy(iso: str) -> str:
    return datetime.strptime(iso, "%Y-%m-%d").strftime("%m/%d/%Y")


def _field(case: Record, name: str) -> str:
    try:
        value: str = case[name] or ""
    except (KeyError, IndexError):
        return ""
    return value


def incident_description(case: Record) -> str:
    """ITA incident_description: injury/illness, body parts affected,
    and the object/substance that directly injured or made the person
    ill, briefly in this one field (ITA specifications, Dec 2026;
    docs/sources.md, ITA CSV format). Same composition as
    300 Log column (F)."""
    parts = [
        _field(case, "description").strip(),
        _field(case, "body_part").strip(),
        _field(case, "object_substance").strip(),
    ]
    return " — ".join(part for part in parts if part)


def validate_cases_for_ita(cases: Iterable[Record]) -> list[str]:
    errors = []
    for c in cases:
        label = c["case_number"] or f"case #{c['id']}"
        for field_name, label_text in (
            ("job_title", "job title"),
            ("location", "incident location"),
            ("description", "incident description"),
            ("date_of_birth", "date of birth"),
            ("hire_date", "date of hire"),
            ("nar_before", "what the employee was doing before"),
            ("nar_what_happened", "how the incident occurred"),
            ("nar_injury", "what the injury or illness was"),
        ):
            if not (c[field_name] or "").strip():
                errors.append(
                    f"{label}: {label_text} is missing (required in the ITA case file)."
                )
        if c["death"] and not c["date_of_death"]:
            errors.append(f"{label}: date of death is missing.")
        if not _field(c, "body_part").strip():
            errors.append(
                f"{label}: body part affected is missing "
                f"(required in incident_description in the ITA "
                f"case file)."
            )
        if not _field(c, "object_substance").strip():
            errors.append(
                f"{label}: object/substance that directly "
                f"injured or made the person ill is missing "
                f"(required in incident_description in the ITA "
                f"case file)."
            )
        if len(incident_description(c)) > 255:
            errors.append(
                f"{label}: incident_description (description + body part "
                f"+ object/substance) is "
                f"{len(incident_description(c))} characters; the ITA "
                f"limit is 255. Shorten the description, body part or "
                f"object/substance on the case — nothing is truncated "
                f"for you."
            )
    return errors


def ita_cases_csv(site: Record, year: int, cases: Iterable[Record]) -> str:
    diffs = _check_300_301_header(ITA_CASE_COLUMNS)
    if diffs:
        raise ValueError(
            "ITA 300/301 header differs from OSHA's official "
            "template: " + "; ".join(diffs)
        )
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=ITA_CASE_COLUMNS, lineterminator="\r\n")
    writer.writeheader()
    for c in cases:
        writer.writerow(
            {
                "establishment_name": site["name"],
                "year_of_filing": year,
                "case_number": c["case_number"],
                "job_title": c["job_title"],
                "date_of_incident": _mdy(c["incident_date"]),
                "incident_location": c["location"],
                "incident_description": incident_description(c),
                "incident_outcome": OUTCOME_CODE.get(c["outcome"], 4),
                "dafw_num_away": case_day_counts(
                    c["outcome"], c["days_away"], c["restriction_days"]
                )[0],
                "djtr_num_tr": case_day_counts(
                    c["outcome"], c["days_away"], c["restriction_days"]
                )[1],
                "type_of_incident": CASE_TYPES.get(
                    c["case_type"], CASE_TYPES["injury"]
                )[1],
                "date_of_birth": _mdy(c["date_of_birth"]),
                "date_of_hire": _mdy(c["hire_date"]),
                "sex": c["sex"] if c["sex"] in ("M", "F") else "",
                "treatment_facility_type": 1 if c["treated_in_er"] else 0,
                "treatment_in_patient": 1 if c["inpatient"] else 0,
                "time_started_work": c["time_began_work"],
                "time_of_incident": c["incident_time"],
                "time_unknown": "" if c["incident_time"] else 1,
                "nar_before_incident": c["nar_before"],
                "nar_what_happened": c["nar_what_happened"],
                "nar_injury_illness": c["nar_injury"],
                "nar_object_substance": c["object_substance"],
                "date_of_death": _mdy(c["date_of_death"]) if c["date_of_death"] else "",
            }
        )
    return out.getvalue()
