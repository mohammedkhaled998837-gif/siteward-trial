"""One board, two lines: the page and its CSV.

Every board answers at ``/<slug>`` and ``/<slug>.csv`` with the
same address parameters, handled by ``<slug_with_underscores>``
and that name plus ``_csv``. Writing both route lines out for
each board repeated the same shape over a hundred times; this
emits the pair, in page-then-CSV order, exactly as the table
listed them.
"""

from collections.abc import Callable
from typing import Any

from .pages.common import Response
from .web_address import AddressParams


def board_routes(
    app: Any, slug: str, params: AddressParams | None
) -> list[tuple[str, Callable[..., Response], AddressParams | None]]:
    name = slug.replace("-", "_")
    return [
        (rf"^/{slug}$", getattr(app, name), params),
        (rf"^/{slug}\.csv$", getattr(app, f"{name}_csv"), params),
    ]
