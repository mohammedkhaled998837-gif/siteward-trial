"""inspections and actions pages."""

from .action_detail import ActionDetailMixin
from .actions import ActionsMixin
from .hazards import HazardsMixin
from .inspection_detail import InspectionDetailMixin
from .inspection_review import InspectionReviewMixin
from .inspections import InspectionsMixin


class InspectionsActionsMixin(
    InspectionsMixin,
    InspectionDetailMixin,
    InspectionReviewMixin,
    ActionsMixin,
    ActionDetailMixin,
    HazardsMixin,
):
    pass
