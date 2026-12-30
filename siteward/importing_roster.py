"""Roster CSV import parsing and validation."""

import unicodedata
from collections.abc import Iterable, Mapping
from datetime import date
from typing import cast

from . import clock
from .importing_common import (
    ImportRow,
    _check_headers,
    _identity_map,
    _read,
    _resolve_site,
    _site_identity_map,
    canonical_id,
    identity_key,
    parse_date,
)

ROSTER_REQUIRED = [
    "employee_id",
    "full_name",
    "job_title",
    "site",
    "hire_date",
    "employment_type",
]
ROSTER_OPTIONAL = [
    "date_of_birth",
    "sex",
    "address",
    "day_to_day_supervised",
    "company",
]
EMPLOYMENT_TYPES = {"employee", "subcontractor"}


def parse_roster(
    text: str,
    *,
    site_names: Iterable[str],
    slash_format: str | None,
    company_kinds: Mapping[str, str] | None = None,
    existing_employee_ids: Iterable[str] = (),
    company_ended: Mapping[str, str] | None = None,
    today: date | None = None,
    future_horizon_days: int | None = None,
) -> tuple[list[ImportRow], list[str], str]:
    """Return (rows, errors, delimiter). today is the app date the
    hire/birth guards are judged from (the worker edit screen's
    rules: no hire past the future-date horizon the user chose in
    Settings, if any, and no future birth date).
    company_ended maps a stored company name to its engagement-ended date: a worker
    hired after that date cannot be assigned to the company by
    import, like the assignment screen; a hire from before the
    engagement ended is a historical record and still imports."""
    headers, raw_rows, errors, delimiter, header_line = _read(text)
    if headers is None:
        return [], errors, delimiter
    if not _check_headers(
        headers,
        ROSTER_REQUIRED,
        errors,
        known=ROSTER_REQUIRED + ROSTER_OPTIONAL,
        header_line=header_line,
    ):
        return [], errors, delimiter
    if not raw_rows:
        return [], errors or ["The file has a header but no data rows."], delimiter
    rows: list[ImportRow] = []
    seen: dict[str, tuple[int, str]] = {}
    _by_key_existing, _ambiguous = _identity_map(existing_employee_ids)
    _site_by_key, _site_ambiguous = _site_identity_map(site_names)
    for line, row in raw_rows:
        row_errors: list[str] = []
        if row.get("__extra__"):
            row_errors.append(
                f"Line {line}: {row['__extra__']} more field(s) than the "
                f"header — check for an unquoted delimiter."
            )
        for col in ROSTER_REQUIRED:
            if not row.get(col):
                row_errors.append(f"Line {line}: {col} is missing.")
        # Same text caps as the worker edit screen, so an imported
        # worker can always be corrected there; a pasted column
        # shift is refused by line, never stored whole.
        for field, limit in (
            ("employee_id", 300),
            ("full_name", 300),
            ("job_title", 300),
            ("address", 1000),
        ):
            value = row.get(field) or ""
            if len(value) > limit:
                row_errors.append(
                    f"Line {line}: {field} is {len(value)} characters; "
                    f"the limit is {limit}. Nothing was imported "
                    "from this row."
                )
            # A control character (NUL, BEL, ESC, DEL, ...) is not
            # text: canonicalisation removes invisible format
            # characters and collapses whitespace, but a control
            # character would be stored whole, printed on every
            # page and exported into the ITA CSV. Tab is ordinary
            # whitespace, so it is allowed as before.
            control = next(
                (ch for ch in value if ch != "\t" and unicodedata.category(ch) == "Cc"),
                None,
            )
            if control is not None:
                row_errors.append(
                    f"Line {line}: {field} contains the control "
                    f"character U+{ord(control):04X}, which is not "
                    "text. Nothing was imported from this row."
                )
        hire = None
        if row.get("hire_date"):
            hire = parse_date(row["hire_date"], slash_format)
            if hire is None:
                row_errors.append(
                    f"Line {line}: hire_date '{row['hire_date']}' does not fit "
                    f"the chosen import date format."
                )
        dob = None
        if row.get("date_of_birth"):
            dob = parse_date(row["date_of_birth"], slash_format)
            if dob is None:
                row_errors.append(
                    f"Line {line}: date_of_birth '{row['date_of_birth']}' does "
                    f"not fit the chosen import date format."
                )
        site_name, site_error = _resolve_site(
            row.get("site"),
            _site_by_key,
            _site_ambiguous,
            line,
            ". Create it first, or fix the name.",
        )
        if site_error:
            row_errors.append(site_error)
        sex = (row.get("sex") or "").upper()
        if sex and sex not in ("M", "F"):
            row_errors.append(
                f"Line {line}: sex '{row.get('sex')}' must be M or F (or blank)."
            )
        if (
            row.get("employment_type")
            and row["employment_type"].lower() not in EMPLOYMENT_TYPES
        ):
            row_errors.append(
                f"Line {line}: employment_type "
                f"'{row['employment_type']}' is not one of: "
                + ", ".join(sorted(EMPLOYMENT_TYPES))
                + "."
            )
        supervised = (row.get("day_to_day_supervised") or "").lower()
        if "day_to_day_supervised" in headers and not supervised:
            row_errors.append(f"Line {line}: day_to_day_supervised is missing.")
        elif supervised and supervised not in ("yes", "no"):
            row_errors.append(f"Line {line}: day_to_day_supervised must be yes or no.")
        company_name = ""
        if "company" in headers:
            raw_company = (row.get("company") or "").strip()
            # Company identity, not spelling: case/zero-width/NFD
            # variants resolve to the stored company.
            known = {
                identity_key(name.strip()): (name, kind)
                for name, kind in (company_kinds or {}).items()
            }
            if not raw_company:
                row_errors.append(f"Line {line}: company is missing.")
            elif identity_key(raw_company) not in known:
                row_errors.append(
                    f"Line {line}: company '{raw_company}' is not a "
                    "company you have created. Create it first on the "
                    "Companies screen, or fix the name."
                )
            else:
                company_name, company_kind = known[identity_key(raw_company)]
                want = (
                    "own"
                    if (row.get("employment_type") or "").lower() == "employee"
                    else "subcontractor"
                )
                if company_kind != want:
                    row_errors.append(
                        f"Line {line}: company '{company_name}' is a "
                        f"{company_kind} company but employment_type "
                        f"is '{row.get('employment_type')}' — an "
                        "employee belongs to your own company and a "
                        "subcontractor worker to a subcontractor "
                        "company."
                    )
                ended = (company_ended or {}).get(company_name, "")
                if ended and hire and hire.isoformat() > ended:
                    row_errors.append(
                        f"Line {line}: company '{company_name}' "
                        f"ended {ended}; hire_date {hire} is after "
                        "the engagement ended, so this worker "
                        "cannot be assigned to it — reopen its "
                        "engagement on the Companies screen first "
                        "if that ending was wrong. Nothing was "
                        "imported for this row."
                    )
        judged = today or clock.today()
        if (
            hire
            and future_horizon_days is not None
            and (hire - judged).days > future_horizon_days
        ):
            row_errors.append(
                f"Line {line}: hire_date {hire} is more than "
                f"{future_horizon_days} days ahead of today "
                f"({judged}), the future-date horizon you chose "
                "in Settings, so this worker "
                "cannot already be hired — a hire date that far "
                "ahead is a likely wrong year. Nothing was "
                "imported for this row."
            )
        if dob and dob > judged:
            row_errors.append(
                f"Line {line}: date_of_birth {dob} is in the "
                f"future (today is {judged}). Nothing was "
                "imported for this row."
            )
        if dob and hire and dob >= hire:
            row_errors.append(
                f"Line {line}: date_of_birth {dob} is not before hire_date {hire}."
            )
        emp = canonical_id(row.get("employee_id"))
        if emp:
            key = identity_key(emp)
            if key in _ambiguous:
                row_errors.append(
                    f"Line {line}: employee_id '{emp}' matches more "
                    "than one worker already recorded under variant "
                    "spellings — correct the duplicate workers on the "
                    "Workers screen first; nothing was guessed."
                )
            elif key in seen:
                first_line, first_emp = seen[key]
                row_errors.append(
                    f"Line {line}: employee_id '{emp}' is duplicated "
                    f"(first on line {first_line} as '{first_emp}'; "
                    "spelling variants of one ID are one worker)."
                )
            else:
                seen[key] = (line, emp)
        if row_errors:
            errors.extend(row_errors)
        else:
            rows.append(
                {
                    "line": line,
                    "employee_id": emp,
                    "full_name": row["full_name"],
                    "job_title": row["job_title"],
                    "site": site_name,
                    "hire_date": cast(date, hire).isoformat(),
                    "employment_type": row["employment_type"].lower(),
                    "date_of_birth": dob.isoformat() if dob else "",
                    "sex": (row.get("sex") or "").upper(),
                    "address": row.get("address") or "",
                    "day_to_day_supervised": supervised,
                    "company": company_name,
                }
            )
    return rows, errors, delimiter
