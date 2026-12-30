"""training_permits pages."""

from .audit_corrections import AuditCorrectionsMixin
from .ita_all import ItaAllMixin
from .permits import PermitsMixin
from .training import TrainingMixin


class TrainingPermitsMixin(
    TrainingMixin, PermitsMixin, AuditCorrectionsMixin, ItaAllMixin
):
    """Training, permit, corrections, and ITA-all pages, split by job."""
