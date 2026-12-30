"""Training-record CSV import parsing and validation."""

import unicodedata
from collections.abc import Iterable, Mapping
from datetime import date
from typing import cast

from . import clock
from .importing_common import (
    _check_headers,
    _identity_map,
    _read,
    canonical_id,
    ended_by_key,
    identity_key,
    parse_date,
)

TRAINING_REQUIRED = [
    "record_id",
    "worker_id",
    "topic",
    "standard",
    "training_date",
    "trainer_or_evaluator",
    "expiry_kind",
    "expiry_or_review_date",
    "trigger_event",
    "trigger_date",
    "evidence",
]


def parse_training(
    text: str,
    *,
    worker_ids: Iterable[str],
    existing_ids: Iterable[str],
    slash_format: str | None,
    today: date | None = None,
    worker_company_ended: Mapping[str, tuple[str, str]] | None = None,
) -> tuple[list[dict[str, str]], list[str], str]:
    """(rows, errors, delimiter); every error at once, line-numbered.

    record_id identity is one record: case, zero-width and NFC/NFD
    variants of an existing or in-file record_id are the same record
    and are refused naming the recorded spelling.
    Topic/standard are stored canonical (NFC, zero-width removed) so
    a renewal spelled with a zero-width character still supersedes.
    Kind and dates must agree: a calendar/card/owner-review record
    needs its expiry/review date (empty would read current forever),
    a trigger record carries no expiry date, a trigger event and its
    date go together, and no trigger predates the training.
    """
    from datetime import timedelta as _td

    from . import rules as _rules

    headers, raw_rows, errors, delimiter, header_line = _read(text)
    if headers is None:
        return [], errors, delimiter
    if not _check_headers(headers, TRAINING_REQUIRED, errors, header_line=header_line):
        return [], errors, delimiter
    if not raw_rows:
        return [], errors or ["The file has a header but no data rows."], delimiter
    # A training dated far in the future (2099) is a typo, not a
    # record; near-future planned/simulated dates stay importable.
    # Compared as a difference: building today + 3660 days would
    # overflow the calendar for a today near year 9999.
    judged = today or clock.today()
    rows: list[dict[str, str]] = []
    seen: dict[str, tuple[int, str]] = {}
    _by_key, _ambiguous = _identity_map(worker_ids)
    _rid_by_key, _rid_ambiguous = _identity_map(existing_ids)
    ended_map = ended_by_key(worker_company_ended)
    for line, row in raw_rows:
        row_errors: list[str] = []

        def err(msg: str, _errors: list[str] = row_errors, _line: int = line) -> None:
            _errors.append(f"Line {_line}: {msg}")

        rid = canonical_id(row["record_id"])
        if not rid:
            err("record_id is empty.")
        else:
            key = identity_key(rid)
            if key in _rid_ambiguous:
                err(
                    f"record_id '{row['record_id']}' matches more "
                    "than one record already recorded under variant "
                    "spellings — withdraw the duplicate records "
                    "first; nothing was guessed."
                )
            elif key in _rid_by_key:
                err(
                    f"record_id '{row['record_id']}' is the same "
                    f"record as '{_rid_by_key[key]}' already "
                    "recorded — duplicate rejected, totals "
                    "unchanged."
                )
            elif key in seen:
                err(
                    f"record_id '{row['record_id']}' is the same "
                    f"record as '{seen[key][1]}' on line "
                    f"{seen[key][0]} — duplicate rejected, totals "
                    "unchanged."
                )
            else:
                seen[key] = (line, rid)
        for field, limit in (
            ("record_id", 300),
            ("topic", 300),
            ("standard", 300),
            ("trainer_or_evaluator", 300),
            ("trigger_event", 10000),
            ("evidence", 10000),
        ):
            if len(row[field]) > limit:
                err(
                    f"{field} is {len(row[field])} characters; the "
                    f"limit is {limit}. Nothing was imported from "
                    "this row."
                )
        # A control character (NUL, ESC, …) is a pasted binary
        # column shift, not text: refuse the row naming the field
        # and code rather than freeze the bytes into the record
        # and split record_id identity. Tab is whitespace and
        # stays; newline/CR stay in the long-text fields, where a
        # quoted CSV field legitimately spans lines.
        for field, long_text in (
            ("record_id", False),
            ("topic", False),
            ("standard", False),
            ("trainer_or_evaluator", False),
            ("trigger_event", True),
            ("evidence", True),
        ):
            allowed = "\t\r\n" if long_text else "\t"
            bad = next(
                (
                    ch
                    for ch in row[field]
                    if ch not in allowed and unicodedata.category(ch) == "Cc"
                ),
                None,
            )
            if bad is not None:
                err(
                    f"{field} contains control character "
                    f"U+{ord(bad):04X}; nothing was imported "
                    "from this row."
                )
        for field in ("topic", "standard", "trainer_or_evaluator", "evidence"):
            if not canonical_id(row[field]).strip():
                err(f"{field} is empty.")
        worker_id = ""
        if not row["worker_id"]:
            err("worker_id is empty.")
        elif identity_key(row["worker_id"]) in _ambiguous:
            err(
                f"worker_id '{row['worker_id']}' matches more than "
                "one worker already recorded under variant spellings "
                "— correct the duplicate workers first."
            )
        elif identity_key(row["worker_id"]) not in _by_key:
            err(f"unknown worker {row['worker_id']}.")
        else:
            worker_id = _by_key[identity_key(row["worker_id"])]
        trained = parse_date(row["training_date"], slash_format)
        if trained is None:
            err(
                f"training_date '{row['training_date']}' is not a "
                "valid date in the chosen format — never "
                "reinterpreted."
            )
        elif (trained - judged).days > 3660:
            err(
                f"training_date {trained} is more than ten years "
                f"in the future (after {judged + _td(days=3660)}), "
                "so this cannot "
                "be a record of training already done — check the "
                "year."
            )
        if worker_id and trained is not None:
            ended_pair = ended_map.get(identity_key(worker_id))
            if ended_pair and trained.isoformat() > ended_pair[1]:
                err(
                    f"training_date {trained} for {worker_id} is "
                    f"after {ended_pair[1]}, when their company "
                    f"'{ended_pair[0]}' ended its engagement — "
                    "training after that date would put work on a "
                    "company no longer engaged. Correct the date, "
                    "or reopen the engagement on the Companies "
                    "screen first if that ending was wrong; "
                    "nothing was imported from this row."
                )
        kind = row["expiry_kind"]
        if kind not in _rules.EXPIRY_KINDS:
            err(
                f"expiry_kind '{kind}' is not one of "
                + ", ".join(_rules.EXPIRY_KINDS)
                + "."
            )
            kind = ""
        expiry = None
        if row["expiry_or_review_date"]:
            expiry = parse_date(row["expiry_or_review_date"], slash_format)
            if expiry is None:
                err(
                    "expiry_or_review_date "
                    f"'{row['expiry_or_review_date']}' is not a "
                    "valid date in the chosen format."
                )
        if kind == "trigger" and row["expiry_or_review_date"]:
            err(
                f"expiry_kind trigger carries no expiry date, but "
                f"expiry_or_review_date is "
                f"'{row['expiry_or_review_date']}' — clear it, or "
                "relabel the record osha_calendar, card_expiry or "
                "owner_review if that date is a real expiry."
            )
        if (
            kind in ("osha_calendar", "card_expiry", "owner_review")
            and not row["expiry_or_review_date"]
        ):
            err(
                f"expiry_kind {kind} needs an "
                "expiry_or_review_date; empty would read current "
                "forever and never alert — enter the date, or "
                "relabel as trigger if retraining is event-driven."
            )
        if kind == "osha_calendar" and any(
            canonical_id(row["standard"]).startswith(s)
            for s in _rules.NO_PERIOD_STANDARDS
        ):
            err(
                f"{row['standard']} sets no calendar period, so an "
                "OSHA expiry cannot be claimed for it — relabel as "
                "owner_review, card_expiry or trigger."
            )
        if expiry is not None and trained is not None and expiry < trained:
            err(f"expiry {expiry} is before training date {trained}.")
        if (
            expiry is not None
            and trained is not None
            and (expiry - trained).days > 3660
        ):
            # A wrong-year expiry (2099 for 2029) reads current for
            # decades and the expired/expiring alert never fires —
            # the same silent defeat as an empty expiry. Cited
            # calendar periods are shorter (crane 5 years, forklift
            # 3, respirator annual); this is a typo guard, not an
            # OSHA validity period. Compared as a difference:
            # trained + 3660 days overflows for a year-9999 typo,
            # which must be refused by name, not crash the import.
            err(
                f"expiry_or_review_date {expiry} is more than 3660 "
                f"days after training date {trained} (after "
                f"{trained + _td(days=3660)}), so this cannot be "
                "the expiry of that training — check the year. "
                "Nothing was imported from this row."
            )
        trigger = None
        if row["trigger_date"]:
            trigger = parse_date(row["trigger_date"], slash_format)
            if trigger is None:
                err(
                    f"trigger_date '{row['trigger_date']}' is not a "
                    "valid date in the chosen format."
                )
        if bool(row["trigger_event"]) != bool(row["trigger_date"]):
            err(
                "trigger_event and trigger_date go together: enter "
                "both the event and the date it happened, or leave "
                "both empty."
            )
        if trigger is not None and trained is not None and trigger < trained:
            err(
                f"trigger_date {trigger} is before training date "
                f"{trained} — a retraining trigger cannot predate "
                "the training it follows."
            )
        if trigger is not None and trigger > judged:
            # The trigger is an event that happened; dated tomorrow
            # (the one-day typo) it would read trigger-due before
            # the event exists.
            err(
                f"trigger_date {trigger} is after today "
                f"({judged}) — a retraining trigger is an event "
                "that happened, so it cannot be dated in the "
                "future. Correct the date; nothing was imported "
                "from this row."
            )
        if row_errors:
            errors.extend(row_errors)
            continue
        rows.append(
            {
                "record_id": rid,
                "worker_id": worker_id,
                "topic": canonical_id(row["topic"]),
                "standard": canonical_id(row["standard"]),
                "training_date": cast(date, trained).isoformat(),
                "trainer_or_evaluator": canonical_id(row["trainer_or_evaluator"]),
                "expiry_kind": kind,
                "expiry_or_review_date": expiry.isoformat() if expiry else "",
                "trigger_event": canonical_id(row["trigger_event"]),
                "trigger_date": trigger.isoformat() if trigger else "",
                "evidence": row["evidence"],
            }
        )
    return (rows if not errors else []), errors, delimiter
