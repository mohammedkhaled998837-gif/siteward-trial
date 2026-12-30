"""Hours CSV import parsing and validation."""

import contextlib
import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import cast

from .importing_common import (
    ImportRow,
    _check_headers,
    _identity_map,
    _read,
    _site_identity_map,
    ended_by_key,
    identity_key,
    parse_date,
)

# One worker's hours in one period: (start, end, hours).
WorkerPeriod = tuple[date, date, Decimal]

HOURS_WORKER_REQUIRED = [
    "employee_id",
    "site",
    "period_start",
    "period_end",
    "hours_worked",
]
HOURS_SITE_REQUIRED = ["site", "period_start", "period_end", "hours_worked"]


_PLAIN_HOURS = re.compile(r"\d+(\.\d*)?|\.\d+")


def parse_plain_hours(raw: str | None) -> Decimal | None:
    """Hours as one plain number, or None.

    The one format the hours import and the hours edit both read:
    digits with an optional decimal point. Arabic-Indic digits are
    digits; str(Decimal(...)) stores them canonical. Exponent
    ('1e2'), underscore ('1_0'), sign ('+40'), 'NaN'/'Infinity' and
    superscript forms are not plain: Decimal reads some of them as
    numbers that do not look like the hours they store, so both
    paths refuse them by name instead of guessing.
    """
    text = (raw or "").strip()
    if not _PLAIN_HOURS.fullmatch(text):
        return None
    return Decimal(text)


def site_hours_max(start: date, end: date) -> Decimal:
    """Most hours one site could work in a period: 24 hours a day
    for 1,000,000 workers. A site total above this is a typing or
    exponent mistake (1e400 once poisoned every rate to 0.00), not
    a real total; it is refused by name, never stored."""
    return Decimal(((end - start).days + 1) * 24 * 1_000_000)


def worker_hours_violation(
    periods: Sequence[WorkerPeriod],
) -> tuple[date, date, Decimal, Decimal] | None:
    """First impossible window in one worker's periods, or None.

    periods: [(start, end, hours)] across every site. Split work is
    real (40 hours at each of two sites in one period), but one
    worker cannot work more than 24 hours a day in total: 600 + 600
    in a 28-day period (672 hours) inflated the rate denominator and
    understated every rate. For each candidate window
    the hours that must fall inside it (a row's hours minus what
    could fall outside the window) may not exceed the window's
    hours. Returns (window_start, window_end, required, capacity)
    for the worst window.
    """
    if len(periods) == 1:
        start, end, hours = periods[0]
        capacity = Decimal(((end - start).days + 1) * 24)
        if hours > capacity:
            return start, end, hours, capacity
        return None
    worst: tuple[date, date, Decimal, Decimal] | None = None
    for a in sorted({s for s, _e, _h in periods}):
        for b in sorted({e for _s, e, _h in periods}):
            if b < a:
                continue
            required = Decimal(0)
            for s, e, h in periods:
                inside = (min(e, b) - max(s, a)).days + 1
                outside = (e - s).days + 1 - max(inside, 0)
                required += max(Decimal(0), h - 24 * outside)
            capacity = Decimal(((b - a).days + 1) * 24)
            if required > capacity and (
                worst is None or required - capacity > worst[2] - worst[3]
            ):
                worst = (a, b, required, capacity)
    return worst


def connected_periods(
    periods: Sequence[WorkerPeriod], focus: WorkerPeriod
) -> list[WorkerPeriod]:
    """Periods chained to focus by overlapping periods (the only
    ones that can share an impossible window with it)."""
    chosen = [focus]
    rest = list(periods)
    changed = True
    while changed:
        changed = False
        for period in list(rest):
            if any(period[0] <= c[1] and c[0] <= period[1] for c in chosen):
                chosen.append(period)
                rest.remove(period)
                changed = True
    return chosen


def parse_hours(
    text: str,
    *,
    site_names: Iterable[str],
    employee_ids: Iterable[str],
    existing_keys: Iterable[tuple[str, str, str, str]],
    slash_format: str | None,
    grain: str,
    existing_periods: Iterable[tuple[str, ...]] = (),
    hire_dates: Mapping[str, str] | None = None,
    allocation: str = "",
    worker_company_ended: Mapping[str, tuple[str, str]] | None = None,
    today: date | None = None,
    future_horizon_days: int | None = None,
) -> tuple[list[ImportRow], list[str], str]:
    """grain: 'worker' (one row per worker) or 'site' (per site/period).

    today is the app date the wrong-year guard is judged from, and
    future_horizon_days is the horizon the user chose in Settings:
    hours are actual hours worked, so a period ending more than
    that many days ahead of today is refused by line naming the
    date. With no horizon chosen (None) no period is refused for
    being far ahead. The screen always passes its app date and
    the chosen horizon.

    hire_dates maps a recorded employee_id to their ISO hire_date:
    a per-worker period starting before that date is refused by
    line naming the hire date, because hours worked before the
    worker was hired would inflate the rate denominator.
    A period straddling the hire date is refused whole — splitting
    it at the hire date would invent how many hours fell on each
    side. Likewise a period ending after the worker's company
    ended its engagement is refused whole. Site-grain rows name
    no worker and are unaffected."""
    required = HOURS_WORKER_REQUIRED if grain == "worker" else HOURS_SITE_REQUIRED
    headers, raw_rows, errors, delimiter, header_line = _read(text)
    if headers is None:
        return [], errors, delimiter
    if not _check_headers(headers, required, errors, header_line=header_line):
        return [], errors, delimiter
    if not raw_rows:
        return [], errors or ["The file has a header but no data rows."], delimiter
    rows: list[ImportRow] = []
    seen: dict[tuple[str, str, str, str], int] = {}
    # Overlap only matters for the same employee at the same site, so index
    # periods by (employee, site): a 50,000-row file otherwise compares every
    # row against every earlier period (measured 104-136 s). Each bucket
    # keeps insertion order, so the first overlapping period named in the
    # error is the same one the all-periods scan named.
    periods_by_key: dict[tuple[str, str], list[tuple[str, str]]] = {}
    # The same site period supplied in both grains is the same hours
    # twice: worker rows (200+200) plus a site total (400) once made a
    # 400-hour month read 800 and halved its TRIR in silence
    # Index the opposite grain by site so whichever
    # grain arrives second is refused by name; a switch for a new,
    # non-overlapping period still imports.
    worker_periods_by_site: dict[str, list[tuple[str, str]]] = {}
    site_periods_by_site: dict[str, list[tuple[str, str]]] = {}
    # One worker's hours across all sites, for the impossible-total
    # check. Existing rows carry their hours as a fifth element;
    # a period without hours cannot be summed and is skipped here
    # (the overlap and grain checks above still apply to it).
    worker_periods: dict[str, list[WorkerPeriod]] = {}
    for existing in existing_periods:
        e, site, s_, e_ = existing[:4]
        periods_by_key.setdefault(
            (identity_key(e), identity_key(site.strip())), []
        ).append((s_, e_))
        target = worker_periods_by_site if e else site_periods_by_site
        target.setdefault(identity_key(site.strip()), []).append((s_, e_))
        if e and len(existing) > 4 and existing[4] not in (None, ""):
            with contextlib.suppress(ValueError, InvalidOperation):
                worker_periods.setdefault(identity_key(e), []).append(
                    (
                        date.fromisoformat(s_),
                        date.fromisoformat(e_),
                        Decimal(str(existing[4])),
                    )
                )
    existing_keys = {
        (identity_key(e), identity_key(site.strip()), s_, e_)
        for (e, site, s_, e_) in existing_keys
    }
    hire_by_key: dict[str, date] = {}
    for emp_id, hire in (hire_dates or {}).items():
        if hire:
            with contextlib.suppress(ValueError):
                hire_by_key[identity_key(emp_id)] = date.fromisoformat(str(hire))
    ended_map = ended_by_key(worker_company_ended)
    # A monthly file repeats the same period and hours value for
    # every worker; parse and capacity are pure functions of them.
    hours_cache: dict[str, Decimal | None] = {}
    capacity_cache: dict[tuple[date, date, str], Decimal] = {}
    _by_key, _ambiguous = _identity_map(employee_ids)
    _site_by_key, _site_ambiguous = _site_identity_map(site_names)
    for line, row in raw_rows:
        row_errors: list[str] = []
        if row.get("__extra__"):
            row_errors.append(
                f"Line {line}: {row['__extra__']} more field(s) than the "
                f"header — check for an unquoted delimiter."
            )
        for col in required:
            if not row.get(col):
                row_errors.append(f"Line {line}: {col} is missing.")
        # A control character (NUL, BEL, ESC, DEL, ...) in the
        # employee_id or site is not text, as in the roster,
        # training and permit imports: an internal VT/FF is
        # whitespace, so identity matching would collapse it to a
        # space and import the row as if typed clean, and a NUL/BEL
        # would be refused only as "not in the roster" / "not a
        # site you have created" — a problem that does not exist,
        # with the raw control byte printed into the error. Refuse
        # by line naming the field and the code; tab is ordinary
        # whitespace and stays allowed.
        control_fields: set[str] = set()
        for col in ("employee_id", "site") if grain == "worker" else ("site",):
            value = row.get(col) or ""
            control = next(
                (ch for ch in value if ch != "\t" and unicodedata.category(ch) == "Cc"),
                None,
            )
            if control is not None:
                control_fields.add(col)
                row_errors.append(
                    f"Line {line}: {col} contains the control "
                    f"character U+{ord(control):04X}, which is not "
                    "text. Nothing was imported from this row."
                )
        start: date | None = None
        end: date | None = None
        for col in ("period_start", "period_end"):
            if row.get(col):
                parsed = parse_date(row[col], slash_format)
                if parsed is None:
                    row_errors.append(
                        f"Line {line}: {col} '{row[col]}' does not fit the "
                        f"chosen import date format."
                    )
                elif col == "period_start":
                    start = parsed
                else:
                    end = parsed
        if (
            allocation == "month_end"
            and start
            and end
            and (start.year, start.month) != (end.year, end.month)
        ):
            row_errors.append(
                f"Line {line}: period {start} to {end} crosses a "
                "month boundary, and Settings says hours are "
                "supplied ending at month end — split the period "
                "at the month end, or choose a different "
                "cross-month allocation in Settings. Nothing was "
                "imported from this row."
            )
        if start and end and end < start:
            row_errors.append(
                f"Line {line}: period_end {end} is before period_start {start}."
            )
        if (
            end
            and today
            and future_horizon_days is not None
            and (end - today).days > future_horizon_days
        ):
            row_errors.append(
                f"Line {line}: period_end {end} is more than "
                f"{future_horizon_days} days ahead of today "
                f"({today}), the future-date horizon you chose "
                "in Settings — hours are actual "
                "hours worked, so a period ending that far ahead "
                "is a likely wrong year and would strand the real "
                "month with no hours. Correct the period and "
                "import again; nothing was imported from this row."
            )
        hours: Decimal | None = None
        if row.get("hours_worked"):
            raw_hours = row["hours_worked"]
            if raw_hours not in hours_cache:
                hours_cache[raw_hours] = parse_plain_hours(raw_hours)
            hours = hours_cache[raw_hours]
            if hours is None:
                row_errors.append(
                    f"Line {line}: hours_worked '{row['hours_worked']}' "
                    "is not a plain number above zero — write it as "
                    "digits with an optional decimal point, not "
                    "exponent or underscore notation; nothing was "
                    "imported from this row."
                )
            else:
                if hours <= 0:
                    row_errors.append(
                        f"Line {line}: hours_worked must be more than zero."
                    )
                elif grain == "worker" and start and end and end >= start:
                    cap_key = (start, end, grain)
                    if cap_key not in capacity_cache:
                        capacity_cache[cap_key] = Decimal(((end - start).days + 1) * 24)
                    max_hours = capacity_cache[cap_key]
                    if hours > max_hours:
                        row_errors.append(
                            f"Line {line}: hours_worked {hours} is more than "
                            f"the {max_hours} hours in the period."
                        )
                elif grain == "site" and start and end and end >= start:
                    cap_key = (start, end, grain)
                    if cap_key not in capacity_cache:
                        capacity_cache[cap_key] = site_hours_max(start, end)
                    max_hours = capacity_cache[cap_key]
                    if hours > max_hours:
                        row_errors.append(
                            f"Line {line}: hours_worked "
                            f"'{row['hours_worked']}' is more than the "
                            f"{max_hours} hours a site could work in "
                            f"the period {start} to {end} (24 hours a "
                            "day for 1,000,000 workers)."
                        )
        site_name = ""
        site_key = ""
        if row.get("site") and "site" not in control_fields:
            site_key = identity_key(row["site"].strip())
            if site_key in _site_ambiguous:
                row_errors.append(
                    f"Line {line}: site '{row['site']}' matches more "
                    "than one site already recorded under variant "
                    "spellings — correct the duplicate sites on the "
                    "Sites screen first; nothing was guessed."
                )
            elif site_key in _site_by_key:
                site_name = _site_by_key[site_key]
            else:
                row_errors.append(
                    f"Line {line}: site '{row['site']}' is not a site you have created."
                )
        emp = row.get("employee_id", "") if grain == "worker" else ""
        emp_key = identity_key(emp) if emp else ""
        if grain == "worker" and emp and "employee_id" not in control_fields:
            key = emp_key
            if key in _ambiguous:
                row_errors.append(
                    f"Line {line}: employee_id '{emp}' matches more "
                    "than one worker already recorded under variant "
                    "spellings — correct the duplicate workers on the "
                    "Workers screen first; nothing was guessed."
                )
            elif key in _by_key:
                emp = _by_key[key]
            else:
                row_errors.append(
                    f"Line {line}: employee_id '{emp}' is not in the "
                    "roster. Import the roster first."
                )
        if grain == "worker" and emp and start and not control_fields:
            hire_date = hire_by_key.get(emp_key)
            if hire_date and start < hire_date:
                row_errors.append(
                    f"Line {line}: hours period starting {start} "
                    f"for {emp} starts before their hire_date "
                    f"{hire_date} — hours worked before the worker was "
                    "hired would inflate the rate denominator, so "
                    "the row is refused whole (a period straddling "
                    "the hire date is not split by guesswork). "
                    "Correct the period or the hire_date and "
                    "import again; nothing was imported from "
                    "this row."
                )
        if grain == "worker" and emp and end and not control_fields:
            ended_pair = ended_map.get(emp_key)
            if ended_pair and end.isoformat() > ended_pair[1]:
                row_errors.append(
                    f"Line {line}: hours period {start} to {end} "
                    f"for {emp} ends after {ended_pair[1]}, when "
                    f"their company '{ended_pair[0]}' ended its "
                    "engagement — hours after that date would put "
                    "work on a company no longer engaged, so the "
                    "row is refused whole (a period straddling "
                    "the end date is not split by guesswork). "
                    "Split the period at the end date, or reopen "
                    "the engagement on the Companies screen first "
                    "if that ending was wrong; nothing was "
                    "imported from this row."
                )
        if (
            start
            and end
            and site_name
            and (grain == "site" or emp)
            and not control_fields
        ):
            # Identity keys and ISO dates are computed once per row:
            # a 20,000-row file otherwise repeats them six times a
            # row and the import crawls under coverage.
            start_iso = start.isoformat()
            end_iso = end.isoformat()
            row_key = (emp_key, site_key, start_iso, end_iso)
            if row_key in seen:
                row_errors.append(
                    f"Line {line}: duplicate hours row for "
                    f"{emp or site_name} {start} to {end} "
                    f"(first on line {seen[row_key]})."
                )
            elif row_key in existing_keys:
                row_errors.append(
                    f"Line {line}: hours for {emp or site_name} "
                    f"{start} to {end} are already imported."
                )
            else:
                seen[row_key] = line
                bucket = periods_by_key.setdefault((emp_key, site_key), [])
                for s2, e2end in bucket:
                    if not (end_iso < s2 or start_iso > e2end):
                        row_errors.append(
                            f"Line {line}: period {start} to {end} overlaps "
                            f"hours already recorded for "
                            f"{emp or site_name} ({s2} to {e2end})."
                        )
                        break
                opposite = (
                    worker_periods_by_site if grain == "site" else site_periods_by_site
                ).get(site_key, [])
                for s2, e2end in opposite:
                    if not (end_iso < s2 or start_iso > e2end):
                        supplied = (
                            "a site total" if grain == "site" else "per-worker hours"
                        )
                        recorded = (
                            "per worker" if grain == "site" else "as a site total"
                        )
                        row_errors.append(
                            f"Line {line}: {supplied} for {site_name} "
                            f"{start} to {end} overlaps hours already "
                            f"recorded {recorded} for {site_name} "
                            f"({s2} to {e2end}); the same hours supplied "
                            "in both grains would count twice. Supply "
                            "each site period in one grain only — reverse "
                            "or correct the earlier rows first if this "
                            "file replaces them."
                        )
                        break
                if grain == "worker" and emp and hours is not None and not row_errors:
                    focus = (start, end, hours)
                    known = worker_periods.setdefault(emp_key, [])
                    # No known periods: the row's own hours were
                    # already checked against its period capacity
                    # above, so there is no window to violate.
                    violation = (
                        worker_hours_violation(connected_periods(known, focus))
                        if known
                        else None
                    )
                    if violation is None:
                        known.append(focus)
                    else:
                        w_start, w_end, required_hours, capacity = violation
                        row_errors.append(
                            f"Line {line}: hours for {emp} across all "
                            f"sites total {required_hours} in {w_start} to "
                            f"{w_end}, more than the {capacity} hours "
                            "that period holds (24 hours a day for one "
                            "worker); correct the split between sites "
                            "— nothing was imported from this file."
                        )
                bucket.append((start_iso, end_iso))
        if row_errors:
            errors.extend(row_errors)
        else:
            rows.append(
                {
                    "line": line,
                    "employee_id": emp,
                    "site": site_name,
                    "period_start": cast(date, start).isoformat(),
                    "period_end": cast(date, end).isoformat(),
                    "hours": str(hours),
                }
            )
    return rows, errors, delimiter
