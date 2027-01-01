"""Permit CSV rows: parse and validate.

Split from importing_permits.py by job (direction-2340); moved
verbatim, importing_permits re-exports parse_permits.
"""

import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from datetime import date, datetime, timedelta

from . import clock
from .importing_common import (
    _check_headers,
    _identity_map,
    _read,
    canonical_id,
    ended_by_key,
    identity_key,
)
from .importing_permits import (
    PERMIT_REQUIRED,
    _permit_datetime,
    crane_certificate_error,
)


def parse_permits(
    text: str,
    *,
    existing_ids: Iterable[str],
    crane_expiry: Mapping[str, Sequence[tuple[str, str]]],
    site_names: Iterable[str] = (),
    company_refs: Mapping[str, str] | None = None,
    worker_ids: Iterable[str] = (),
    closed_sites: Mapping[str, str] | None = None,
    opened_sites: Mapping[str, str] | None = None,
    ended_companies: Mapping[str, str] | None = None,
    worker_company_ended: Mapping[str, tuple[str, str]] | None = None,
    hire_dates: Mapping[str, str] | None = None,
    today: date | None = None,
    future_horizon_days: int | None = None,
) -> tuple[list[dict[str, str]], list[str], str]:
    """(rows, errors, delimiter). crane_expiry: worker_id -> the
    (training_date, expiry) interval of each recorded crane-operator
    certificate, for lifting checks: a lift is covered only on a
    date inside one of those intervals.

    permit_id identity is one permit: case, zero-width and NFC/NFD
    variants of an existing or in-file permit_id are the same permit
    and are refused naming the recorded spelling The
    site, company and every worker named must already exist —
    identity variants resolve to the stored spelling, ghosts are
    refused by name, all of them at once. company_refs maps every
    accepted company spelling (name or numeric id) to the stored
    company name. State and closed_at must agree: a closed permit
    needs its closed_at, an unfinished one must not carry one, and
    no closure predates the start — a cancellation may, rain
    calling the work off before it starts, as on the screen.
    closed_sites maps a stored
    site name to its closure date: a permit starting after its
    site closed is refused by name, like plan items, hours and
    inspections after closure, and so is a standing permit
    ending after the closure; one that started before the
    closure and is already closed or cancelled can still be
    recorded. opened_sites maps a stored
    site name to its opening date: a permit starting before its
    site opened is refused by name. ended_companies maps a stored
    company name to its engagement-ended date: a permit starting
    after its company ended is refused by name; one that started
    before the engagement ended can still be recorded. hire_dates
    maps a stored worker id to their hire date: a permit starting
    before a named worker was hired is refused by name; starting
    on the hire date itself stands.
    """
    import re as _re

    from . import rules as _rules

    headers, raw_rows, errors, delimiter, header_line = _read(text)
    if headers is None:
        return [], errors, delimiter
    if not _check_headers(headers, PERMIT_REQUIRED, errors, header_line=header_line):
        return [], errors, delimiter
    if not raw_rows:
        return [], errors or ["The file has a header but no data rows."], delimiter
    pid_by_key, pid_ambiguous = _identity_map(existing_ids)
    site_by_key, site_ambiguous = _identity_map(site_names)
    worker_by_key, worker_ambiguous = _identity_map(worker_ids)
    company_by_key: dict[str, str] = {}
    company_ambiguous: set[str] = set()
    for accepted, stored in (company_refs or {}).items():
        key = identity_key(accepted)
        if key in company_by_key and company_by_key[key] != stored:
            company_ambiguous.add(key)
        else:
            company_by_key[key] = stored
    ended_map = ended_by_key(worker_company_ended)
    rows: list[dict[str, str]] = []
    seen: dict[str, tuple[int, str]] = {}
    for line, row in raw_rows:
        row_errors: list[str] = []

        def err(msg: str, _errors: list[str] = row_errors, _line: int = line) -> None:
            _errors.append(f"Line {_line}: {msg}")

        pid = canonical_id(row["permit_id"])
        if not pid:
            err("permit_id is empty.")
        else:
            key = identity_key(pid)
            if key in pid_ambiguous:
                err(
                    f"permit_id '{row['permit_id']}' matches more "
                    "than one permit already recorded under variant "
                    "spellings — correct the duplicate permits "
                    "first; nothing was guessed."
                )
            elif key in pid_by_key:
                err(
                    f"permit_id '{row['permit_id']}' is the same "
                    f"permit as '{pid_by_key[key]}' already "
                    "recorded — duplicate rejected, totals "
                    "unchanged."
                )
            elif key in seen:
                err(
                    f"permit_id '{row['permit_id']}' is the same "
                    f"permit as '{seen[key][1]}' on line "
                    f"{seen[key][0]} — duplicate rejected, totals "
                    "unchanged."
                )
            else:
                seen[key] = (line, pid)
        # Empty required cells are refused by name, never filled in
        # by the program; every empty field on the row is reported.
        for name in (
            "site",
            "location",
            "company_id",
            "issued_by",
            "workers",
            "controls",
        ):
            if not canonical_id(row[name]).strip():
                err(f"{name} is empty — a permit needs it entered, nothing is assumed.")
        # Same text limits as the other forms and imports: a pasted
        # column shift must not store a hundred-thousand-character
        # controls cell that a closed permit can never correct.
        for name, limit in (
            ("permit_id", 300),
            ("location", 300),
            ("issued_by", 300),
            ("workers", 10000),
            ("controls", 10000),
            ("close_note", 10000),
        ):
            if len(row[name]) > limit:
                err(
                    f"{name} is {len(row[name])} characters; the "
                    f"limit is {limit}. Nothing was stored for "
                    "this permit."
                )
        # Control characters (a pasted binary column shift: NUL,
        # BEL, ESC, DEL) are refused by name like the length
        # limits; a closed permit can never correct them. Tab is
        # ordinary whitespace, and newline/CR are ordinary in the
        # long-text fields entered over several lines.
        for name, allowed in (
            ("permit_id", "\t"),
            ("location", "\t"),
            ("issued_by", "\t"),
            ("workers", "\t\r\n"),
            ("controls", "\t\r\n"),
            ("close_note", "\t\r\n"),
        ):
            for char in row[name]:
                if unicodedata.category(char) == "Cc" and char not in allowed:
                    err(
                        f"{name} contains the control character "
                        f"U+{ord(char):04X} — re-enter it without "
                        "control characters. Nothing was stored "
                        "for this permit."
                    )
                    break
        site = ""
        if canonical_id(row["site"]).strip():
            key = identity_key(row["site"])
            if key in site_ambiguous:
                err(
                    f"site '{row['site']}' matches more than one "
                    "site already recorded under variant spellings "
                    "— correct the duplicate sites first."
                )
            elif key not in site_by_key:
                err(
                    f"site '{row['site']}' is not a site you have "
                    "created. Create it first, or fix the name."
                )
            else:
                site = site_by_key[key]
        company = ""
        if canonical_id(row["company_id"]).strip():
            key = identity_key(row["company_id"])
            if key in company_ambiguous:
                err(
                    f"company_id '{row['company_id']}' matches more "
                    "than one company — enter the company name "
                    "exactly as recorded."
                )
            elif key not in company_by_key:
                err(
                    f"company_id '{row['company_id']}' is not a "
                    "company you have created. Create it first on "
                    "the Companies screen, or fix the name."
                )
            else:
                company = company_by_key[key]
        workers: list[str] = []
        if canonical_id(row["workers"]).strip():
            seen_workers: set[str] = set()
            for entry in row["workers"].split(";"):
                entry = entry.strip()
                if not canonical_id(entry).strip():
                    err(
                        "workers has an empty entry — name every "
                        "worker by ID, separated by ';'."
                    )
                    continue
                key = identity_key(entry)
                if key in seen_workers:
                    err(f"worker '{entry}' is named twice on this permit.")
                elif key in worker_ambiguous:
                    err(
                        f"worker '{entry}' matches more than one "
                        "worker already recorded under variant "
                        "spellings — correct the duplicate workers "
                        "first."
                    )
                elif key not in worker_by_key:
                    err(
                        f"worker '{entry}' is not a worker you have "
                        "recorded. Add them to the roster first, "
                        "or fix the ID."
                    )
                else:
                    seen_workers.add(key)
                    workers.append(worker_by_key[key])
        if row["type"] not in _rules.PERMIT_TYPES:
            err(
                f"type '{row['type']}' is not one of "
                + ", ".join(_rules.PERMIT_TYPES)
                + "."
            )
        starts = _permit_datetime(row["starts_at"], "starts_at", err)
        ends = _permit_datetime(row["ends_at"], "ends_at", err)
        company_ended = (ended_companies or {}).get(company, "")
        if (
            company
            and starts is not None
            and company_ended
            and starts.date().isoformat() > company_ended
        ):
            err(
                f"company '{company}' ended {company_ended}; a "
                f"permit starting {row['starts_at']} for a company "
                "whose engagement has ended is refused — reopen "
                "its engagement on the Companies screen first if "
                "that ending was wrong. Nothing was saved."
            )
        if starts is not None:
            for worker in workers:
                ended_pair = ended_map.get(identity_key(worker))
                if ended_pair and starts.date().isoformat() > ended_pair[1]:
                    err(
                        f"worker {worker} belongs to company "
                        f"'{ended_pair[0]}', which ended "
                        f"{ended_pair[1]}; a permit starting "
                        f"{row['starts_at']} naming them is "
                        "refused — reopen its engagement on the "
                        "Companies screen first if that ending "
                        "was wrong. Nothing was saved."
                    )
        if starts is not None:
            for worker in workers:
                hire = (hire_dates or {}).get(worker, "")
                if hire and starts.date().isoformat() < hire:
                    err(
                        f"worker {worker} was hired {hire}; a permit "
                        f"starting {row['starts_at']} naming them "
                        "starts before they were hired and is "
                        "refused — correct the hire date or the "
                        "permit start first if either was wrong. "
                        "Nothing was saved."
                    )
        site_opened = (opened_sites or {}).get(site, "")
        if (
            site
            and starts is not None
            and site_opened
            and starts.date().isoformat() < site_opened
        ):
            err(
                f"site '{site}' opened {site_opened}; a "
                f"permit starting {row['starts_at']} before the "
                "site opened is refused — correct the site's "
                "opening date first if that date was wrong. "
                "Nothing was saved."
            )
        site_closed = (closed_sites or {}).get(site, "")
        if (
            site
            and starts is not None
            and site_closed
            and starts.date().isoformat() > site_closed
        ):
            err(
                f"site '{site}' is closed ({site_closed}); a "
                f"permit starting {row['starts_at']} at a closed "
                "establishment is refused — reopen the site "
                "first if that closure was wrong. Nothing was "
                "saved."
            )
        if starts is not None and ends is not None and ends <= starts:
            err(f"ends_at {row['ends_at']} is not after starts_at {row['starts_at']}.")
        # A wrong year (2099 for 2029) would read valid for decades
        # and never flag expired-unclosed. Same ten-year typo horizon
        # as training_date; no OSHA validity period is claimed.
        horizon = (today or clock.today()) + timedelta(days=3660)
        if starts is not None and starts.date() > horizon:
            err(
                f"starts_at {row['starts_at']} is more than ten years "
                f"ahead (after {horizon}), so this cannot be the "
                "permit's actual start — check the year, nothing "
                "was saved."
            )
        if (
            starts is not None
            and ends is not None
            and ends - starts > timedelta(days=3660)
        ):
            err(
                f"ends_at {row['ends_at']} is more than ten years "
                f"after starts_at {row['starts_at']} — a permit "
                "window that long is a likely wrong year and would "
                "never flag expired; check the year, nothing was "
                "saved."
            )
        state = row["state"]
        if state == "expired_unclosed":
            state = "open"  # derived from ends_at, never stored
        if state not in _rules.PERMIT_STATES:
            err(f"state '{row['state']}' is not a permit state.")
            state = ""
        if (
            site
            and ends is not None
            and site_closed
            and state in ("issued", "open", "suspended")
            and ends.date().isoformat() > site_closed
        ):
            # Same rule as extending: a standing permit ending
            # after its site closed would authorize work after
            # the establishment closed, however it was entered.
            # Ending on the closure day itself stands, and a
            # closed or cancelled permit that started before the
            # closure still records as history.
            err(
                f"site '{site}' is closed ({site_closed}); a "
                f"standing permit ending {row['ends_at']} would "
                "authorize work after the establishment closed "
                "— reopen the site first if that closure was "
                "wrong. Nothing was saved."
            )
        closed = None
        if row["closed_at"].strip():
            closed = _permit_datetime(row["closed_at"], "closed_at", err)
        if state == "closed" and not row["closed_at"].strip():
            err(
                "state is closed but closed_at is empty — enter "
                "the actual closed-at date-time, or record the "
                "permit open until it is closed."
            )
        if (
            state in ("draft", "issued", "open", "suspended")
            and row["closed_at"].strip()
        ):
            err(
                f"state is {state} but closed_at is "
                f"'{row['closed_at']}' — an unfinished permit "
                "carries no closed_at; clear it, or record the "
                "permit closed."
            )
        if (
            closed is not None
            and starts is not None
            and closed < starts
            and state not in ("cancelled", "cancelled_retained")
        ):
            # Closing before the permit starts is a wrong time;
            # cancelling before the start stays legitimate (rain
            # called the work off), as the screen cancel records.
            err(
                f"closed_at {row['closed_at']} is before "
                f"starts_at {row['starts_at']} — a permit cannot "
                "close before it starts."
            )
        # A closed_at is an actual closure time, refused far
        # ahead only past the future-date horizon the user chose
        # in Settings, like the screen close. Not an OSHA
        # deadline.
        if (
            closed is not None
            and future_horizon_days is not None
            and (closed.date() - (today or clock.today())).days > future_horizon_days
        ):
            err(
                f"closed_at {row['closed_at']} is more than "
                f"{future_horizon_days} days ahead, the "
                "future-date horizon you chose in Settings, "
                "so this "
                "cannot be the permit's actual closure — check "
                "the year, nothing was saved."
            )
        controls = row["controls"].lower()
        if row["type"] == "confined_space" and not _re.search(
            r"attendant\s+(?!named\b)\S", controls
        ):
            err(
                "confined-space permit names no attendant (1926.1204(f), 1926.1206(f))."
            )
        if row["type"] == "hot_work" and closed is not None and starts is not None:
            m = _re.search(r"fire watch ends (\d{2}):(\d{2})", controls)
            if m:
                from datetime import time as _time

                hour, minute = int(m.group(1)), int(m.group(2))
                if hour > 23 or minute > 59:
                    err(
                        f"fire watch ends {m.group(1)}:{m.group(2)} "
                        "is not a time of day — enter the actual "
                        "fire-watch end time, nothing was saved."
                    )
                else:
                    watch_end = datetime.combine(starts.date(), _time(hour, minute))
                    if closed < watch_end:
                        err(
                            f"closed {row['closed_at']} before fire "
                            f"watch ends {m.group(1)}:{m.group(2)}."
                        )
        if (
            row["type"] == "lifting"
            and state in ("draft", "issued", "open", "suspended")
            and starts is not None
            and ends is not None
        ):
            # The certificate must cover every day of the permit
            # window, not only the start day: a permit ending
            # after the expiry would authorize the operator on
            # the uncovered days.
            for worker in workers:
                intervals = crane_expiry.get(worker)
                if not intervals:
                    continue
                problem = crane_certificate_error(
                    intervals,
                    starts.date().isoformat(),
                    ends.date().isoformat(),
                )
                if problem:
                    err(problem)
                    break
        if row_errors:
            errors.extend(row_errors)
            continue
        rows.append(
            dict(
                row,
                permit_id=pid,
                site=site,
                company_id=company,
                workers=";".join(workers),
                state=state,
            )
        )
    return (rows if not errors else []), errors, delimiter
