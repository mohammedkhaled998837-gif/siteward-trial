"""Shared page helpers."""

import sqlite3
import unicodedata
from collections.abc import Iterable, Mapping
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from ..importing_common import identity_key
from .multipart import (
    Fields,
    Files,
    _decode_strict,
    _photo_content_type,
    _whole_photo,
    parse_multipart,
)
from .page_render import CSS as CSS
from .page_render import esc as esc
from .page_render import page as page

__all__ = [
    "Fields",
    "Files",
    "_decode_strict",
    "_photo_content_type",
    "_whole_photo",
    "parse_multipart",
]

# Shared shapes for the local web UI.
Connection = sqlite3.Connection
Row = sqlite3.Row
Response = tuple[str, list[tuple[str, str]], bytes]


def median_value(values: list[int]) -> Decimal | None:
    """Median of the entered values, or undefined when none.

    The middle value, or the mean of the two middle values for
    an even count (NIST/SEMATECH e-Handbook of Statistical
    Methods, section 1.3.5.1,
    https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm).
    No value is undefined, never zero. This is the one median
    calculation; the hazard, follow-up and drill pages name
    what they count and call it.
    """
    if not values:
        return None
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return Decimal(ordered[middle])
    return (Decimal(ordered[middle - 1]) + Decimal(ordered[middle])) / 2


MOMENT_FMT = "%Y-%m-%d %H:%M"


def moment(value: str) -> datetime | None:
    try:
        parsed = datetime.strptime(value, MOMENT_FMT)
    except ValueError:
        return None
    return parsed if parsed.strftime(MOMENT_FMT) == value else None


def parse_moment(value: str) -> datetime | None:
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        return None
    if moment.tzinfo is not None or moment.second or moment.microsecond:
        return None
    return moment


def fmt_moment(moment: datetime) -> str:
    return moment.strftime(MOMENT_FMT)


def reason_actor_form(form: str, title: str, fields: tuple[str, ...]) -> str:
    """Card form over the reason/actor/event_date fields, labelled
    exactly as the registers that use it have always labelled them."""
    labels = {
        "reason": "Reason",
        "actor": "Actor",
        "event_date": "Date (YYYY-MM-DD)",
    }
    inputs = "".join(f"<label>{labels[k]}</label><input name='{k}'>" for k in fields)
    return (
        f"<form method='post' class='card'><h2>{title}</h2>"
        f"<input type='hidden' name='form' value='{form}'>"
        + inputs
        + f"<button>{title}</button></form>"
    )


def interval_days_errors(
    value: str, start_date: str, field: str, due_label: str, scope: str
) -> list[str]:
    """Refusal for a manager-entered interval in days, or [].

    The interval must be a whole number of days of at least 1 and
    must not put the due date (start_date plus the interval) past
    any date that can be shown. ``field``, ``due_label`` and
    ``scope`` carry each register's exact refusal wording; nothing
    is preselected, so there is no default interval to fall back on.
    """
    # Decimal digits in any script count (Arabic-Indic one is
    # one day), so zero must be recognised in every script too:
    # stripping only ASCII "0" let an Arabic-Indic zero through
    # as an interval of at least 1. Superscripts are digits but
    # not decimal, and int() cannot read them.
    significant = (
        "".join(str(unicodedata.decimal(ch)) for ch in value).lstrip("0")
        if value.isdecimal()
        else ""
    )
    if not significant:
        return [
            (
                f"{field} '{value}' is not a whole "
                "number of days of at least 1; enter the interval "
                f"your site uses{scope} — none is preselected."
            )
        ]
    if len(significant) > 7:
        return [
            (
                f"{field} '{value}' puts the "
                f"{due_label} past any date that can be "
                "shown; enter the interval your site uses."
            )
        ]
    try:
        start = date.fromisoformat(start_date)
    except ValueError:
        # The start date carries its own refusal from the caller;
        # a whole interval of at least 1 is not refused twice.
        return []
    try:
        start + timedelta(days=int(significant))
    except OverflowError:
        return [
            (
                f"{field} '{value}' puts the "
                f"{due_label} past any date that can be "
                "shown; enter the interval your site uses."
            )
        ]
    return []


def written_whole_value(value: str) -> int:
    """Written whole number as a value, after its own refusal check.

    Decimal digits in any script count and leading zeros in any
    script are padding, not size: 5000 zeros before 30 is 30,
    which int() on the written text cannot read.
    """
    significant = (
        "".join(str(unicodedata.decimal(ch)) for ch in value).lstrip("0")
        if value.isdecimal()
        else ""
    )
    if len(significant) > 18:
        # Past every interval limit; callers that store the value
        # reach here only after their refusal check refused it,
        # and int() cannot read thousands of digits anyway.
        return 10**18
    return int(significant or "0")


def interval_days_value(value: str) -> int:
    """Written interval days as a number, after interval_days_errors."""
    return written_whole_value(value)


def written_id_value(text: str) -> int | None:
    """Written record id as a number, or None when it names none.

    Leading zeros in any decimal digit script are padding, not
    size, so they are stripped before converting; more than 18
    significant digits, or a digit-like character that is not a
    decimal digit, names no record instead of crashing int().
    """
    if not text or not text.isdecimal():
        return None
    significant = "".join(str(unicodedata.decimal(ch)) for ch in text).lstrip("0")
    if len(significant) > 18:
        return None
    return int(significant or "0")


def site_id_error(conn: Connection, site_id: str) -> str:
    """'' when site_id names a recorded site, else the refusal naming
    it. A written id that is not plain ASCII digits of at most 18
    characters names no site, so it is refused the same way instead
    of crashing on int() or a huge lookup."""
    site = None
    if site_id.isascii() and site_id.isdigit() and len(site_id) <= 18:
        site = conn.execute(
            "SELECT * FROM sites WHERE id=?", (int(site_id),)
        ).fetchone()
    if site is None:
        return f"site_id '{site_id}' is not a recorded site."
    return ""


def recorded_site(conn: Connection, site_id: str) -> tuple[Row | None, str]:
    """(site row, '') when the written site_id names a recorded site,
    else (None, the refusal naming it). The written id is looked up
    exactly as written, as the nine create forms that share this
    always did, so every written form they accepted still names the
    same site and every other is refused with the same words."""
    site = conn.execute("SELECT * FROM sites WHERE id=?", (site_id,)).fetchone()
    if site is None:
        return None, f"site_id '{site_id}' is not a recorded site."
    return site, ""


def duplicate_id_error(
    conn: Connection,
    table: str,
    column: str,
    value: str,
    label: str,
    noun: str,
    verb: str = "recorded",
    extra: str = "",
) -> str:
    """'' when value is empty or no row in table already carries it
    in column, else the refusal naming the recorded spelling:
    "<label> '<id>' is already recorded; the same <noun> is not
    <verb> twice.<extra>". Sameness is by identity_key, so an ID
    respelled with different case or spacing is the same record,
    never a second one splitting its history. Table and column
    are the calling register's own names, never anything the
    user wrote."""
    if not value:
        return ""
    wanted = identity_key(value)
    existing = next(
        (
            row
            for row in conn.execute(f"SELECT {column} FROM {table}")
            if identity_key(str(row[column])) == wanted
        ),
        None,
    )
    if existing is None:
        return ""
    return (
        f"{label} '{existing[column]}' is already recorded; "
        f"the same {noun} is not {verb} twice.{extra}"
    )


def worker_company_ended(conn: Connection) -> dict[str, tuple[str, str]]:
    """employee_id -> (company name, ended date) for workers whose
    company's engagement has ended, so new work dated after the
    end can be refused by name wherever it names them."""
    return {
        r["employee_id"]: (r["name"], r["ended_date"])
        for r in conn.execute(
            "SELECT w.employee_id, c.name, c.ended_date "
            "FROM workers w JOIN companies c "
            "ON c.id=w.company_id "
            "WHERE c.ended_date<>''"
        )
    }


def ended_company_worker_error(
    conn: Connection, worker: Row | None, event_date: str, action: str
) -> str:
    """'' when work on event_date may name this worker, else the
    refusal naming the worker, their company and the date its
    engagement ended. Work on the ended date itself stands, as
    it does for hours, training, permits and incidents; only
    work dated after the end would put new work on a company
    no longer engaged."""
    if worker is None or not event_date or not worker["company_id"]:
        return ""
    company = conn.execute(
        "SELECT name, ended_date FROM companies WHERE id=?",
        (worker["company_id"],),
    ).fetchone()
    if (
        company is None
        or not company["ended_date"]
        or event_date <= company["ended_date"]
    ):
        return ""
    return (
        f"{worker['full_name']} ({worker['employee_id']}) belongs "
        f"to company '{company['name']}', which ended "
        f"{company['ended_date']}; {action} is refused — reopen "
        "its engagement on the Companies screen first if that "
        "ending was wrong. Nothing was saved."
    )


def before_hire_worker_error(worker: Row | None, event_date: str, action: str) -> str:
    """'' when work on event_date may name this worker, else the
    refusal naming the worker and both dates. A blank hire date
    is unknown, not a refusal, and work on the hire day itself
    stands, as at the PPE and equipment doors; only work dated
    before the hire would put the worker on site before they
    were employed."""
    if worker is None or not event_date:
        return ""
    hire_date = str(worker["hire_date"] or "")
    if not hire_date or event_date >= hire_date:
        return ""
    return (
        f"{action} dated {event_date} is before "
        f"{worker['full_name']} ({worker['employee_id']}) was "
        f"hired on {hire_date}; work is not scheduled for a "
        "worker before their hire date — check the date or "
        "the worker. Nothing was saved."
    )


def field_changes(
    old: Mapping[str, Any],
    new: Mapping[str, Any],
    keys: Iterable[str] | None = None,
) -> list[str]:
    """'field old -> new' for every field whose value changed."""
    changes = []
    for key in keys if keys is not None else new:
        try:
            old_value = old[key]
        except (KeyError, IndexError, TypeError):
            old_value = None
        if str("" if old_value is None else old_value) != str(
            "" if new[key] is None else new[key]
        ):
            changes.append(f"{key} {old_value} -> {new[key]}")
    return changes


class PageMixin:
    """Shared signatures every page mixin may rely on.

    SitewardApp combines the mixins; AppHelpersMixin provides the
    implementations declared here.
    """

    today_fn: Any
    _csrf: str
    # Address-parameter errors the router collected for this
    # page (web.py AddressParams with collect=True), in order.
    _address_errors: list[str]

    def html(self, title: str, body: str, status: str = "200 OK") -> Response:
        raise NotImplementedError

    def redirect(self, location: str) -> Response:
        raise NotImplementedError

    def download(self, filename: str, text: str) -> Response:
        raise NotImplementedError

    def setup_warnings(self, conn: Connection) -> str:
        raise NotImplementedError

    def site_options(
        self,
        conn: Connection,
        selected: object = "",
        include_all: bool = False,
        choose: bool = False,
    ) -> str:
        raise NotImplementedError

    def company_options(self, conn: Connection, selected: object = "") -> str:
        raise NotImplementedError

    def errors_block(self, errors: Iterable[object]) -> str:
        raise NotImplementedError

    @staticmethod
    def valid_date(value: object) -> bool:
        raise NotImplementedError

    def lifecycle_error(self, site: Row | None, on_date: str, what: str) -> str:
        raise NotImplementedError

    @staticmethod
    def round_read_only(insp: Row) -> bool:
        raise NotImplementedError

    def round_refusal(self, insp: Row) -> Response:
        raise NotImplementedError

    def log_site_ids(self, conn: Connection, site: Row) -> tuple[Row | None, list[Row]]:
        raise NotImplementedError

    def log_cases(self, conn: Connection, start: str, end: str, site: Row) -> list[Row]:
        raise NotImplementedError

    def shared_log_refusal(
        self, conn: Connection, site: Row, year: object, what: str
    ) -> Response:
        raise NotImplementedError

    def find_duplicate_action(
        self,
        conn: Connection,
        title: str,
        owner: str,
        site_id: object,
        due_date: str,
        exclude_id: object = None,
    ) -> Row | None:
        raise NotImplementedError

    def site_target(
        self, conn: Connection, fields: Fields, errors: list[str]
    ) -> Row | None:
        raise NotImplementedError

    def _shared_log_dependents(
        self, conn: Connection, site_id: object, site_name: str
    ) -> list[str]:
        raise NotImplementedError

    def future_event_date_error(
        self, event_date: str, field: str = "event_date"
    ) -> str | None:
        # A withdrawal, restore or correction has already happened:
        # dated after today (one day late is the usual typo) it is
        # refused naming the date and today, so the record does not
        # leave or rejoin the counts before the event exists.
        if event_date and self.valid_date(event_date):
            today = self.today_fn()
            if date.fromisoformat(event_date) > today:
                return (
                    f"{field} {event_date} is after today ({today}); "
                    "it has already happened and cannot be dated in "
                    "the future. Nothing was saved."
                )
        return None

    def _withdraw_fields(
        self, f: Fields, middle_errors: Iterable[str] = ()
    ) -> tuple[str, str, str, list[str]]:
        reason = f.get("reason", "").strip()
        actor = f.get("actor", "").strip()
        event_date = f.get("event_date", "").strip()
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k, v in (
                ("reason", reason),
                ("actor", actor),
                ("event_date", event_date),
            )
            if not v
        ]
        errors += middle_errors
        if event_date and not self.valid_date(event_date):
            errors.append(f"event_date '{event_date}' is not a valid YYYY-MM-DD date.")
        future = self.future_event_date_error(event_date)
        if future:
            errors.append(future)
        return reason, actor, event_date, errors
