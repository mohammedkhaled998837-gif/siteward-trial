"""companies figures pages."""

from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, TypedDict, cast

from .. import store
from ..forms_tables import display_hours
from ..rules import period_figures as _period_figures
from ..rules import sum_figures as _sum_figures
from ..store import allocated_hours as _allocated_hours
from ..store import recordable_cases as _recordable_cases
from .common import Connection, PageMixin, Row, esc


class PeriodFigures(TypedDict):
    G: int
    H: int
    I: int  # noqa: E741 -- OSHA 300 column name
    J: int
    K: int
    L: int
    M1: int
    M2: int
    M3: int
    M4: int
    M5: int
    M6: int
    total_cases: int
    dart_cases: int
    hours: str


class _CompanyRowBase(TypedDict):
    company_id: int | None
    name: str
    kind: str
    workers: int
    worker_names: list[str]
    permits: int
    training: int
    figures: PeriodFigures
    trir_count: int | None
    trir_label: str


class CompanyRow(_CompanyRowBase, total=False):
    contact: str
    scope: str
    ended_date: str
    ended_reason: str
    unmatched_permits: dict[str, int]


class CompanyFiguresData(TypedDict):
    rows: list[CompanyRow]
    unassigned: CompanyRow
    all_subcontractors: CompanyRow
    total: CompanyRow


period_figures = cast(Callable[[list[Row], Decimal], PeriodFigures], _period_figures)
sum_figures = cast(Callable[[list[PeriodFigures]], PeriodFigures], _sum_figures)
allocated_hours = cast(
    Callable[[date, date, str, date, date, str], tuple[Decimal, Decimal, bool]],
    _allocated_hours,
)
recordable_cases = cast(
    Callable[[Connection, str, str, int | None], list[Row]], _recordable_cases
)


class CompanyFiguresView(PageMixin):
    """Company figures shared by the register and report pages."""

    if TYPE_CHECKING:

        def _company_figures(
            self,
            conn: Connection,
            start: str,
            end: str,
            site_id: int | None = None,
            include_names: bool = True,
        ) -> CompanyFiguresData: ...

        def _companies_html(
            self,
            data: CompanyFiguresData,
            heading: str,
            scope: str = "all sites",
            *,
            legacy: bool = False,
        ) -> str: ...


class CompaniesFiguresMixin(PageMixin):
    if TYPE_CHECKING:

        def _rate_text(self, cases_count: int, hours: Decimal) -> str: ...

        def _trir_count(
            self, conn: Connection, cases: list[Row]
        ) -> tuple[int | None, str]: ...

    def _company_figures(
        self,
        conn: Connection,
        start: str,
        end: str,
        site_id: int | None = None,
        include_names: bool = True,
    ) -> CompanyFiguresData:
        """Per-company hours/cases/rates for one period.

        Attribution is the worker's payroll company as recorded now:
        hours rows and recordable cases follow the worker. Hours or
        cases whose worker has no company (or no worker record, or
        site-grain hours) land in the named unassigned bucket, so
        company rows + unassigned = the main total, counted once —
        the site total never sums overlapping views
        (docs/training-permits-subcontractors.md section 3; recording
        duties 1904.31)."""
        companies = conn.execute(
            "SELECT * FROM companies ORDER BY (kind='own') DESC, name"
        ).fetchall()
        worker_company: dict[str, int | None] = {
            r["employee_id"]: r["company_id"]
            for r in conn.execute("SELECT employee_id, company_id FROM workers")
        }
        scoped_workers = conn.execute(
            "SELECT * FROM workers"
            + (" WHERE site_id=?" if site_id else "")
            + " ORDER BY full_name",
            (site_id,) if site_id else (),
        ).fetchall()
        hours_by: dict[int | None, Decimal] = {}
        sql = (
            "SELECT employee_id, period_start, period_end, hours "
            "FROM hours_entries "
            "WHERE period_end>=? AND period_start<=?"
        )
        params: list[object] = [start, end]
        if site_id:
            sql += " AND site_id=?"
            params.append(site_id)
        allocation = store.get_setting(conn, "hours_allocation")
        for r in conn.execute(sql, params):
            key = worker_company.get(r["employee_id"] or "")
            allocated, _unalloc, _crosses = allocated_hours(
                date.fromisoformat(r["period_start"]),
                date.fromisoformat(r["period_end"]),
                r["hours"],
                date.fromisoformat(start),
                date.fromisoformat(end),
                allocation,
            )
            hours_by[key] = hours_by.get(key, Decimal(0)) + allocated
        cases_by: dict[int | None, list[Row]] = {}
        for case in recordable_cases(conn, start, end, site_id):
            key = worker_company.get(case["worker_employee_id"] or "")
            cases_by.setdefault(key, []).append(case)
        permit_sql = "SELECT company_id, COUNT(*) n FROM permits"
        permit_params: list[object] = []
        if site_id:
            site_row = conn.execute(
                "SELECT name FROM sites WHERE id=?", (site_id,)
            ).fetchone()
            permit_sql += " WHERE site=?"
            permit_params.append(site_row["name"] if site_row else "")
        permit_sql += " GROUP BY company_id"
        permits = conn.execute(permit_sql, permit_params).fetchall()
        permit_counts: dict[str, int] = {r["company_id"]: r["n"] for r in permits}
        # A permit's company text counts once: a name match wins
        # over an id match, so company id 2 named "2" counts its
        # one permit once, and text "2" never also counts for a
        # different company whose id is 2.
        by_name = {c["name"]: c["id"] for c in companies}
        by_id = {str(c["id"]): c["id"] for c in companies}
        permits_by_company: dict[int, int] = {}
        unmatched: dict[str, int] = {}
        for text, n in permit_counts.items():
            target = by_name.get(text, by_id.get(text))
            if target is None:
                unmatched[text] = n
            else:
                permits_by_company[target] = permits_by_company.get(target, 0) + n
        training_counts: dict[str, int] = {}
        for r in conn.execute(
            "SELECT worker_id, COUNT(*) n FROM training_records "
            "WHERE withdrawn=0 GROUP BY worker_id"
        ):
            training_counts[r["worker_id"]] = r["n"]

        def build(key: int | None, name: str, kind: str) -> CompanyRow:
            workers = [w for w in scoped_workers if w["company_id"] == key]
            figures = period_figures(
                cases_by.get(key, []), hours_by.get(key, Decimal(0))
            )
            trir_count, trir_label = self._trir_count(conn, cases_by.get(key, []))
            return {
                "company_id": key,
                "name": name,
                "kind": kind,
                "workers": len(workers),
                "worker_names": (
                    [w["full_name"] for w in workers] if include_names else []
                ),
                "permits": permits_by_company.get(key, 0)
                if key
                else sum(unmatched.values()),
                "training": sum(
                    training_counts.get(w["employee_id"], 0) for w in workers
                ),
                "figures": figures,
                "trir_count": trir_count,
                "trir_label": trir_label,
            }

        rows: list[CompanyRow] = []
        for c in companies:
            row = build(c["id"], c["name"], c["kind"])
            row.update(
                {
                    "contact": c["contact"],
                    "scope": c["scope"],
                    "ended_date": c["ended_date"],
                    "ended_reason": c["ended_reason"],
                }
            )
            rows.append(row)
        unassigned = build(None, "No company assigned", "")
        unassigned["unmatched_permits"] = unmatched

        def aggregate(name: str, kind: str, members: list[CompanyRow]) -> CompanyRow:
            figures = sum_figures([m["figures"] for m in members])
            deaths = figures["G"]
            choice = store.get_setting(conn, "trir_numerator")
            trir_count: int | None
            if choice == "HIJ":
                trir_count = figures["total_cases"] - deaths
            elif choice == "GHIJ" or deaths == 0:
                trir_count = figures["total_cases"]
            else:
                trir_count = None
            return {
                "company_id": None,
                "name": name,
                "kind": kind,
                "workers": sum(m["workers"] for m in members),
                "worker_names": [],
                "permits": sum(m["permits"] for m in members),
                "training": sum(m["training"] for m in members),
                "figures": figures,
                "trir_count": trir_count,
                "trir_label": "",
            }

        subs = [r for r in rows if r["kind"] == "subcontractor"]
        return {
            "rows": rows,
            "unassigned": unassigned,
            "all_subcontractors": aggregate(
                "All subcontractor companies (subtotal — do not add; "
                "already in the company rows above)",
                "subcontractor",
                subs,
            ),
            "total": aggregate(
                "Main total (all hours and cases counted once)", "", [*rows, unassigned]
            ),
        }

    def _company_trir_text(self, row: CompanyRow) -> str:
        hours = Decimal(str(row["figures"]["hours"]))
        if row["trir_count"] is not None:
            return self._rate_text(row["trir_count"], hours)
        hij = row["figures"]["total_cases"] - row["figures"]["G"]
        return (
            f"{self._rate_text(hij, hours)} (H+I+J) / "
            f"{self._rate_text(row['figures']['total_cases'], hours)}"
            " (G+H+I+J) — choose the headline numerator in Settings"
        )

    def _companies_html(
        self,
        data: CompanyFiguresData,
        heading: str,
        scope: str = "all sites",
        *,
        legacy: bool = False,
    ) -> str:
        def line(row: CompanyRow, bold: bool = False) -> str:
            f = row["figures"]
            tag = "b" if bold else "td"
            ended = (
                f" (ended {esc(row['ended_date'])}: {esc(row['ended_reason'])})"
                if row.get("ended_date")
                else ""
            )
            dart_rate = self._rate_text(f["dart_cases"], Decimal(str(f["hours"])))
            return (
                f"<tr><{tag}>{esc(row['name'])}{ended}</{tag}>"
                f"<td>{esc(row['kind'])}</td><td>{row['workers']}</td>"
                f"<td>{esc(f['hours']) if legacy else display_hours(f['hours'])}</td>"
                f"<td>{f['total_cases']}</td>"
                f"<td>{f['dart_cases']}</td>"
                f"<td>{self._company_trir_text(row)}</td>"
                f"<td>{dart_rate}</td></tr>"
            )

        rows = "".join(line(r) for r in data["rows"])
        if any(r["kind"] == "subcontractor" for r in data["rows"]):
            rows += line(data["all_subcontractors"], bold=True)
        un = data["unassigned"]
        if (
            un["workers"]
            or Decimal(str(un["figures"]["hours"]))
            or un["figures"]["total_cases"]
            or un["permits"]
            or un.get("unmatched_permits")
        ):
            rows += line(un)
        rows += line(data["total"], bold=True)
        detail = (
            "<p class='small'>Permit and training counts below "
            "are all-time counts for the site scope shown; they "
            "are not limited to the period above.</p>"
        )
        for r in data["rows"] + [data["unassigned"]]:
            if r["worker_names"] or r["permits"] or r["training"]:
                detail += (
                    f"<p>{esc(r['name'])} workers: "
                    + (
                        ", ".join(esc(n) for n in r["worker_names"])
                        or "(none assigned)"
                    )
                    + f" · permits recorded: {r['permits']}"
                    + f" · training records: {r['training']}</p>"
                )
        unmatched = data["unassigned"].get("unmatched_permits") or {}
        if unmatched:
            detail += (
                "<p>Permits whose company text matches no "
                "company record, counted under No company "
                "assigned above: "
                + ", ".join(
                    f"{esc(k or '(blank)')} ({n})" for k, n in sorted(unmatched.items())
                )
                + ". Correct the permit company or create the "
                "company so they count under it.</p>"
            )
        return (
            f"<div class='card'><h2>{esc(heading)}</h2>"
            f"<p>Scope: {esc(scope)}</p>"
            "<table><tr><th>Company</th><th>Kind</th><th>Workers</th>"
            "<th>Hours</th><th>Recordable cases</th><th>DART cases</th>"
            "<th>TRIR</th><th>DART rate</th></tr>"
            f"{rows}</table>{detail}"
            "<p class='small'>Company view: each worker's hours and "
            "recordable cases count under their payroll company; "
            "correcting a worker's company moves that worker's hours "
            "and cases between company rows and is recorded under "
            "Corrections, while the main total counts every hour and "
            "case once and never changes. Issued reports stay frozen "
            "as issued. Recording duties for subcontractor workers "
            "you supervise day to day: 1904.31, "
            "<a href='https://www.osha.gov/laws-regs/regulations/"
            "standardnumber/1904/1904.31'>osha.gov</a>. Rate = cases "
            "× 200,000 ÷ hours.</p></div>"
        )
