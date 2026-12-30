"""Checking a received ITA file (read-only; never imports)."""

import csv as _csv
import hashlib as _hashlib
import re as _re
import unicodedata as _unicodedata
from datetime import datetime as _datetime
from fractions import Fraction as _Fraction
from typing import TypedDict, cast

from .importing_common import csv_records, nul_errors
from .ita_headers import (
    OFFICIAL_300_301_HEADER,
    OFFICIAL_300A_HEADER,
    compare_header,
)

MAX_FIELD_CHARS = 100000
# Integer columns of the 300A file: header positions 9..26
# (size through total_other_illnesses).
_INT_300A = OFFICIAL_300A_HEADER[9:27]
_OPTIONAL_300A = ("industry_description", "change_reason")
_OPTIONAL_CASES = ("sex", "time_of_incident", "time_unknown", "date_of_death")


class ItaCheckResult(TypedDict):
    kind: str
    encoding: str
    bytes: int
    sha256: str
    errors: list[str]
    warnings: list[str]
    rows: int
    columns: int
    accepted_rows: int
    excluded_rows: int
    delimiter: str
    column_counts: list[tuple[str, int, int]]
    names: list[str]


def _int_at_least_zero(
    row_no: int, col: str, value: str | None, errors: list[str]
) -> int | None:
    if not _re.fullmatch(r"-?\d+", value or ""):
        errors.append(f"Line {row_no}, {col}: {value!r} is not an integer.")
        return None
    # Leading zeros are the same number however many are written;
    # strip them before converting, so a value padded past the
    # interpreter's digit limit reads as itself instead of
    # crashing the check. A count with more than 18 significant
    # digits is refused by name, never converted or summed.
    text = value or ""
    significant = text.lstrip("-").lstrip("0\u0660\u06f0")
    if len(significant) > 18:
        errors.append(
            f"Line {row_no}, {col}: {len(significant)} digits is too "
            "large for a filed count; check the value. 0 accepted."
        )
        return None
    number = int(("-" if text.startswith("-") else "") + (significant or "0"))
    if number < 0:
        errors.append(f"Line {row_no}, {col}: {number} is below zero.")
    return number


def _check_300a_rows(
    rows: list[tuple[int, dict[str, str]]],
    errors: list[str],
    warnings: list[str],
) -> None:
    seen: set[str] = set()
    for n, d in rows:
        for col in OFFICIAL_300A_HEADER:
            if col not in _OPTIONAL_300A and not d[col].strip():
                errors.append(f"Line {n}, {col} is empty.")
        if not _re.fullmatch(r"\d{9}", d["ein"]):
            errors.append(f"Line {n}, ein: {d['ein']!r} is not 9 digits.")
        if d["zip"] and not _re.fullmatch(r"\d{5}(\d{4})?", d["zip"]):
            errors.append(f"Line {n}, zip: {d['zip']!r} is not 5 or 9 digits.")
        if d["naics_code"] and not _re.fullmatch(r"\d{6}", d["naics_code"]):
            errors.append(f"Line {n}, naics_code: {d['naics_code']!r} is not 6 digits.")
        nums = {
            c: _int_at_least_zero(n, c, d[c], errors) for c in _INT_300A if d[c].strip()
        }
        if d["size"] and d["size"] not in ("1", "21", "22", "3"):
            errors.append(f"Line {n}, size: {d['size']!r} is not one of 1, 21, 22, 3.")
        if d["establishment_type"] and d["establishment_type"] not in ("1", "2", "3"):
            errors.append(
                f"Line {n}, establishment_type: "
                f"{d['establishment_type']!r} is not 1, 2 or 3."
            )
        emp, hrs = nums.get("annual_average_employees"), nums.get("total_hours_worked")
        if (
            emp is not None
            and hrs is not None
            and (emp == 0 or hrs == 0 or not 500 < _Fraction(hrs, emp) < 8760)
        ):
            errors.append(
                f"Line {n}: total_hours_worked / "
                "annual_average_employees is outside the "
                "specification range (above 500, below 8760)."
            )
        case_cols = (
            "total_deaths",
            "total_dafw_cases",
            "total_djtr_cases",
            "total_other_cases",
        )
        type_cols = (
            "total_injuries",
            "total_skin_disorders",
            "total_respiratory_conditions",
            "total_poisonings",
            "total_hearing_loss",
            "total_other_illnesses",
        )
        if all(nums.get(c) is not None for c in case_cols + type_cols):
            cases = sum(cast(int, nums[c]) for c in case_cols)
            types = sum(cast(int, nums[c]) for c in type_cols)
            if cases != types:
                errors.append(
                    f"Line {n}: case totals {cases} do not equal "
                    f"injury/illness type totals {types}."
                )
            flag = d["no_injuries_illnesses"]
            if flag and flag not in ("1", "2"):
                errors.append(
                    f"Line {n}, no_injuries_illnesses: {flag!r} "
                    "is not 1 (cases) or 2 (none)."
                )
            elif flag and (flag == "1") != (cases > 0):
                errors.append(
                    f"Line {n}, no_injuries_illnesses={flag} "
                    f"contradicts case totals={cases}."
                )
        for col, limit in (
            ("establishment_name", 100),
            ("company_name", 100),
            ("street_address", 100),
            ("city", 100),
            ("industry_description", 300),
            ("change_reason", 100),
        ):
            if len(d[col]) > limit:
                errors.append(
                    f"Line {n}, {col}: {len(d[col])} characters, "
                    f"over the {limit} limit."
                )
        name = d["establishment_name"]
        if name in seen:
            errors.append(
                f"Line {n}: establishment_name {name!r} appears more than once."
            )
        seen.add(name)


def _check_case_rows(
    rows: list[tuple[int, dict[str, str]]],
    errors: list[str],
    warnings: list[str],
) -> None:
    seen: set[tuple[str, str]] = set()
    for n, d in rows:
        for col in OFFICIAL_300_301_HEADER:
            if col not in _OPTIONAL_CASES and not d[col].strip():
                errors.append(f"Line {n}, {col} is empty.")
        key = (d["establishment_name"], d["case_number"])
        if key in seen:
            errors.append(f"Line {n}: duplicate case {key}.")
        seen.add(key)
        parsed: dict[str, int | None] = {}
        for col in (
            "year_of_filing",
            "incident_outcome",
            "dafw_num_away",
            "djtr_num_tr",
            "type_of_incident",
            "treatment_facility_type",
            "treatment_in_patient",
        ):
            if d[col].strip():
                parsed[col] = _int_at_least_zero(n, col, d[col], errors)
        if d["incident_outcome"] and d["incident_outcome"] not in ("1", "2", "3", "4"):
            errors.append(
                f"Line {n}, incident_outcome: {d['incident_outcome']!r} is not 1-4."
            )
        if d["type_of_incident"] and d["type_of_incident"] not in (
            "1",
            "2",
            "3",
            "4",
            "5",
            "6",
        ):
            errors.append(
                f"Line {n}, type_of_incident: {d['type_of_incident']!r} is not 1-6."
            )
        dafw_days = parsed.get("dafw_num_away")
        if (
            d["incident_outcome"] not in ("", "2")
            and dafw_days is not None
            and dafw_days > 0
        ):
            errors.append(
                f"Line {n}, dafw_num_away is above zero but "
                "incident_outcome is not 2 (days away)."
            )
        dates = {}
        for col in (
            "date_of_incident",
            "date_of_birth",
            "date_of_hire",
            "date_of_death",
        ):
            if d[col].strip():
                try:
                    dates[col] = _datetime.strptime(d[col].strip(), "%m/%d/%Y").date()
                except ValueError:
                    errors.append(
                        f"Line {n}, {col}: {d[col]!r} is not a "
                        "mm/dd/yyyy date as in the OSHA sample; "
                        "it was not reinterpreted."
                    )
        # A year typed one late in another program passes every
        # format check; the order of the four dates is the check
        # that catches it before the file is submitted.
        incident = dates.get("date_of_incident")
        for col in ("date_of_birth", "date_of_hire"):
            if incident is not None and dates.get(col, incident) > incident:
                errors.append(
                    f"Line {n}, {col} {d[col]} is after "
                    f"date_of_incident {d['date_of_incident']}."
                )
        if (
            "date_of_birth" in dates
            and "date_of_hire" in dates
            and dates["date_of_hire"] < dates["date_of_birth"]
        ):
            errors.append(
                f"Line {n}, date_of_hire {d['date_of_hire']} is "
                f"before date_of_birth {d['date_of_birth']}."
            )
        if (
            incident is not None
            and "date_of_death" in dates
            and dates["date_of_death"] < incident
        ):
            errors.append(
                f"Line {n}, date_of_death {d['date_of_death']} is "
                f"before date_of_incident {d['date_of_incident']}."
            )
        if d["sex"] not in ("", "M", "F"):
            errors.append(f"Line {n}, sex: {d['sex']!r} is not M, F or empty.")
        if d["time_unknown"] not in ("", "1"):
            errors.append(
                f"Line {n}, time_unknown: {d['time_unknown']!r} is not 1 or empty."
            )
        if not d["time_of_incident"].strip() and d["time_unknown"] != "1":
            errors.append(
                f"Line {n}, time_of_incident is empty and time_unknown is not 1."
            )
        for col in ("time_started_work", "time_of_incident"):
            if d[col].strip() and not _re.fullmatch(
                r"([01]?\d|2[0-3]):[0-5]\d", d[col].strip()
            ):
                errors.append(f"Line {n}, {col}: {d[col]!r} is not hh:mm.")
        if len(d["incident_description"]) > 255:
            errors.append(f"Line {n}, incident_description: over 255 characters.")
        if d["incident_outcome"] == "1" and not d["date_of_death"].strip():
            errors.append(f"Line {n}: death outcome with no date_of_death.")
        if d["incident_outcome"] != "1" and d["date_of_death"].strip():
            errors.append(
                f"Line {n}: date_of_death given but incident_outcome is not 1 (death)."
            )
        narrative_years = {
            m.group(0)
            for col in (
                "nar_before_incident",
                "nar_what_happened",
                "nar_injury_illness",
                "nar_object_substance",
                "incident_description",
            )
            for m in _re.finditer(r"\b(?:19|20)\d\d\b", d[col])
        }
        if narrative_years and d["year_of_filing"] not in narrative_years:
            warnings.append(
                f"Line {n}: narrative mentions year(s) "
                f"{', '.join(sorted(narrative_years))}, filing year is "
                f"{d['year_of_filing']} (warning only; OSHA's own sample "
                "has this)."
            )
    warnings.append(
        "Privacy: incident_description and narratives must not carry "
        "employee names for privacy-concern cases (1904.29(b)(7)-(9)). "
        "Siteward does not detect names; read them before submitting."
    )


def check_ita_file(data: bytes, kind: str, encoding: str) -> ItaCheckResult:
    """Check a received ITA CSV. Returns a result dict; writes nothing.

    kind is '300a' or 'cases'; encoding 'utf-8' or 'windows-1256',
    both chosen by the user, never guessed. Any error means
    accepted_rows is 0.
    """
    result: ItaCheckResult = {
        "kind": kind,
        "encoding": encoding,
        "bytes": len(data),
        "sha256": _hashlib.sha256(data).hexdigest(),
        "errors": [],
        "warnings": [],
        "rows": 0,
        "columns": 0,
        "accepted_rows": 0,
        "excluded_rows": 0,
        "delimiter": ",",
        "column_counts": [],
        "names": [],
    }
    # Closed choices read as typed: a value the form never offered
    # is refused naming the field and the typed value, and a
    # control character around a clean choice is refused naming
    # its code, so the manager sees why the check accepted 0.
    for label, value, allowed, required in (
        (
            "File kind",
            kind,
            ("300a", "cases"),
            (
                "Choose the file kind (300A summary or 300/301 cases) — "
                "nothing is preselected. 0 accepted."
            ),
        ),
        (
            "File encoding",
            encoding,
            ("utf-8", "windows-1256"),
            (
                "Choose the file encoding (UTF-8 or Windows-1256) — it is "
                "never guessed. 0 accepted."
            ),
        ),
    ):
        if value in allowed:
            continue
        bad = next(
            (ch for ch in value if ch != "\t" and _unicodedata.category(ch) == "Cc"),
            None,
        )
        if bad is not None:
            result["errors"].append(
                f"{label} contains control character "
                f"U+{ord(bad):04X}, which is not text — "
                "re-enter it without that character. 0 accepted."
            )
        elif not value.strip():
            result["errors"].append(required)
        else:
            result["errors"].append(
                f"{label} '{value}' is not one of "
                f"{', '.join(allowed)} — nothing is preselected "
                "or guessed. 0 accepted."
            )
        return result
    try:
        text = data.decode("utf-8-sig" if encoding == "utf-8" else "cp1256")
    except UnicodeDecodeError:
        result["errors"].append(
            f"The file cannot be read as {encoding}. If Excel saved it "
            "on Windows, choose Windows-1256; otherwise export as UTF-8. "
            "0 accepted — no character was dropped or replaced."
        )
        return result
    lines = text.lstrip("\ufeff").splitlines()
    header_line = next((ln for ln in lines if ln.strip()), "")
    delimiter = ";" if header_line.count(";") > header_line.count(",") else ","
    result["delimiter"] = delimiter
    official = OFFICIAL_300A_HEADER if kind == "300a" else OFFICIAL_300_301_HEADER
    try:
        records = csv_records(text.lstrip("\ufeff"), delimiter)
        raw = [cells for _line, cells in records]
    except _csv.Error as exc:
        result["errors"].append(
            f"The file could not be read as CSV ({exc}); a field is too "
            "large or the quoting is broken. 0 accepted."
        )
        return result
    nul = nul_errors(records, official, ending="0 accepted")
    if nul:
        result["errors"].extend(nul)
        return result
    numbered = [
        (i + 1, r) for i, r in enumerate(raw) if r and any(c.strip() for c in r)
    ]
    raw = [r for _i, r in numbered]
    if not raw:
        result["errors"].append("The file is empty — no header row. 0 accepted.")
        return result
    header = [h.strip() for h in raw[0]]
    result["columns"] = len(header)
    for diff in compare_header(header, official):
        result["errors"].append(f"Header: {diff}.")
    if kind == "300a" and len(header) > 1 and header[1] == "ein_number":
        result["warnings"].append(
            "Column 2 is 'ein_number', the December 2026 specification "
            "spelling; OSHA's official template file writes 'ein'. "
            "Generated Siteward files write 'ein'."
        )
    rows: list[tuple[int, dict[str, str]]] = []
    for n, cells in numbered[1:]:
        if any(len(c) > MAX_FIELD_CHARS for c in cells):
            result["errors"].append(
                f"Line {n}: a field is too large (over "
                f"{MAX_FIELD_CHARS} characters). 0 accepted."
            )
            continue
        if len(cells) != len(official):
            result["errors"].append(
                f"Line {n}: {len(cells)} cells, expected {len(official)} "
                f"— check the delimiter (read as "
                f"{'semicolon (;)' if delimiter == ';' else 'comma (,)'})."
            )
            continue
        rows.append((n, dict(zip(official, cells, strict=True))))
    result["rows"] = len(raw) - 1
    # Malformed rows (wrong cell count / oversized field) are
    # excluded from the column counts; name how many, so
    # column-count rows + excluded rows = rows read.
    result["excluded_rows"] = result["rows"] - len(rows)
    if result["rows"] == 0:
        result["errors"].append("The file has a header but no data rows. 0 accepted.")
    result["names"] = [d["establishment_name"] for _n, d in rows]
    result["column_counts"] = [
        (
            col,
            sum(1 for _n, d in rows if d[col].strip()),
            sum(1 for _n, d in rows if not d[col].strip()),
        )
        for col in official
    ]
    if kind == "300a":
        _check_300a_rows(rows, result["errors"], result["warnings"])
    else:
        _check_case_rows(rows, result["errors"], result["warnings"])
    if not result["errors"]:
        result["accepted_rows"] = result["rows"]
    return result
