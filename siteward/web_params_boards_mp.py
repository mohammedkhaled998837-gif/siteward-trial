"""Board address-parameter declarations, board names M-P.

Each board declares the address parameter names it reads, once,
with the exact refusal wording it has always used; the route
table names the declaration and the one check in
web_address.address_param_errors refuses any other name.
"""

from .web_address import AddressParams

_MANAGER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Manager board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_MATRIX_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Matrix board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_MEASURER_BOARD_PARAMS = AddressParams(
    ("as_of",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of moment is named "
    "'as_of'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Measurer board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_MUSTER_POINT_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Muster point board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_OBSERVER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Observer board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_OPERATOR_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Operator board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_ORGANISATION_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Organisation board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_ORIENTATION_BOARD_PARAMS = AddressParams(
    ("asof", "over"),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof' and the waiting-over window 'over'. "
    "No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Orientation board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_OWNER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Owner board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_PENDING_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Pending-import board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_PERMIT_EVENTS_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Permit events board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_PLAN_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Plan board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_PPE_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="PPE board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_PPE_ITEM_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="PPE item board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_PREPARER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Preparer board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_PRESENTER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Presenter board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_PRIORITY_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Priority board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)
