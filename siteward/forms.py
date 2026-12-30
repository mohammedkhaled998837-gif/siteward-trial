"""OSHA 300/300A totals and ITA CSV files.

ITA column order and validations follow OSHA's ITA CSV Upload
Requirements (last update December 2026):
https://www.osha.gov/sites/default/files/osha_ita_csv_specifications.pdf
"""

import csv
import io
import json
import re
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime
from typing import Any, cast

from .forms_tables import figures_table, reconciliation_table
from .ita_templates import (
    OFFICIAL_300_301_HEADER,
    OFFICIAL_300A_HEADER,
    check_300_301_header,
    check_300a_header,
)
from .rules import CASE_TYPES, Record, case_day_counts

# The header checks live in ita_headers, which is not annotated yet;
# these aliases state the shape this module relies on (a generated
# header tuple in, the list of differences out).
_check_300a_header = cast("Callable[[tuple[str, ...]], list[str]]", check_300a_header)
_check_300_301_header = cast(
    "Callable[[tuple[str, ...]], list[str]]", check_300_301_header
)

# Generated headers are OSHA's official template headers, taken from
# ita_templates (retrieved from osha.gov; see that module for the URLs
# and the ein/ein_number discrepancy). Never retype them here.
ITA_300A_COLUMNS = OFFICIAL_300A_HEADER
ITA_CASE_COLUMNS = OFFICIAL_300_301_HEADER

OUTCOME_CODE = {"G": 1, "H": 2, "I": 3, "J": 4}

__all__ = [
    "ARABIC_DIGITS",
    "CERTIFIED_TOTAL_KEYS",
    "CHANGE_REASON_LIMIT",
    "ITA_300A_COLUMNS",
    "ITA_CASE_COLUMNS",
    "OUTCOME_CODE",
    "canonical_whole_number",
    "certified_differences",
    "certified_snapshot",
    "figures_table",
    "incident_description",
    "ita_300a_csv",
    "ita_cases_csv",
    "parse_certified_snapshot",
    "reconciliation_table",
    "summary_field",
    "summary_totals",
    "validate_cases_for_ita",
    "validate_establishment",
]


# Arabic-Indic (U+0660-U+0669) and Extended Arabic-Indic
# (U+06F0-U+06F9) digits, read as ASCII. The one definition every
# reader of typed numbers shares. Written as escapes so the program
# text itself stays English; the characters read are unchanged.
ARABIC_DIGITS = str.maketrans(
    "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669"
    "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9",
    "01234567890123456789",
)


def canonical_whole_number(value: str | None) -> str | None:
    """ASCII spelling of a whole number, or None if it is not one.

    Arabic-Indic digits are read and stored canonically (the
    Arabic-Indic spelling of ten is stored as 10), never verbatim;
    a superscript digit passes str.isdigit() but int() raises on
    it, so it is refused here by name instead of returning a 500.
    Leading zeros are padding, not size: a spelling longer than
    18 digits reads by its significant digits, so a padded number
    is the number written. More than 18 significant digits is
    refused here too, so every caller's int() reads a number
    instead of hitting the conversion limit. Short spellings
    keep their zeros ("01" stays a month).
    """
    text = (value or "").strip().translate(ARABIC_DIGITS)
    if text.isascii() and text.isdigit():
        if len(text) <= 18:
            return text
        significant = text.lstrip("0") or "0"
        if len(significant) <= 18:
            return significant
    return None


def summary_totals(cases: Iterable[Record]) -> dict[str, int]:
    """300A column totals (G-J, K, L, M1-M6) from recordable cases."""
    totals = {
        "G": 0,
        "H": 0,
        "I": 0,
        "J": 0,
        "K": 0,
        "L": 0,
        "M1": 0,
        "M2": 0,
        "M3": 0,
        "M4": 0,
        "M5": 0,
        "M6": 0,
    }
    for c in cases:
        if c["outcome"] in totals:
            totals[c["outcome"]] += 1
        k_days, l_days = case_day_counts(
            c["outcome"], c["days_away"], c["restriction_days"]
        )
        totals["K"] += k_days
        totals["L"] += l_days
        totals[CASE_TYPES.get(c["case_type"], CASE_TYPES["injury"])[2]] += 1
    totals["total_cases"] = totals["G"] + totals["H"] + totals["I"] + totals["J"]
    return totals


# The figures a 300A certification covers (1904.32): every column
# total plus the entered average employees and total hours. Saving a
# certification freezes these; any later case correction that moves
# one marks the summary changed-since-certification (stale) until it
# is re-certified, instead of silently changing under the old
# certification.
CERTIFIED_TOTAL_KEYS = (
    "G",
    "H",
    "I",
    "J",
    "K",
    "L",
    "M1",
    "M2",
    "M3",
    "M4",
    "M5",
    "M6",
    "total_cases",
)
CHANGE_REASON_LIMIT = 100  # ITA specifications: change_reason text, 100


def certified_snapshot(
    totals: Mapping[str, int],
    annual_average_employees: str,
    total_hours_worked: str,
) -> str:
    """JSON of exactly what was certified, stored with the summary."""
    snap: dict[str, int | str] = {key: int(totals[key]) for key in CERTIFIED_TOTAL_KEYS}
    snap["annual_average_employees"] = str(annual_average_employees or "").strip()
    snap["total_hours_worked"] = str(total_hours_worked or "").strip()
    return json.dumps(snap, sort_keys=True)


def parse_certified_snapshot(text: str) -> dict[str, Any] | None:
    """The frozen certified figures, or None if none was recorded
    (a certification saved before snapshots existed, or unreadable)."""
    if not (text or "").strip():
        return None
    try:
        snap: dict[str, Any] = json.loads(text)
    except ValueError:
        return None
    if not isinstance(snap, dict) or any(
        key not in snap for key in CERTIFIED_TOTAL_KEYS
    ):
        return None
    return snap


def certified_differences(
    snapshot: Mapping[str, Any],
    totals: Mapping[str, int],
    annual_average_employees: str,
    total_hours_worked: str,
) -> list[str]:
    """'K: 7 -> 9' for every certified figure that has since moved."""
    current = json.loads(
        certified_snapshot(totals, annual_average_employees, total_hours_worked)
    )
    return [
        f"{key}: {snapshot[key]} -> {current[key]}"
        for key in (
            *CERTIFIED_TOTAL_KEYS,
            "annual_average_employees",
            "total_hours_worked",
        )
        if str(snapshot.get(key, "")) != str(current[key])
    ]


def stale_certification_errors(
    summary: Record | None, totals: Mapping[str, int]
) -> list[str]:
    """Why a certified summary must not be submitted as it stands.

    Empty for an uncertified draft (nothing was certified, so
    nothing is stale) and for a certification whose frozen figures
    still match. A late case that moves a certified figure, or a
    certification with no frozen figures to check against, makes
    the summary stale: the face says do not submit it, so the ITA
    300A file must not be produced until it is re-certified.
    """
    if not summary_field(summary, "certified_by"):
        return []
    frozen = parse_certified_snapshot(summary_field(summary, "certified_snapshot"))
    if frozen is None:
        return [
            (
                "This summary was certified but no certified totals "
                "were recorded with that certification, so it is stale "
                "until re-certified on the 300A screen; the current "
                "figures cannot be shown to be the certified figures."
            )
        ]
    diffs = certified_differences(
        frozen,
        totals,
        summary_field(summary, "annual_average_employees"),
        summary_field(summary, "total_hours_worked"),
    )
    if not diffs:
        return []
    return [
        (
            "This summary changed since certification and is stale "
            "until re-certified: "
            + "; ".join(diffs)
            + ". Re-certify on the 300A screen (and state the "
            "change_reason there if resubmitting) before producing "
            "the ITA file."
        )
    ]


def summary_field(summary: Record | None, name: str) -> str:
    """A summary column that older rows/dicts may not carry."""
    if summary is None:
        return ""
    try:
        value: str = summary[name] or ""
    except (KeyError, IndexError, TypeError):
        return ""
    return value


def _digits(value: str | None) -> str:
    return re.sub(r"\D", "", value or "")


def validate_establishment(
    site: Record, company_name: str, summary: Record | None
) -> list[str]:
    """All ITA problems at once; empty list means the file can be made."""
    errors = []
    if not site["name"]:
        errors.append("Establishment name is missing.")
    ein = _digits(site["ein_number"])
    if len(ein) != 9:
        errors.append(
            "EIN must be 9 digits (no dashes in the file) — required per 1904.41(a)(4)."
        )
    if not company_name:
        errors.append("Company (legal) name is missing — set it in Settings.")
    if not site["street_address"]:
        errors.append("Street address is missing (a PO Box is not accepted).")
    elif re.search(r"\bp\.?\s*o\.?\s*box\b", site["street_address"], re.I):
        errors.append("Street address must not be a PO Box.")
    if not site["city"]:
        errors.append("City is missing.")
    if not re.fullmatch(r"[A-Za-z]{2}", site["state"] or ""):
        errors.append("State must be the two-character postal code.")
    if len(_digits(site["zip"])) not in (5, 9):
        errors.append("ZIP must be five or nine digits.")
    if not re.fullmatch(r"\d{6}", site["naics_code"] or ""):
        errors.append("NAICS code must be six digits.")
    if site["size_code"] not in ("1", "21", "22", "3"):
        errors.append(
            "Establishment size category is not chosen "
            "(1, 21, 22 or 3 in the ITA file)."
        )
    if site["establishment_type"] not in ("1", "2", "3"):
        errors.append(
            "Establishment type is not chosen (not government / state / local)."
        )
    if summary is None:
        errors.append(
            "Annual average employees and total hours worked for "
            "the year have not been entered."
        )
    else:
        avg = canonical_whole_number(summary["annual_average_employees"])
        hours = canonical_whole_number(summary["total_hours_worked"])
        if avg is None or int(avg) == 0:
            errors.append(
                "Annual average number of employees must be a whole number above zero."
            )
        if hours is None or int(hours) == 0:
            errors.append(
                "Total hours worked must be a whole number above "
                "zero in the ITA file (no decimals)."
            )
        if (
            avg is not None
            and hours is not None
            and int(avg) > 0
            and int(hours) / int(avg) >= 8760
        ):
            errors.append(
                "Total hours divided by average employees "
                "must be less than 8760 (ITA data-quality check)."
            )
        if len(summary_field(summary, "change_reason")) > CHANGE_REASON_LIMIT:
            errors.append(
                f"change_reason is "
                f"{len(summary_field(summary, 'change_reason'))} "
                f"characters, over the {CHANGE_REASON_LIMIT} limit in "
                "the ITA specifications — shorten it on the 300A "
                "screen; nothing is truncated for you."
            )
    return errors


def ita_300a_csv(
    site: Record,
    company_name: str,
    year: int,
    summary: Record,
    totals: Mapping[str, int],
) -> str:
    diffs = _check_300a_header(ITA_300A_COLUMNS)
    if diffs:
        raise ValueError(
            "ITA 300A header differs from OSHA's official template: " + "; ".join(diffs)
        )
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=ITA_300A_COLUMNS, lineterminator="\r\n")
    writer.writeheader()
    writer.writerow(
        {
            "establishment_name": site["name"],
            "ein": _digits(site["ein_number"]),
            "company_name": company_name,
            "street_address": site["street_address"],
            "city": site["city"],
            "state": site["state"].upper(),
            "zip": _digits(site["zip"]),
            "naics_code": site["naics_code"],
            "industry_description": site["industry_description"],
            "size": site["size_code"],
            "establishment_type": site["establishment_type"],
            "year_filing_for": year,
            "annual_average_employees": canonical_whole_number(
                summary["annual_average_employees"]
            )
            or summary["annual_average_employees"],
            "total_hours_worked": canonical_whole_number(summary["total_hours_worked"])
            or summary["total_hours_worked"],
            "no_injuries_illnesses": 1 if totals["total_cases"] > 0 else 2,
            "total_deaths": totals["G"],
            "total_dafw_cases": totals["H"],
            "total_djtr_cases": totals["I"],
            "total_other_cases": totals["J"],
            "total_dafw_days": totals["K"],
            "total_djtr_days": totals["L"],
            "total_injuries": totals["M1"],
            "total_skin_disorders": totals["M2"],
            "total_respiratory_conditions": totals["M3"],
            "total_poisonings": totals["M4"],
            "total_hearing_loss": totals["M5"],
            "total_other_illnesses": totals["M6"],
            # Entered by the user on the 300A screen for a resubmission;
            # blank on a first submission, never invented here.
            "change_reason": summary_field(summary, "change_reason"),
        }
    )
    return out.getvalue()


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
