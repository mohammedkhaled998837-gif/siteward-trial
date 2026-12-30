"""Correction pages for worker records."""

from .correct_worker_delete import CorrectWorkerDeleteMixin, identity_key
from .correct_worker_edit import CorrectWorkerEditMixin, canonical_id

__all__ = ["CorrectWorkersMixin", "canonical_id", "identity_key"]


class CorrectWorkersMixin(CorrectWorkerEditMixin, CorrectWorkerDeleteMixin):
    """Worker edit and delete pages, split by job."""
