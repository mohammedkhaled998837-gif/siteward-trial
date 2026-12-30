"""Signatures shared across the report mixins."""

from decimal import Decimal
from typing import TYPE_CHECKING, Any

from .common import Connection, Fields, PageMixin, Row
from .companies_figures import CompanyFiguresData
from .correct_hours import OrphanHours
from .reports_types import Causes, Figures, HoursBreakdown, Payload


class ReportsBaseMixin(PageMixin):
    """Signatures shared across the report mixins.

    ReportsMixin combines the report mixins and the wider app
    provides the company/orphan-hours helpers; the concrete
    implementations live in those mixins. Type-checking only:
    a runtime stub here would shadow the concrete mixin
    wherever ReportsMixin precedes it in the app MRO.
    """

    if TYPE_CHECKING:

        def _report_errors(self, conn: Connection, q: Fields) -> list[str]: ...

        def _report_data(
            self, conn: Connection, q: Fields
        ) -> tuple[
            str, str, str, int | None, list[Row], Decimal, int, HoursBreakdown
        ]: ...

        def _log_view(
            self, conn: Connection, cases: list[Row]
        ) -> tuple[int, list[tuple[Row, Row]], list[tuple[Row, Row | None]]]: ...

        def _log_view_warning(self, conn: Connection, cases: list[Row]) -> str: ...

        def _trir_count(
            self, conn: Connection, cases: list[Row]
        ) -> tuple[int | None, str]: ...

        def _rate_text(self, cases_count: int, hours: Decimal) -> str: ...

        def _ltifr_text(self, lost_time_cases: int, hours: Decimal) -> str: ...

        def _trifr_text(self, recordable_cases: int, hours: Decimal) -> str: ...

        def _allocation_notice(self, breakdown: HoursBreakdown) -> str: ...

        def _figures_trir(
            self, conn: Connection, figures: Figures
        ) -> tuple[int | None, str]: ...

        def _period_payload(
            self, conn: Connection, start: str, end: str
        ) -> Payload: ...

        def _site_figures_html(
            self, conn: Connection, payload: Payload, start: str, end: str
        ) -> str: ...

        def _reconciliation_by_site_html(
            self,
            issued_payloads: list[Payload],
            payload: Payload,
            causes: Causes,
            **table_kwargs: str,
        ) -> str: ...

        def _reconciliation_causes(
            self, conn: Connection, issued: list[Row], noun: str
        ) -> Causes: ...

        def _quarter_bounds(
            self, year: int, quarter: int
        ) -> tuple[str, str, list[tuple[str, str]]]: ...

        def _annual_quarters(
            self, conn: Connection, year: int
        ) -> list[dict[str, Any]]: ...

        def _quarters_breakdown_html(
            self, quarters: list[dict[str, Any]], annual: Payload
        ) -> str: ...

        def _issued_state(
            self, conn: Connection, kind: str, start: str, end: str, label: str
        ) -> tuple[Row | None, str | None]: ...

        def _issue_report(
            self, conn: Connection, kind: str, start: str, end: str, reason: str
        ) -> tuple[int | None, list[str]]: ...

        def _owner_bounds(self, month: str) -> tuple[str | None, str | None]: ...

        def _owner_payload(
            self,
            conn: Connection,
            month: str,
            site_param: str,
            names_choice: str = "no",
        ) -> Payload: ...

        def _owner_flat(self, payload: Payload) -> dict[str, str]: ...

        def _owner_body(
            self,
            payload: Payload,
            heading: str,
            meta: str = "",
            diff: tuple[list[tuple[str, str, str]], list[str]] | None = None,
        ) -> str: ...

        @staticmethod
        def _csv_safe(text: str) -> str: ...

        def _owner_csv(self, payload: Payload) -> str: ...

        # Helpers provided by other app mixins (companies/corrections).
        def _orphan_hours(
            self,
            conn: Connection,
            start: str | None = None,
            end: str | None = None,
            site_id: int | None = None,
        ) -> list[OrphanHours]: ...

        def _orphan_warning(self, orphans: list[OrphanHours]) -> str: ...

        def _company_figures(
            self,
            conn: Connection,
            start: str,
            end: str,
            site_id: int | None = None,
            include_names: bool = True,
        ) -> CompanyFiguresData: ...

        def _companies_html(
            self, data: CompanyFiguresData, heading: str, scope: str = "all sites"
        ) -> str: ...
