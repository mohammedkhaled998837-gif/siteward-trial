"""Shared helpers for the report pages."""

import json
import unicodedata
from decimal import Decimal
from typing import Any

from .. import forms as formlib
from .. import store
from ..forms_tables import display_hours
from .common import Connection, Fields, Row
from .reports_base import ReportsBaseMixin
from .reports_log import ReportsLogMixin
from .reports_types import (
    CaseFigure,
    Causes,
    CrossMonthHours,
    Figures,
    HoursBreakdown,
    Payload,
    PlanSummary,
    case_figure,
    figures_table,
    hours_breakdown,
    hours_total,
    incidence_rate,
    period_figures,
    plan_summary,
    reconciliation_table,
    recordable_cases,
    sum_figures,
)

__all__ = [
    "CaseFigure",
    "Causes",
    "CrossMonthHours",
    "Figures",
    "HoursBreakdown",
    "Payload",
    "PlanSummary",
    "ReportsBaseMixin",
    "ReportsCommonMixin",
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


class ReportsCommonMixin(ReportsLogMixin):
    def _report_errors(self, conn: Connection, q: Fields) -> list[str]:
        """Named refusal for bad report parameters: a
        non-numeric/ghost site or a bad/reversed period must say
        what is wrong, never 500 or silent empty figures. A site
        number too large for a stored id does not exist either,
        and is named without handing it to the database."""
        errors: list[str] = []
        # Presence is read as typed: a present blank start/end/site
        # is refused naming the blank field, never silently the
        # current month / all sites (only absence means those), and
        # a control character is named by field and code instead of
        # being trimmed into the clean value. Tab stays whitespace.
        poisoned: set[str] = set()
        for field in ("start", "end", "site"):
            if field not in q:
                continue
            typed = q[field]
            bad = next(
                (ch for ch in typed if ch != "\t" and unicodedata.category(ch) == "Cc"),
                None,
            )
            if bad is not None:
                poisoned.add(field)
                errors.append(
                    f"Typed {field} contains control character "
                    f"U+{ord(bad):04X}, which is not text; "
                    "no figures are shown or produced."
                )
            elif not typed.strip(" \t"):
                poisoned.add(field)
                errors.append(
                    f"Typed {field} is blank; type the {field} or "
                    "leave it out of the address. No figures are "
                    "shown or produced for a blank value."
                )
        site_param = q.get("site", "all")
        if "site" not in poisoned and site_param not in ("all", ""):
            # One whole-number guard: a superscript digit passes
            # isdigit() but int() raises on it, and Arabic-Indic
            # digits are read in their canonical spelling.
            canonical = formlib.canonical_whole_number(site_param)
            digits = (canonical or "").lstrip("0") or "0"
            if canonical is None:
                errors.append(
                    f"site '{site_param}' does not exist; choose a "
                    "site from the list or all sites."
                )
            elif (
                len(digits) > 19
                or int(digits) > 9223372036854775807
                or conn.execute(
                    "SELECT 1 FROM sites WHERE id=?", (int(digits),)
                ).fetchone()
                is None
            ):
                errors.append(
                    f"site {site_param} does not exist; choose a "
                    "site from the list or all sites."
                )
        start = (q.get("start") or "").strip(" \t")
        end = (q.get("end") or "").strip(" \t")
        for field, value in (("start", start), ("end", end)):
            if field not in poisoned and value and not self.valid_date(value):
                errors.append(f"{field} '{value}' is not a valid date (YYYY-MM-DD).")
        if self.valid_date(start) and self.valid_date(end) and start > end:
            errors.append(
                f"start {start} is after end {end}; the period is "
                "reversed, so no figures are shown."
            )
        return errors

    def _report_data(
        self, conn: Connection, q: Fields
    ) -> tuple[str, str, str, int | None, list[Row], Decimal, int, HoursBreakdown]:
        today = self.today_fn()
        start = (q.get("start") or "").strip(" \t") or today.replace(day=1).isoformat()
        end = (q.get("end") or "").strip(" \t") or today.isoformat()
        site_param = q.get("site", "all")
        # Callers refuse a bad site by name first (_report_errors);
        # the canonical spelling is what reaches the database.
        site_id = (
            None
            if site_param in ("all", "")
            else int(formlib.canonical_whole_number(site_param) or "0")
        )
        cases = recordable_cases(conn, start, end, site_id)
        breakdown = hours_breakdown(conn, start, end, site_id)
        hours = breakdown["total"]
        dart_cases = sum(1 for c in cases if c["outcome"] in ("H", "I"))
        return (start, end, site_param, site_id, cases, hours, dart_cases, breakdown)

    def _figures_trir(
        self, conn: Connection, figures: Figures
    ) -> tuple[int | None, str]:
        choice = store.get_setting(conn, "trir_numerator")
        if choice == "HIJ":
            return (
                figures["H"] + figures["I"] + figures["J"],
                "H + I + J (forms-package worksheet)",
            )
        if choice == "GHIJ":
            return figures["total_cases"], "G + H + I + J (including deaths)"
        if figures["G"] == 0:
            return (figures["total_cases"], "H + I + J = G + H + I + J (no deaths)")
        return None, "not chosen"

    def _period_payload(self, conn: Connection, start: str, end: str) -> Payload:
        sites: list[dict[str, Any]] = []
        combined_cases: list[Row] = []
        for site in conn.execute("SELECT * FROM sites ORDER BY name"):
            if site["opened_date"] and site["opened_date"] > end:
                continue
            cases = recordable_cases(conn, start, end, site["id"])
            breakdown = hours_breakdown(conn, start, end, site["id"])
            hours = breakdown["total"]
            if not cases and hours == 0 and site["opened_date"] > start:
                # Opened inside the period with nothing yet: still named.
                pass
            combined_cases.extend(cases)
            entries = breakdown["entries"]
            figures = period_figures(cases, hours)
            site_trir, site_label = self._figures_trir(conn, figures)
            sites.append(
                {
                    "site_id": site["id"],
                    "name": site["name"],
                    "opened_date": site["opened_date"],
                    "closed_date": site["closed_date"],
                    "figures": figures,
                    "trir_count": site_trir,
                    "trir_label": site_label,
                    "hours_entries": entries,
                    "hours_details": breakdown["entry_details"],
                    "hours_allocation": breakdown["allocation"],
                    "hours_allocation_label": breakdown["allocation_label"],
                    "cross_month_hours": breakdown["cross_month"],
                    "unallocated_hours": str(breakdown["unallocated"]),
                    "outside_hours": str(breakdown.get("outside", Decimal(0))),
                    "entry_hours_overlapping_period": str(
                        breakdown.get("entry_hours", Decimal(0))
                    ),
                    "cases": {str(c["id"]): case_figure(c) for c in cases},
                }
            )
        combined = sum_figures([s["figures"] for s in sites])
        trir_count, trir_label = self._figures_trir(conn, combined)
        return {
            "hours_display": 2,
            "start": start,
            "end": end,
            "sites": sites,
            "combined": combined,
            "trir_count": trir_count,
            "trir_label": trir_label,
        }

    def _site_figures_html(
        self, conn: Connection, payload: Payload, start: str, end: str
    ) -> str:
        """Per-site figures tables with opened/closed notes."""
        body = ""
        for site in payload["sites"]:
            figures = site["figures"]
            trir_count, trir_label = self._figures_trir(conn, figures)
            note = ""
            if site["opened_date"] and site["opened_date"] > start:
                note = f" (opened {site['opened_date']})"
            if site["closed_date"] and site["closed_date"] <= end:
                note += f" (closed {site['closed_date']})"
            body += figures_table(site["name"] + note, figures, trir_count, trir_label)
        return body

    def _reconciliation_data(
        self, conn: Connection, issued: list[Row], noun: str
    ) -> Payload:
        """Freeze the baseline and explanations, never live HTML or database links."""
        issued_payloads = [json.loads(r["payload"]) for r in issued]
        issued_by_site: dict[int, dict[str, Any]] = {}
        for issued_payload in issued_payloads:
            for site in issued_payload["sites"]:
                key = site["site_id"]
                issued_by_site.setdefault(key, {"name": site["name"], "figures": []})
                issued_by_site[key]["figures"].append(site["figures"])
        return {
            "noun": noun,
            "combined": sum_figures([p["combined"] for p in issued_payloads]),
            "sites": [
                {
                    "site_id": key,
                    "name": site["name"],
                    "figures": sum_figures(site["figures"]),
                }
                for key, site in issued_by_site.items()
            ],
            "causes": self._reconciliation_causes(conn, issued, noun),
        }

    def _reconciliation_html(self, baseline: Payload, payload: Payload) -> str:
        causes = baseline["causes"]
        table_kwargs = {}
        title = None
        if baseline["noun"] == "quarter":
            title = "Reconciliation against issued quarters"
            table_kwargs = {
                "issued_label": "Sum of issued quarters",
                "current_label": "Year (current)",
                "frozen_text": "Issued quarterly reports are frozen as "
                "issued; a later correction appears here "
                "as a named, caused difference instead "
                "of rewriting the issued quarter.",
            }
        body = reconciliation_table(
            baseline["combined"],
            payload["combined"],
            causes.get("all", {}),
            title=title,
            **table_kwargs,
        )
        issued_by_site = {s["site_id"]: s for s in baseline["sites"]}
        current_by_site = {s["site_id"]: s for s in payload["sites"]}
        for site_id in sorted(set(issued_by_site) | set(current_by_site)):
            issued_site = (
                issued_by_site[site_id]["figures"]
                if site_id in issued_by_site
                else sum_figures([])
            )
            current_site = (
                current_by_site[site_id]["figures"]
                if site_id in current_by_site
                else sum_figures([])
            )
            name = (
                current_by_site[site_id]["name"]
                if site_id in current_by_site
                else issued_by_site[site_id]["name"]
            )
            body += reconciliation_table(
                issued_site,
                current_site,
                causes.get(str(site_id), {}),
                title=f"Reconciliation — {name}",
                **table_kwargs,
            )
        return body

    def _reconciliation_causes(
        self, conn: Connection, issued: list[Row], noun: str
    ) -> Causes:
        """Named causes for current-vs-issued differences, per period.

        issued: issued_reports rows (monthlies for a quarter, quarters
        for a year); noun is 'month' or 'quarter' for the wording.
        """
        causes: Causes = {}

        for report in issued:
            issued_payload = json.loads(report["payload"])
            if noun == "month":
                period_label = report["period_start"][:7]
            else:
                period_label = (
                    f"Q{(int(report['period_start'][5:7]) - 1) // 3 + 1} "
                    f"{report['period_start'][:4]}"
                )
            current = self._period_payload(
                conn, report["period_start"], report["period_end"]
            )
            before = {s["site_id"]: s for s in issued_payload["sites"]}
            after = {s["site_id"]: s for s in current["sites"]}
            if "hours_display" not in issued_payload:
                self._legacy_hours_details(conn, report, before, after)
            for site_id in sorted(before.keys() | after.keys()):
                self._site_causes(
                    causes,
                    before.get(site_id, {}),
                    after.get(site_id, {}),
                    period_label,
                    noun,
                )
        return causes

    @staticmethod
    def _legacy_hours_details(
        conn: Connection,
        report: Row,
        before: dict[int, Payload],
        after: dict[int, Payload],
    ) -> None:
        """Identify removed pre-0.2.1 entries without rewriting a snapshot."""
        missing = set()
        for site_id, site in before.items():
            details = {str(e["id"]): e for e in site.get("cross_month_hours", [])}
            site["hours_details"] = details
            live = after.get(site_id, {}).get("hours_entries", {})
            for eid in site["hours_entries"]:
                if eid not in live and eid not in details:
                    missing.add((site_id, eid))
        if not missing:
            return
        # Reversed imports keep the original employee and period. SQLite
        # can reuse an ID, so avoid guessing between conflicting matches.
        matches: dict[tuple[int, str], set[tuple[str, str, str]]] = {}
        for batch in conn.execute(
            "SELECT reversal FROM applied_files WHERE kind='hours' AND applied_date<=?",
            (report["issued_date"],),
        ):
            for entry in json.loads(batch["reversal"] or "{}").get("hours_entries", []):
                key = (entry["site_id"], str(entry["id"]))
                if (
                    key in missing
                    and entry["period_start"] <= report["period_end"]
                    and entry["period_end"] >= report["period_start"]
                ):
                    matches.setdefault(key, set()).add(
                        (
                            entry["employee_id"],
                            entry["period_start"],
                            entry["period_end"],
                        )
                    )
        for (site_id, eid), candidates in matches.items():
            if len(candidates) == 1:
                employee, start, end = candidates.pop()
                before[site_id]["hours_details"][eid] = {
                    "employee_id": employee,
                    "period_start": start,
                    "period_end": end,
                }

    @staticmethod
    def _site_causes(
        causes: Causes,
        previous: Payload,
        current: Payload,
        period_label: str,
        noun: str,
    ) -> None:
        site = current or previous

        def add_cause(label: str, text: str) -> None:
            for scope in ("all", str(site["site_id"])):
                lines = causes.setdefault(scope, {}).setdefault(label, [])
                lines.append(f"{site['name']}: {text}")

        outcome_labels = {
            "G": "deaths",
            "H": "days-away cases",
            "I": "restriction cases",
            "J": "other cases",
        }
        issued_cases = previous.get("cases", {})
        current_cases = current.get("cases", {})
        for case_id in sorted(set(issued_cases) | set(current_cases), key=int):
            old: Any = issued_cases.get(case_id)
            new: Any = current_cases.get(case_id)
            if old == new:
                continue
            ref = new or old
            name = (
                f"case {ref['case_number'] or '#' + case_id} "
                f"({ref['description']}, incident "
                f"{ref['incident_date']})"
            )
            if old is None or new is None:
                direction = "entered" if old is None else "left"
                text = (
                    f"{name} {direction} the {period_label} figures "
                    f"after that {noun} was issued"
                )
                outcome = ref["outcome"]
                add_cause(f"{outcome} {outcome_labels[outcome]}", text)
                add_cause("Total cases", text)
                if outcome in ("H", "I"):
                    add_cause("DART cases (H+I)", text)
                if ref["K"]:
                    add_cause("K days away", text)
                if ref["L"]:
                    add_cause("L restricted days", text)
                add_cause(f"{ref['type']} cases", text)
            else:
                text = (
                    f"{name} reclassified {old['outcome']} -> "
                    f"{new['outcome']} after {period_label} was "
                    f"issued (K {old['K']} -> {new['K']}, "
                    f"L {old['L']} -> {new['L']})"
                )
                if old["outcome"] != new["outcome"]:
                    for outcome in (old["outcome"], new["outcome"]):
                        add_cause(f"{outcome} " + outcome_labels[outcome], text)
                    if (old["outcome"] in ("H", "I")) != (new["outcome"] in ("H", "I")):
                        add_cause("DART cases (H+I)", text)
                if old["K"] != new["K"]:
                    add_cause("K days away", text)
                if old["L"] != new["L"]:
                    add_cause("L restricted days", text)
                if old["type"] != new["type"]:
                    add_cause(f"{old['type']} cases", text)
                    add_cause(f"{new['type']} cases", text)

        issued_entries = previous.get("hours_entries", {})
        current_entries = current.get("hours_entries", {})
        for eid in sorted(issued_entries.keys() | current_entries.keys(), key=int):
            before = Decimal(issued_entries.get(eid, "0"))
            after = Decimal(current_entries.get(eid, "0"))
            if before == after:
                continue
            entry = current.get("hours_details", {}).get(eid) or previous.get(
                "hours_details", {}
            ).get(eid)
            if entry:
                who = entry["employee_id"] or "site total"
                period = f"{entry['period_start']} to {entry['period_end']}"
            else:
                # A deleted entry in a pre-0.2.1 snapshot may have only an ID.
                who, period = "worker or site total unknown", period_label
            add_cause(
                "Hours",
                f"hours entry #{eid} ({who}, {period}): "
                f"{display_hours(before)} -> {display_hours(after)} hours "
                f"allocated in {period_label}",
            )
