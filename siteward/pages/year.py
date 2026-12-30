"""year pages."""

from .year_end import YearEndMixin
from .year_forms import YearFormsMixin
from .year_ita import YearItaMixin


class YearMixin(YearEndMixin, YearFormsMixin, YearItaMixin):
    """All year-end pages, split by job into the mixins above."""
