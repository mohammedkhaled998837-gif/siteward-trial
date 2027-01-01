"""Issued-vs-live difference line for the monthly report."""

import json
from decimal import Decimal
from typing import TYPE_CHECKING

from .common import Connection, Row, esc
from .reports_common import Causes, Figures, period_figures, sum_figures


class ReportsMonthlyIssuedMixin:
    if TYPE_CHECKING:
        # Provided by the reports mixins in the combined app.
        def _figures_trir(
            self, conn: Connection, figures: Figures
        ) -> tuple[int | None, str]: ...

        def _rate_text(self, cases_count: int, hours: Decimal) -> str: ...

        def _reconciliation_causes(
            self, conn: Connection, issued: list[Row], noun: str
        ) -> Causes: ...

    def _issued_difference_line(
        self,
        conn: Connection,
        start: str,
        end: str,
        site_id: int | None,
        cases: list[Row],
        hours: Decimal,
    ) -> str:
        """One display line when the issued copy of this month
        differs from the live figures; numbers never change."""
        issued = conn.execute(
            "SELECT * FROM issued_reports WHERE kind='monthly' "
            "AND period_start=? AND period_end=? AND withdrawn=0 "
            "ORDER BY version DESC, id DESC LIMIT 1",
            (start, end),
        ).fetchone()
        if issued is None:
            return ""
        payload = json.loads(issued["payload"])
        if site_id:
            site_figs = [
                s["figures"] for s in payload["sites"] if s["site_id"] == site_id
            ]
            if not site_figs:
                return ""
            issued_figs = sum_figures(site_figs)
        else:
            issued_figs = payload["combined"]
        current_figs = period_figures(cases, hours)
        issued_count, _ = self._figures_trir(conn, issued_figs)
        current_count, _ = self._figures_trir(conn, current_figs)
        if issued_count is None or current_count is None:
            return ""
        issued_rate = self._rate_text(issued_count, Decimal(str(issued_figs["hours"])))
        current_rate = self._rate_text(current_count, hours)
        if issued_rate == current_rate and issued_count == current_count:
            return ""
        causes = self._reconciliation_causes(conn, [issued], "month")
        reasons = []
        for texts in causes.get(str(site_id) if site_id else "all", {}).values():
            for text in texts:
                if text not in reasons:
                    reasons.append(text)
        relevant_cases = {str(c["id"]) for c in cases}
        for site in payload["sites"]:
            if site_id is None or site["site_id"] == site_id:
                relevant_cases.update(site["cases"])
        dated = []
        for row in conn.execute(
            "SELECT entity_id, event, event_date, detail FROM audit_log "
            "WHERE entity='incident' AND event_date>? "
            "ORDER BY event_date, id",
            (issued["issued_date"],),
        ):
            if str(row["entity_id"]) not in relevant_cases:
                continue
            entry = f"{row['event']} on {row['event_date']}"
            if row["detail"]:
                entry += f" ({row['detail']})"
            if entry not in dated:
                dated.append(entry)
        reason = "; ".join(reasons + dated) or "figures corrected after issuing"
        return (
            f"<div class='warn'>Issued copy differs: issued version "
            f"{issued['version']} on {esc(issued['issued_date'])} shows "
            f"TRIR {issued_rate} issued, {current_rate} now. "
            f"Reason: {esc(reason)}.</div>"
        )
