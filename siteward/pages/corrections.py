"""corrections pages."""

from .correct_hours import CorrectHoursMixin
from .correct_inspections import CorrectInspectionsMixin
from .correct_records import CorrectRecordsMixin
from .correct_workers import CorrectWorkersMixin


class CorrectionsMixin(
    CorrectRecordsMixin,
    CorrectInspectionsMixin,
    CorrectWorkersMixin,
    CorrectHoursMixin,
):
    """All correction pages, grouped by job in the correct_* modules."""
