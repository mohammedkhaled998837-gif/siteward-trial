"""Address parameters: declaration type, refusal check, core pages.

Each page declares the address parameter names it reads, once,
with the exact refusal wording it has always used. The route
table (web_routes_*.py) names the declaration and the one check
in address_param_errors refuses any other name. Core-page
declarations live here; board declarations live in
web_params_boards_*.py, grouped by board name.
"""

import unicodedata
from dataclasses import dataclass

from .pages.common import Fields


@dataclass(frozen=True)
class AddressParams:
    """One page's declared address parameters and refusal wording.

    The check itself lives in SitewardApp._address_param_errors;
    a page only declares the names it reads and the exact words
    its refusal has always used. ``collect`` pages merge these
    errors with their own typed-value errors (in this order);
    other pages refuse with them at once. ``first`` pages name
    only the first bad parameter, in sorted order unless
    ``typed_order`` keeps the order typed in the address.
    """

    allowed: tuple[str, ...]
    unknown: str  # message template, {shown} is the typed name
    control: str  # message template, {code} is like U+000B
    title: str = ""
    heading: str = ""
    status: str = "400 Bad Request"
    first: bool = False
    collect: bool = False
    typed_order: bool = False
    raw_shown: bool = False
    blank: str = ""  # whole message for a blank name, if distinct
    suffix: str = ""
    skip_post: bool = False


def _typed_control(tail: str) -> str:
    return (
        "Typed parameter name contains control character {code}, "
        f"which is not text; {tail}"
    )


# The wording _control_char("Parameter", name) has always used.
_PARAM_CONTROL = (
    "Parameter contains the control character {code}, which "
    "is not text \u2014 nothing was saved."
)


def _bracket_control(tail: str) -> str:
    return (
        "parameter name contains a control character ({code}) and "
        f"is not read by this page; {tail}"
    )


def address_param_errors(q: Fields, spec: AddressParams) -> list[str]:
    """Refuse address parameter names the page does not read.

    A name typed here (a typo, or a filter the page never
    offered) must not be ignored in silence while a
    substituted list or figures are shown as if they were
    the ones asked for. A control character in the name is
    named by its code, a blank name is named blank, and tab
    stays whitespace. This is the one copy of the check;
    pages declare their names beside the route table.
    """
    errors: list[str] = []
    for name in q if spec.typed_order else sorted(q):
        if name in spec.allowed:
            continue
        bad = next(
            (ch for ch in name if ch != "\t" and unicodedata.category(ch) == "Cc"),
            None,
        )
        if bad is not None:
            errors.append(spec.control.format(code=f"U+{ord(bad):04X}"))
        elif spec.blank and not name.strip(" \t"):
            errors.append(spec.blank)
        else:
            shown = name if spec.raw_shown else name.strip(" \t") or "blank"
            errors.append(spec.unknown.format(shown=shown))
        if spec.first:
            break
    return errors


# Core-page declarations, in the order they were declared.
_LONE_PARAMS = AddressParams(
    ("as_of",),
    "parameter '{shown}' is not read by this page; "
    "the only parameter is as_of. No check-in list is shown.",
    _typed_control("no check-in list is shown."),
    title="Lone worker check-ins",
    heading="<h1>Lone / remote worker check-ins</h1>",
)


_TODAY_PARAMS = AddressParams(
    (),
    "parameter '{shown}' is not read by this page; "
    "Today takes no parameter. "
    "No Today lists are shown.",
    _typed_control("no Today lists are shown."),
    title="Today",
)


_SETTINGS_PARAMS = AddressParams(
    ("saved",),
    "Settings address parameter '{shown}' is not "
    "read by this page; the only parameter is "
    "saved, and nothing was saved by opening "
    "this page.",
    "Settings address parameter name contains the "
    "control character {code}, which is not text "
    "\u2014 nothing was saved.",
    title="Settings",
    typed_order=True,
    raw_shown=True,
    blank=(
        "A blank parameter name in the Settings address "
        "is not read by this page; the only parameter "
        "is saved, and nothing was saved by opening "
        "this page."
    ),
    suffix="<p><a href='/settings'>Settings</a></p>",
    skip_post=True,
)


_SITES_PARAMS = AddressParams(
    (),
    "parameter '{shown}' is not read by this "
    "page; this page reads no parameter. "
    "No sites are shown.",
    _bracket_control("this page reads no parameter. No sites are shown."),
    title="Sites",
    heading="<h1>Sites (establishments)</h1>",
    first=True,
)


_IMPORT_PARAMS = AddressParams(
    (),
    "parameter '{shown}' is not read by this page; "
    "Import takes no parameter. "
    "No import forms are shown.",
    _typed_control("no import forms are shown."),
    title="Import roster and hours",
    heading="<h1>Import roster and hours</h1>",
)


_WORKERS_PARAMS = AddressParams(
    (),
    "parameter '{shown}' is not read by this page; "
    "it reads no parameter. No workers are shown.",
    _PARAM_CONTROL,
    title="Workers",
    heading="<h1>Workers</h1>",
    first=True,
)


_COMPANIES_PARAMS = AddressParams(
    ("start", "end", "site"),
    "parameter '{shown}' is not read by this page; "
    "the parameters are start, end and site. "
    "No company figures are shown.",
    _typed_control("no company figures are shown."),
    collect=True,
)


_PLAN_PARAMS = AddressParams(
    ("month", "as_of"),
    "parameter '{shown}' is not read by this page; "
    "the only parameters are month and as_of. "
    "No summary is shown for it.",
    "Parameter contains control character "
    "{code}, which is not text; "
    "no summary is shown for it.",
    collect=True,
)


_INSPECTIONS_PARAMS = AddressParams(
    (),
    "parameter '{shown}' is not read by this page; "
    "this page reads no parameters. "
    "No rounds are shown.",
    _PARAM_CONTROL,
    title="Inspections",
    heading="<h1>Inspection rounds</h1>",
)


_ACTIONS_PARAMS = AddressParams(
    ("view",),
    "parameter '{shown}' is not read by this page; "
    "the only parameter is view (open, overdue or "
    "all). No actions are shown.",
    _PARAM_CONTROL,
    title="Actions",
    heading="<h1>Corrective actions</h1>",
    first=True,
)


_ACTION_PARAMS = AddressParams(
    ("match_text", "window_days"),
    "parameter '{shown}' is not read by this "
    "page; the parameters are match_text and "
    "window_days. No action is shown.",
    _bracket_control(
        "the parameters are match_text and window_days. No action is shown."
    ),
    title="Action",
    heading="<h1>Corrective action</h1>",
    first=True,
)


_INCIDENTS_PARAMS = AddressParams(
    (),
    "parameter '{shown}' is not read by this page; "
    "the injuries list reads no parameter. "
    "No cases are shown.",
    _PARAM_CONTROL,
    title="Injuries & illnesses",
    heading="<h1>Injuries &amp; illnesses</h1>",
    first=True,
)


_REPORT_PARAMS = AddressParams(
    ("start", "end", "site"),
    "parameter '{shown}' is not read by this page; "
    "the parameters are start, end and site. "
    "No figures are shown or produced.",
    _typed_control("no figures are shown or produced."),
    collect=True,
)


_QUARTER_PARAMS = AddressParams(
    ("year", "quarter"),
    "parameter '{shown}' is not read by this page; "
    "the parameters are year and quarter. "
    "No quarter figures are shown.",
    _typed_control("no quarter figures are shown."),
    title="Quarterly report",
)


_ANNUAL_PARAMS = AddressParams(
    ("year",),
    "parameter '{shown}' is not read by this page; "
    "the only parameter is year. "
    "No annual figures are shown.",
    _typed_control("no annual figures are shown."),
    title="Annual report",
    status="200 OK",
)


_OWNER_PARAMS = AddressParams(
    ("month", "site"),
    "parameter '{shown}' is not read by this page; "
    "the only parameters are month and site. "
    "No figures are shown or produced.",
    "Parameter contains the control character "
    "{code}; remove it and type the "
    "parameter name without control characters. "
    "No figures are shown or produced.",
    collect=True,
)


_YEAR_PARAMS = AddressParams(
    ("site", "year"),
    "parameter '{shown}' is not read by this "
    "page; the only parameters are site and "
    "year. Nothing was produced.",
    _bracket_control("the only parameters are site and year. Nothing was produced."),
    title="Year-end",
    heading="<h1>Year-end forms</h1>",
    first=True,
)


_HOURS_PARAMS = AddressParams(
    ("month", "page"),
    "parameter '{shown}' is not read by this page; "
    "it reads month and page. No hours rows are shown.",
    _PARAM_CONTROL,
    title="Hours",
    heading="<h1>Hours entries</h1>",
    first=True,
)


_TRAINING_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Training",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_CORRECTIONS_PARAMS = AddressParams(
    (),
    "parameter '{shown}' is not read by this page; "
    "it reads no parameter. No corrections are shown.",
    _PARAM_CONTROL,
    title="Corrections",
    heading="<h1>Corrections</h1>",
    first=True,
)


_PERMITS_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Permits",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_GATE_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the gate day is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Gate log board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_MUSTER_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the board day is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Muster roll board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)
