"""companies pages."""

from .companies_actions import CompaniesActionsMixin
from .companies_figures import CompaniesFiguresMixin
from .companies_page import CompaniesPageMixin


class CompaniesMixin(CompaniesFiguresMixin, CompaniesPageMixin, CompaniesActionsMixin):
    """Company and subcontractor pages."""
