"""Board address-parameter declarations, board names A-D.

Each board declares the address parameter names it reads, once,
with the exact refusal wording it has always used; the route
table names the declaration and the one check in
web_address.address_param_errors refuses any other name.
"""

from .web_address import AddressParams

_ACTION_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Action board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_ACTION_HISTORY_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Action history board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_AGENT_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Agent board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_AIR_TESTER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Air tester board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_ASSEMBLY_POINT_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Assembly point board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)

_ATTENDANCE_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Attendance board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_ATTENDANT_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Attendant board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_ATTENDEE_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Attendee board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_CASE_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Case board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_CERTIFIER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the board date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Certifier board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_CHAIR_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Chair board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_COMMITTEE_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Committee board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_COMMITTEE_DECISIONS_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Committee decisions board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_COMPANY_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Company board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_COMPLETER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Completer board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_CONDUCTOR_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Conductor board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_CONTACT_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Contact board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_CORRECTIONS_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Corrections board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_COUNTER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Counter board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_CRANE_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Crane board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_CUSTODY_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Custody board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_DECIDER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of moment is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Decider board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_DECISION_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Decision board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_DEPARTURE_RECORDER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Departure recorder board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_DRILL_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Drill board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)
