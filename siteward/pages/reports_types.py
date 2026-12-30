"""Shared types and typed helper views for the report pages."""

from collections.abc import Callable, Iterable, Mapping
from decimal import Decimal
from typing import Any, Protocol, TypedDict, cast

from .. import forms as formlib
from .. import rules, store
from ..store_imports import CrossMonthEntry as CrossMonthHours
from ..store_imports import HoursBreakdown
from .common import Connection, Row

# PeriodFigures is the one definition of the period totals shape;
# its hours field stays a Decimal string.
from .companies_figures import PeriodFigures as Figures

__all__ = [
    "CaseFigure",
    "Causes",
    "CrossMonthHours",
    "Figures",
    "HoursBreakdown",
    "Payload",
    "PlanSummary",
    "case_figure",
    "figures_table",
    "hours_breakdown",
    "hours_total",
    "incidence_rate",
    "period_figures",
    "plan_summary",
    "reconciliation_table",
    "recordable_cases",
    "sum_figures",
]


class CaseFigure(TypedDict):
    outcome: str
    K: int
    L: int
    type: str
    case_number: str
    incident_date: str
    description: str


class PlanSummary(TypedDict):
    planned: int
    cancelled: int
    on_time: int
    late: int
    missed: int
    overdue: int
    not_yet: int
    event: int
    denominator: int
    completed: int
    completion: str
    on_time_pct: str


# A report payload is the heterogeneous JSON document frozen into
# issued_reports (and rebuilt identically for drafts).
Payload = dict[str, Any]
Causes = dict[str, list[str]]


# Typed views of helpers whose home modules are not annotated yet;
# drop each cast when store/rules/forms gain their own annotations.
recordable_cases = cast(
    Callable[[Connection, str, str, int | None], list[Row]],
    store.recordable_cases,
)
hours_breakdown = cast(
    Callable[[Connection, str, str, int | None], HoursBreakdown],
    store.hours_breakdown,
)
hours_total = cast(
    Callable[[Connection, str, str, int | None], Decimal],
    store.hours_total,
)
period_figures = cast(Callable[[Iterable[Row], Decimal], Figures], rules.period_figures)
sum_figures = cast(
    Callable[[Iterable[Mapping[str, object]]], Figures], rules.sum_figures
)
case_figure = cast(Callable[[Row], CaseFigure], rules.case_figure)
incidence_rate = cast(Callable[[int, Decimal], Decimal | None], rules.incidence_rate)
plan_summary = cast(
    Callable[[Iterable[Mapping[str, Any] | Row], str], PlanSummary],
    rules.plan_summary,
)
figures_table = cast(
    Callable[[str, Mapping[str, object], int | None, str], str],
    formlib.figures_table,
)


class _ReconciliationTable(Protocol):
    def __call__(
        self,
        issued_sum: Mapping[str, object],
        current: Mapping[str, object],
        causes: Mapping[str, list[str]],
        title: str | None = None,
        issued_label: str = "Sum of issued monthlies",
        current_label: str = "Quarter (current)",
        frozen_text: str | None = None,
    ) -> str: ...


reconciliation_table = cast(_ReconciliationTable, formlib.reconciliation_table)
