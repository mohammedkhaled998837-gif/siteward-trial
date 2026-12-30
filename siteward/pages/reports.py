"""Report pages: monthly, quarterly, annual and owner reports."""

from .reports_annual import ReportsAnnualMixin
from .reports_common import ReportsCommonMixin
from .reports_issued import ReportsIssuedMixin
from .reports_monthly import ReportsMonthlyMixin
from .reports_owner import ReportsOwnerMixin
from .reports_owner_pages import ReportsOwnerPagesMixin
from .reports_owner_render import ReportsOwnerRenderMixin
from .reports_quarter import ReportsQuarterMixin


class ReportsMixin(
    ReportsCommonMixin,
    ReportsMonthlyMixin,
    ReportsIssuedMixin,
    ReportsQuarterMixin,
    ReportsAnnualMixin,
    ReportsOwnerMixin,
    ReportsOwnerRenderMixin,
    ReportsOwnerPagesMixin,
):
    """All report pages, split by report kind into mixins."""
