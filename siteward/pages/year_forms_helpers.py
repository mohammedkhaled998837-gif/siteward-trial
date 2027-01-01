"""OSHA 300A summary helper methods.

Split from year_forms.py by job (direction-2340);
YearFormsMixin inherits this. Move only."""

import unicodedata
from decimal import Decimal
from typing import cast

from .. import store
from .common import Connection, PageMixin, Row


class YearFormsHelpersMixin(PageMixin):
    @staticmethod
    def _control_char_error(field: str, raw: str) -> str | None:
        # Read as typed: strip would hide a trailing VT/FF/NEL.
        # Tab is whitespace; every other Cc character is refused
        # by name instead of freezing into the posted 300A face
        # or the ITA change_reason column.
        bad = next(
            (ch for ch in raw if ch != "\t" and unicodedata.category(ch) == "Cc"),
            None,
        )
        if bad is None:
            return None
        return (
            f"{field} contains a control character "
            f"(U+{ord(bad):04X}); remove it — nothing is saved "
            "with it."
        )

    def _summary_row(self, conn: Connection, site_id: int, year: int) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT * FROM annual_summaries WHERE site_id=? AND year=?",
                (site_id, year),
            ).fetchone(),
        )

    def _imported_hours_parts(
        self, conn: Connection, site: Row, year: int
    ) -> list[tuple[str, Decimal]]:
        _main, shared = self.log_site_ids(conn, site)
        return [
            (
                holder["name"],
                store.hours_total(conn, f"{year}-01-01", f"{year}-12-31", holder["id"]),
            )
            for holder in [site, *shared]
        ]

    def _imported_hours(self, conn: Connection, site: Row, year: int) -> Decimal:
        return sum(
            (part for _name, part in self._imported_hours_parts(conn, site, year)),
            Decimal(0),
        )
