"""Page-mixin registry: core.

Core pages: shared helpers, today, plan, settings and
sites, imports, companies, inspections and actions,
incidents, reports, year-end, corrections.

The order of the mixins is the method-resolution order
SitewardApp has always had: where two mixins define the same
helper, the earlier one wins. Do not reorder.
"""

from .pages.app_helpers import AppHelpersMixin
from .pages.companies import CompaniesMixin
from .pages.company_board import CompanyBoardMixin
from .pages.completer_board import CompleterBoardMixin
from .pages.corrections import CorrectionsMixin
from .pages.corrections_board import CorrectionsBoardMixin
from .pages.dashboard import DashboardMixin
from .pages.decision_board import DecisionBoardMixin
from .pages.import_board import ImportBoardMixin
from .pages.imports import ImportsMixin
from .pages.incidents import IncidentsMixin
from .pages.inspections_actions import InspectionsActionsMixin
from .pages.ita_board import ItaBoardMixin
from .pages.manager_board import ManagerBoardMixin
from .pages.plan import PlanMixin
from .pages.plan_board import PlanBoardMixin
from .pages.reports import ReportsMixin
from .pages.settings_sites import SettingsSitesMixin
from .pages.site_board import SiteBoardMixin
from .pages.year import YearMixin


class CorePageMixins(
    AppHelpersMixin,
    DashboardMixin,
    PlanMixin,
    PlanBoardMixin,
    CompleterBoardMixin,
    SettingsSitesMixin,
    SiteBoardMixin,
    ManagerBoardMixin,
    ItaBoardMixin,
    DecisionBoardMixin,
    ImportsMixin,
    ImportBoardMixin,
    CompaniesMixin,
    CompanyBoardMixin,
    InspectionsActionsMixin,
    IncidentsMixin,
    ReportsMixin,
    YearMixin,
    CorrectionsMixin,
    CorrectionsBoardMixin,
):
    """Core page mixins, combined."""
