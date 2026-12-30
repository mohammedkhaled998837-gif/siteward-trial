"""settings_sites pages."""

from .settings import SettingsMixin
from .site_lifecycle import SiteLifecycleMixin
from .sites import SitesMixin


class SettingsSitesMixin(SettingsMixin, SitesMixin, SiteLifecycleMixin):
    pass
