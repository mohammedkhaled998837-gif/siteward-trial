"""Local web UI (WSGI, standard library only).

SitewardApp is assembled here from its parts: request
dispatch and security (web_dispatch), routing
(web_routing, with the table in web_routes_* and the
address-parameter declarations in web_address and
web_params_boards_*), and the page mixins grouped by
domain (web_mixins_*).
"""

from .web_address import AddressParams
from .web_dispatch import AppDispatchMixin, corrupt_database_message
from .web_mixins_boards import BoardPageMixins
from .web_mixins_core import CorePageMixins
from .web_mixins_field import FieldPageMixins
from .web_mixins_protection import ProtectionPageMixins
from .web_mixins_work import WorkPageMixins
from .web_routing import AppRoutingMixin

__all__ = ["AddressParams", "SitewardApp", "corrupt_database_message"]


class SitewardApp(
    AppDispatchMixin,
    AppRoutingMixin,
    CorePageMixins,
    WorkPageMixins,
    ProtectionPageMixins,
    BoardPageMixins,
    FieldPageMixins,
):
    """The local web UI: dispatch, routing, and every page."""
