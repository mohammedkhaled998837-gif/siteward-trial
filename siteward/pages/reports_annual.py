"""Annual report pages."""

import json
import unicodedata
from collections.abc import Mapping
from decimal import Decimal
from typing import Any

from .. import forms as formlib
from .. import store
from .common import Connection, Fields, Files, Response, esc
from .reports_common import (
    Payload,
    ReportsBaseMixin,
    figures_table,
    reconciliation_table,
    sum_figures,
)


class ReportsAnnualMixin(ReportsBaseMixin):
    @staticmethod
    def _typed_year(raw_year: str) -> int | None:
        """Year as typed, or None if it is not a calendar year.

        Arabic-Indic digits are read canonically; spellings int()
        silently accepts ("2_026", "+2027") are refused by name.
        """
        text = formlib.canonical_whole_number(raw_year)
        if text is None:
            return None
        if len(text.lstrip("0")) > 4:
            return None
        year = int(text)
        return year if 1 <= year <= 9999 else None

    def _annual_quarters(self, conn: Connection, year: int) -> list[dict[str, Any]]:
        quarters: list[dict[str, Any]] = []
        for quarter in (1, 2, 3, 4):
            start, end, _months = self._quarter_bounds(year, quarter)
            payload = self._period_payload(conn, start, end)
            quarters.append(
                {
                    "quarter": quarter,
                    "start": start,
                    "end": end,
                    "combined": payload["combined"],
                    "trir_count": payload["trir_count"],
                    "trir_label": payload["trir_label"],
                }
            )
        return quarters

    def _quarters_breakdown_html(
        self, quarters: list[dict[str, Any]], annual: Payload
    ) -> str:
        def row(
            label: str,
            period: str,
            figures: Mapping[str, Any],
            trir_count: int | None,
            bold: bool = False,
            rates: bool = True,
        ) -> str:
            hours = Decimal(str(figures["hours"]))
            hours_text = (
                f"{hours:.0f}" if hours == hours.to_integral_value() else str(hours)
            )
            if not rates:
                trir = "— (difference line; no rate)"
            elif trir_count is not None:
                trir = self._rate_text(trir_count, hours)
            else:
                hij = figures["H"] + figures["I"] + figures["J"]
                trir = (
                    f"{self._rate_text(hij, hours)} (H+I+J) / "
                    f"{self._rate_text(figures['total_cases'], hours)}"
                    " (G+H+I+J)"
                )
            tag = "b" if bold else "span"
            return (
                f"<tr><td><{tag}>{esc(label)}</{tag}></td>"
                f"<td>{esc(period)}</td><td>{hours_text}</td>"
                f"<td>{figures['total_cases']}</td>"
                f"<td>{figures['dart_cases']}</td>"
                f"<td>{trir}</td>"
                f"<td>{self._rate_text(figures['dart_cases'], hours) if rates else '—'}"
                "</td></tr>"
            )

        rows = "".join(
            row(
                f"Q{item['quarter']}",
                f"{item['start']} to {item['end']}",
                item["combined"],
                item["trir_count"],
            )
            for item in quarters
        )
        # A partial-overlap entry can be unallocated in every
        # quarter yet whole in the year (or the reverse), so the
        # quarter lines alone need not sum to the annual line.
        # Print the explicit difference so quarters + difference
        # = annual for hours, total cases, and DART cases.
        annual_fig = annual["combined"]
        diff = {
            "hours": str(
                Decimal(str(annual_fig["hours"]))
                - sum(Decimal(str(q["combined"]["hours"])) for q in quarters)
            ),
            "total_cases": annual_fig["total_cases"]
            - sum(q["combined"]["total_cases"] for q in quarters),
            "dart_cases": annual_fig["dart_cases"]
            - sum(q["combined"]["dart_cases"] for q in quarters),
            "H": annual_fig["H"] - sum(q["combined"]["H"] for q in quarters),
            "I": annual_fig["I"] - sum(q["combined"]["I"] for q in quarters),
            "J": annual_fig["J"] - sum(q["combined"]["J"] for q in quarters),
        }
        rows += row(
            "Difference / unallocated (add to quarters)",
            "annual minus quarters",
            diff,
            None,
            rates=False,
        )
        rows += row(
            "Annual (quarters + difference)",
            f"{quarters[0]['start']} to {quarters[-1]['end']}",
            annual["combined"],
            annual["trir_count"],
            bold=True,
        )
        return (
            "<div class='card'><h2>Quarters breakdown</h2>"
            "<table><tr><th>Quarter</th><th>Period</th><th>Hours</th>"
            "<th>Total cases</th><th>DART cases</th><th>TRIR</th>"
            f"<th>DART rate</th></tr>{rows}</table>"
            "<p class='small'>Each quarter rate comes from that "
            "quarter's cases and hours; the annual rate comes from "
            "annual cases and annual hours, never averaged from "
            "quarterly rates. Quarter lines plus the difference / "
            "unallocated line sum to the annual line (hours, total "
            "cases, and DART cases); do not add the annual line "
            "again.</p></div>"
        )

    def report_annual(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        # Presence is read as typed: a present-but-blank year is
        # refused by name, never silently replaced by the current
        # year, and a whitespace control character (VT, FF, NEL)
        # around the year is named by code instead of being
        # stripped into the clean year. Tab stays whitespace. An
        # absent year still opens the current year.
        if "year" not in q:
            raw_year = str(self.today_fn().year)
        else:
            raw_year = q["year"]
            bad = next(
                (
                    ch
                    for ch in raw_year
                    if ch != "\t" and unicodedata.category(ch) == "Cc"
                ),
                None,
            )
            if bad is not None:
                return self.html(
                    "Annual report",
                    self.errors_block(
                        [
                            (
                                "Typed year contains control character "
                                f"U+{ord(bad):04X}, which is not text; "
                                "no annual figures are shown."
                            )
                        ]
                    ),
                )
            if raw_year == "":
                return self.html(
                    "Annual report",
                    self.errors_block(
                        [
                            (
                                "year '' is blank, so no annual figures are "
                                "shown; type a calendar year (YYYY, 1-9999) "
                                "or open the annual report without a year "
                                "for the current year."
                            )
                        ]
                    ),
                )
        parsed = self._typed_year(raw_year)
        if parsed is None:
            return self.html(
                "Annual report",
                self.errors_block(
                    [f"year '{raw_year}' is not a calendar year (YYYY, 1-9999)."]
                ),
            )
        year = parsed
        start, end = f"{year:04d}-01-01", f"{year:04d}-12-31"
        payload = self._period_payload(conn, start, end)
        quarters = self._annual_quarters(conn, year)
        body = f"""
        <h1>Annual report — {year}</h1>
        <form method='get' class='card noprint'>
        <label>Year</label><input type='number' name='year' value='{year}'>
        <button>Show year</button></form>
        <p>{esc(start)} to {esc(end)}. Annual rates are computed from
        annual cases and annual hours, never averaged from quarterly
        rates.</p>"""
        body += figures_table(
            "All sites combined — year",
            payload["combined"],
            payload["trir_count"],
            payload["trir_label"],
        )
        body += self._site_figures_html(conn, payload, start, end)
        body += self._quarters_breakdown_html(quarters, payload)
        issued, missing, withdrawn = [], [], []
        for item in quarters:
            report, problem = self._issued_state(
                conn,
                "quarterly",
                item["start"],
                item["end"],
                f"Q{item['quarter']} {year} quarterly report",
            )
            if problem:
                withdrawn.append(problem)
            elif report is None:
                missing.append(
                    f"Q{item['quarter']} {year} ({item['start']} to {item['end']})"
                )
            else:
                issued.append(report)
        if missing or withdrawn:
            if missing:
                body += (
                    "<div class='warn'><b>No issued quarterly "
                    "report for:</b> "
                    + esc(", ".join(missing))
                    + ". Issue each quarter from the Quarterly "
                    "report screen; the annual reconciliation "
                    "needs the issued quarters, frozen as "
                    "issued.</div>"
                )
            for problem in withdrawn:
                body += (
                    "<div class='warn'><b>Withdrawn quarterly "
                    "report:</b> "
                    + esc(problem)
                    + ", so this annual report cannot be issued "
                    "against the superseded version.</div>"
                )
        else:
            issued_payloads = [json.loads(r["payload"]) for r in issued]
            issued_sum = sum_figures([p["combined"] for p in issued_payloads])
            causes = self._reconciliation_causes(conn, issued, "quarter")
            body += (
                "<p>Issued quarters: "
                + "; ".join(
                    f"Q{(int(r['period_start'][5:7]) - 1) // 3 + 1} "
                    f"version {r['version']} by {esc(r['issued_by'])}"
                    for r in issued
                )
                + ".</p>"
            )
            annual_kwargs = {
                "issued_label": "Sum of issued quarters",
                "current_label": "Year (current)",
                "frozen_text": "Issued quarterly reports are frozen as "
                "issued; a later correction appears here "
                "as a named, caused difference instead "
                "of rewriting the issued quarter.",
            }
            body += reconciliation_table(
                issued_sum,
                payload["combined"],
                causes,
                title="Reconciliation against issued quarters",
                **annual_kwargs,
            )
            body += self._reconciliation_by_site_html(
                issued_payloads, payload, causes, **annual_kwargs
            )
        body += f"""
        <form method='post' action='/reports/annual/issue'
        class='card noprint'><h2>Issue this annual report</h2>
        <p>Issuing freezes the figures and quarters breakdown above as
        issued by <b>{
            esc(store.current_manager(conn))
            or "(no safety manager recorded — set one in Settings)"
        }</b>.
        Later corrections never rewrite an issued annual report;
        re-issuing creates a new version beside it with a written
        reason.</p>
        <input type='hidden' name='year' value='{year}'>
        <label>Reason (required only when superseding an issued
        year)</label><input name='reason'>
        <button>Issue annual report</button></form>
        <p class='noprint'><button onclick='window.print()'>Print</button>
        · <a href='/reports'>Month-end</a> ·
        <a href='/reports/quarter?year={year}'>Quarterly report</a></p>"""
        return self.html("Annual report", body)

    def report_annual_issue(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method != "POST":
            return self.redirect("/reports/annual")
        raw_year = f.get("year", "")
        parsed = self._typed_year(raw_year)
        if parsed is None:
            return self.html(
                "Annual report",
                self.errors_block(
                    [
                        (
                            f"year '{raw_year}' is not a calendar year "
                            "(YYYY, 1-9999). Nothing was saved."
                        )
                    ]
                ),
            )
        year = parsed
        report_id, errors = self._issue_report(
            conn,
            "annual",
            f"{year:04d}-01-01",
            f"{year:04d}-12-31",
            f.get("reason", ""),
        )
        if errors:
            return self.html(
                "Annual report",
                self.errors_block(errors) + "<p><a href='/reports/annual?year="
                f"{year}'>Annual report</a></p>",
            )
        return self.redirect(f"/reports/issued/{report_id}")
