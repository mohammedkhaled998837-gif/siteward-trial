"""Board address-parameter declarations, board names Q-Z.

Each board declares the address parameter names it reads, once,
with the exact refusal wording it has always used; the route
table names the declaration and the one check in
web_address.address_param_errors refuses any other name.
"""

from .web_address import AddressParams

_READINGS_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Readings board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_RECEIVER_BOARD_PARAMS = AddressParams(
    ("as_of",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of moment is named "
    "'as_of'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Receiver board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_REPORTER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Reporter board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_RETURNER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Returner board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_REVIEWER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Reviewer board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_REVISER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Reviser board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_SAMPLER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Sampler board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_SCAFFOLD_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Scaffold board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_SCAFFOLD_COMPETENT_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Scaffold competent person board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_SEVERITY_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Severity board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_SIGNER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Signer board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_SITE_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Site board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_SUBMITTER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Submitter board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_TESTER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Tester board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_TOOLBOX_BOARD_PARAMS = AddressParams(
    ("asof", "cadence_days"),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof' and the cadence 'cadence_days'. "
    "No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Toolbox board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_TOPIC_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Topic board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_TRAINER_BOARD_PARAMS = AddressParams(
    ("asof", "horizon_days"),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof' and the horizon 'horizon_days'. "
    "No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Trainer board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_TRAINING_BOARD_PARAMS = AddressParams(
    ("asof", "horizon_days"),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof' and the horizon 'horizon_days'. "
    "No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Training board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_VERIFIER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Verifier board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_VISITOR_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of moment is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Visitor board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_WALK_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the board day is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Safety walk board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_WATCHER_BOARD_PARAMS = AddressParams(
    ("as_of",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of moment is named "
    "'as_of'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Watcher board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_WEATHER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of moment is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Weather board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_WORKER_BOARD_PARAMS = AddressParams(
    ("asof",),
    "Address parameter '{shown}' is not read "
    "by this page; the as-of date is named "
    "'asof'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Worker board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)


_YEAR_BOARD_PARAMS = AddressParams(
    ("year",),
    "Address parameter '{shown}' is not read "
    "by this page; the year is named "
    "'year'. No counts are shown for it.",
    "Address parameter name contains control "
    "character {code}, which is not text; no "
    "counts are shown for it.",
    title="Year board",
    status="200 OK",
    typed_order=True,
    raw_shown=True,
)
