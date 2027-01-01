"""Worker record correction page."""

from collections.abc import Callable
from typing import TYPE_CHECKING, cast
from urllib.parse import unquote

from ..importing import canonical_id as _canonical_id
from .common import (
    Connection,
    Row,
)
from .correct_worker_edit_page import CorrectWorkerEditPageMixin

canonical_id = cast(Callable[[str | None], str], _canonical_id)


class CorrectWorkerEditMixin(CorrectWorkerEditPageMixin):
    if TYPE_CHECKING:

        @staticmethod
        def _too_long(label: str, value: str, limit: int) -> str | None: ...

        def _too_far_future(
            self, label: str, value: str | None, days: int | None, tail: str
        ) -> str | None: ...

    def _worker_by_url_id(self, conn: Connection, raw_id: str) -> Row | None:
        """Worker named by a /workers/<id> URL segment, or None.

        The screen links ids URL-quoted, so a slash id arrives either
        still quoted (%2F) or unquoted by the WSGI server (a literal
        slash). Exact match first, so an id that literally contains
        '%2F' is never decoded into a different worker.
        """
        worker: Row | None = conn.execute(
            "SELECT * FROM workers WHERE employee_id=?", (raw_id,)
        ).fetchone()
        if worker is None and unquote(raw_id) != raw_id:
            worker = conn.execute(
                "SELECT * FROM workers WHERE employee_id=?", (unquote(raw_id),)
            ).fetchone()
        return worker
