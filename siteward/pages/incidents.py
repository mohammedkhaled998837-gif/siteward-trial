"""incidents pages."""

from .incident_detail import IncidentDetailMixin
from .incident_form import IncidentFormMixin
from .incident_save import IncidentSaveMixin


class IncidentsMixin(IncidentFormMixin, IncidentSaveMixin, IncidentDetailMixin):
    """All incident pages, split by job into the mixins above."""
