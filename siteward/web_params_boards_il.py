"""Board address-parameter declarations, board names I-L.

Each board declares the address parameter names it reads, once,
with the exact refusal wording it has always used; the route
table names the declaration and the one check in
web_address.address_param_errors refuses any other name.
"""

from .web_address import AddressParams

_IMPORT_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Import board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_INDUCTION_BOARD_PARAMS = AddressParams(
    ("asof", "within"),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof' and the expiring window 'within'. "
    "No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Induction board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_INDUCTION_CONFIRMER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Induction confirmer board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_INDUCTOR_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Inductor board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_INSPECTION_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Inspection board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_INSPECTOR_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Inspector board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_ISSUED_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Issued-reports board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_ISSUER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Issuer board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_ITA_BOARD_PARAMS = AddressParams(
    ("year",),
    "Address parameter '{shown}' is not read "
    "by this page; the year is named "
    "'year'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="ITA board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_JHA_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="JHA board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_JHA_HISTORY_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="JHA history board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_KIT_CHECKER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Kit checker board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_LADDER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Ladder board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_LIFT_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Lift board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_LIFT_DIRECTOR_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Lift director board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_LOCATION_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Location board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_LOCK_OWNER_BOARD_PARAMS = AddressParams(
    ("as_of",),
    "Address parameter '{shown}' is not read "
    "by this page; the board moment is named "
    "'as_of'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Lock owner board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_LOCK_RELEASER_BOARD_PARAMS = AddressParams(
    ("as_of",),
    "Address parameter '{shown}' is not read "
    "by this page; the board moment is named "
    "'as_of'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Lock releaser board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_LONE_BOARD_PARAMS = AddressParams(
    ("as_of",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of moment is named "
    "'as_of'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Lone worker board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_LOTO_BOARD_PARAMS = AddressParams(
    ("as_of",),
    "Address parameter '{shown}' is not read "
    "by this page; the board moment is named "
    "'as_of'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Lockout/tagout board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)
