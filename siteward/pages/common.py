"""Shared page helpers."""

import html
import re
import secrets
import sqlite3
import unicodedata
from collections.abc import Iterable, Mapping
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from .multipart import (
    Fields,
    Files,
    _decode_strict,
    _photo_content_type,
    _whole_photo,
    parse_multipart,
)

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

CSS = """
body{font-family:system-ui,sans-serif;margin:0;color:#1c2733;background:#f6f7f8}
header{background:#14406b;color:#fff;padding:.7rem 1rem}
header a{color:#fff;margin-right:1rem;text-decoration:none}
header b{font-size:1.2rem;margin-right:1.5rem}
main{max-width:1100px;margin:1rem auto;padding:0 1rem 3rem}
.card{background:#fff;border:1px solid 
#d8dee4;border-radius:8px;padding:1rem;margin:1rem 0}
table{border-collapse:collapse;width:100%;margin:.5rem 0}
th,td{border:1px solid #d8dee4;padding:.35rem .5rem;text-align:left;vertical-align:top}
th{background:#eef2f6}
label{display:block;margin:.6rem 0 .2rem;font-weight:600}
input,select,textarea{width:100%;padding:.45rem;border:1px solid 
#b9c4cf;border-radius:4px;box-sizing:border-box}
input[type=checkbox],input[type=radio]{width:auto}
button{background:#14406b;color:#fff;border:0;border-radius:4px;padding:.55rem 
1.1rem;cursor:pointer;margin-top:.8rem}
.err{background:#fdecec;border:1px solid #d66;padding:.8rem;border-radius:8px}
.ok{background:#e8f5e9;border:1px solid #7a7;padding:.8rem;border-radius:8px}
.warn{background:#fff7e0;border:1px solid #d9b64a;padding:.8rem;border-radius:8px}
.overdue{color:#b00020;font-weight:700}
.small{color:#556;font-size:.9rem}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:1rem}
img.photo{max-width:320px;border:1px solid #ccc;border-radius:6px}
@media print{header,form,.noprint{display:none}
body{background:#fff}main{max-width:none}}
"""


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


def esc(value: object) -> str:
    return html.escape("" if value is None else str(value), quote=True)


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
    in column (compared case-insensitively, as every create form
    sharing this always did), else the refusal naming the recorded
    spelling: "<label> '<id>' is already recorded; the same <noun>
    is not <verb> twice.<extra>". Table and column are the calling
    register's own names, never anything the user wrote; the value
    itself is bound as a parameter."""
    if not value:
        return ""
    existing = conn.execute(
        f"SELECT {column} FROM {table} WHERE lower({column})=lower(?)",
        (value,),
    ).fetchone()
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


def page(title: str, body: str, csrf_token: str = "") -> bytes:
    if csrf_token:
        # Every rendered POST form also carries its own one-time
        # submit token: resubmitting the same page (refresh, back
        # button, double click) is refused by name instead of
        # recording twice. A fresh rendering gets a fresh token.
        def _form_fields(match: re.Match[str]) -> str:
            return (
                match.group(1)
                + '<input type="hidden" name="csrf_token" value="'
                + csrf_token
                + '"><input type="hidden" name="submit_token" value="'
                + secrets.token_hex(16)
                + '">'
            )

        body = re.sub(
            r"(<form\b[^>]*method=['\"]post['\"][^>]*>)",
            _form_fields,
            body,
            flags=re.I,
        )
    nav = "".join(
        f'<a href="{href}">{label}</a>'
        for href, label in [
            ("/", "Today"),
            ("/import", "Import"),
            ("/import-board", "Import board"),
            ("/pending-board", "Pending-import board"),
            ("/readings-board", "Readings board"),
            ("/air-tester-board", "Air tester board"),
            ("/workers", "Workers"),
            ("/worker-board", "Worker board"),
            ("/companies", "Companies"),
            ("/company-board", "Company board"),
            ("/inspections", "Inspections"),
            ("/inspection-board", "Inspection board"),
            ("/submitter-board", "Submitter board"),
            ("/returner-board", "Returner board"),
            ("/decision-board", "Decision board"),
            ("/plan", "Inspection plan"),
            ("/plan-board", "Plan board"),
            ("/completer-board", "Completer board"),
            ("/actions", "Actions"),
            ("/action-board", "Action board"),
            ("/owner-board", "Owner board"),
            ("/verifier-board", "Verifier board"),
            ("/action-history-board", "Action history board"),
            ("/hazards", "Near misses &amp; hazards"),
            ("/hazard-board", "Hazard board"),
            ("/incidents", "Injuries &amp; illnesses"),
            ("/training", "Training"),
            ("/training-matrix", "Training matrix"),
            ("/matrix-board", "Matrix board"),
            ("/toolbox", "Toolbox talks"),
            ("/toolbox-board", "Toolbox board"),
            ("/permits", "Permits"),
            ("/permit-board", "Permit board"),
            ("/permit-events-board", "Permit events board"),
            ("/fire-watch", "Fire watch"),
            ("/fire-watch-board", "Fire-watch board"),
            ("/fire-watch-checker-board", "Fire-watch checker board"),
            ("/watcher-board", "Watcher board"),
            ("/equipment", "Equipment"),
            ("/equipment-board", "Equipment board"),
            ("/equipment-kind-board", "Equipment kind board"),
            ("/ladders", "Ladders"),
            ("/ladder-board", "Ladder board"),
            ("/jha", "Job hazard analyses"),
            ("/jha-board", "JHA board"),
            ("/reviewer-board", "Reviewer board"),
            ("/reviser-board", "Reviser board"),
            ("/signer-board", "Signer board"),
            ("/jha-history-board", "JHA history board"),
            ("/preparer-board", "Preparer board"),
            ("/chemicals", "Chemicals &amp; SDS"),
            ("/chemical-board", "Chemical storage board"),
            ("/sds-board", "SDS access board"),
            ("/label-board", "Container label board"),
            ("/committee", "Safety committee"),
            ("/committee-board", "Committee board"),
            ("/committee-decisions-board", "Committee decisions board"),
            ("/chair-board", "Chair board"),
            ("/drills", "Emergency drills"),
            ("/drill-board", "Drill board"),
            ("/scenario-board", "Scenario board"),
            ("/emergency-card", "Emergency contacts"),
            ("/emergency-board", "Emergency board"),
            ("/subcontractor-orientation", "Subcontractor orientation"),
            ("/orientation-board", "Orientation board"),
            ("/safety-walk", "Safety walks"),
            ("/walk-board", "Safety walk board"),
            ("/walker-board", "Walker board"),
            ("/priority-board", "Priority board"),
            ("/finding-closer-board", "Finding closer board"),
            ("/exposure", "Exposure monitoring"),
            ("/exposure-board", "Exposure board"),
            ("/sampler-board", "Sampler board"),
            ("/agent-board", "Agent board"),
            ("/exposure-history-board", "Exposure history board"),
            ("/visitor-inductions", "Visitor inductions"),
            ("/induction-board", "Induction board"),
            ("/inductor-board", "Inductor board"),
            ("/organisation-board", "Organisation board"),
            ("/visitors", "Visitors &amp; contractors"),
            ("/visitor-board", "Visitor board"),
            ("/gate-board", "Gate log board"),
            ("/muster-board", "Muster roll board"),
            ("/lone-workers", "Lone worker check-ins"),
            ("/lone-board", "Lone worker board"),
            ("/receiver-board", "Receiver board"),
            ("/ppe", "PPE issues"),
            ("/ppe-board", "PPE board"),
            ("/ppe-item-board", "PPE item board"),
            ("/confined-entries", "Confined-space entries"),
            ("/confined-board", "Confined-space entry board"),
            ("/attendant-board", "Attendant board"),
            ("/exit-recorder-board", "Exit recorder board"),
            ("/entry-supervisor-board", "Entry supervisor board"),
            ("/loto", "Lockout/tagout"),
            ("/loto-board", "Lockout/tagout board"),
            ("/lock-owner-board", "Lock owner board"),
            ("/lock-releaser-board", "Lock releaser board"),
            ("/first-aid", "First-aid kits"),
            ("/first-aid-board", "First-aid board"),
            ("/kit-checker-board", "Kit checker board"),
            ("/gfci", "GFCI / assured grounding"),
            ("/gfci-board", "GFCI board"),
            ("/tester-board", "Tester board"),
            ("/training-board", "Training board"),
            ("/trainer-board", "Trainer board"),
            ("/case-board", "Case board"),
            ("/treatment-facility-board", "Treatment facility board"),
            ("/electrical-board", "Electrical board"),
            ("/electrical-inspector-board", "Electrical inspector board"),
            ("/tool-board", "Tool board"),
            ("/lifts", "Crane lift plans"),
            ("/lift-board", "Lift board"),
            ("/operator-board", "Operator board"),
            ("/crane-board", "Crane board"),
            ("/lift-director-board", "Lift director board"),
            ("/excavations", "Excavations"),
            ("/excavation-board", "Excavation board"),
            ("/excavation-competent-board", "Excavation competent board"),
            ("/fall-board", "Fall protection board"),
            ("/fall-checker-board", "Fall checker board"),
            ("/heat", "Heat readings"),
            ("/heat-board", "Heat board"),
            ("/measurer-board", "Measurer board"),
            ("/heat-plan", "Heat-plan checks"),
            ("/heat-plan-board", "Heat-plan board"),
            ("/heat-plan-checker-board", "Heat-plan checker board"),
            ("/hours-board", "Hours board"),
            ("/scaffolds", "Scaffold tags"),
            ("/scaffold-board", "Scaffold board"),
            ("/scaffold-competent-board", "Scaffold competent person board"),
            ("/weather-stops", "Weather stoppages"),
            ("/weather-board", "Weather board"),
            ("/decider-board", "Decider board"),
            ("/incident-followups", "Incident follow-ups"),
            ("/followup-board", "Follow-up board"),
            ("/followup-doer-board", "Follow-up doer board"),
            ("/reports", "Month-end"),
            ("/issued-board", "Issued-reports board"),
            ("/issuer-board", "Issuer board"),
            ("/year", "Year-end forms"),
            ("/year-board", "Year board"),
            ("/certifier-board", "Certifier board"),
            ("/ita-board", "ITA board"),
            ("/sites", "Sites"),
            ("/site-board", "Site board"),
            ("/manager-board", "Manager board"),
            ("/evidence-board", "Evidence board"),
            ("/custody-board", "Custody board"),
            ("/severity-board", "Severity board"),
            ("/location-board", "Location board"),
            ("/observer-board", "Observer board"),
            ("/presenter-board", "Presenter board"),
            ("/topic-board", "Topic board"),
            ("/attendee-board", "Attendee board"),
            ("/reporter-board", "Reporter board"),
            ("/attendance-board", "Attendance board"),
            ("/contact-board", "Contact board"),
            ("/conductor-board", "Conductor board"),
            ("/assembly-point-board", "Assembly point board"),
            ("/host-board", "Host board"),
            ("/departure-recorder-board", "Departure recorder board"),
            ("/induction-confirmer-board", "Induction confirmer board"),
            ("/muster-point-board", "Muster point board"),
            ("/counter-board", "Counter board"),
            ("/inspector-board", "Inspector board"),
            ("/corrections", "Corrections"),
            ("/corrections-board", "Corrections board"),
            ("/settings", "Settings"),
        ]
    )
    return (
        f"<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        f"<title>{esc(title)} — Siteward</title><style>{CSS}</style></head>"
        f"<body><header><b>Siteward</b>{nav}</header><main>{body}"
        f"</main></body></html>"
    ).encode()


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
