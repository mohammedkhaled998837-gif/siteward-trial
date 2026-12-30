"""plan pages."""

from .plan_actions import PlanActionsMixin
from .plan_items import PlanItemsMixin
from .plan_view import PlanViewMixin


class PlanMixin(PlanViewMixin, PlanItemsMixin, PlanActionsMixin):
    """Inspection plan pages."""
