"""Board address-parameter declarations, board names E-H.

Each board declares the address parameter names it reads, once,
with the exact refusal wording it has always used; the route
table names the declaration and the one check in
web_address.address_param_errors refuses any other name.
"""

from .web_address import AddressParams

_ELECTRICAL_INSPECTOR_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Electrical inspector board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_EMERGENCY_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Emergency board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_ENTRY_SUPERVISOR_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Entry supervisor board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_EQUIPMENT_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Equipment board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_EQUIPMENT_KIND_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Equipment kind board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_EVIDENCE_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Evidence board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_EXCAVATION_COMPETENT_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Excavation competent board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_EXIT_RECORDER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Exit recorder board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_EXPOSURE_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the board day is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Exposure board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_EXPOSURE_HISTORY_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Exposure history board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_FALL_CHECKER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Fall checker board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_FINDING_CLOSER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Finding closer board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_FIRE_WATCH_BOARD_PARAMS = AddressParams(
    ("as_of",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of moment is named "
    "'as_of'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Fire-watch board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_FIRE_WATCH_CHECKER_BOARD_PARAMS = AddressParams(
    ("as_of",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of moment is named "
    "'as_of'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Fire-watch checker board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_FIRST_AID_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="First-aid board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_FOLLOWUP_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Follow-up board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_FOLLOWUP_DOER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Follow-up doer board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_GFCI_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="GFCI board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_HAZARD_BOARD_PARAMS = AddressParams(
    ("asof", "age_days"),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof' and the open-age days 'age_days'. "
    "No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Hazard board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_HEAT_BOARD_PARAMS = AddressParams(
    ("as_of",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of moment is named "
    "'as_of'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Heat board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_HEAT_PLAN_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Heat-plan board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_HEAT_PLAN_CHECKER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Heat-plan checker board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_HOST_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Host board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_HOURS_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Hours board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)
