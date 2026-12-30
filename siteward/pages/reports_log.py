"""Report log view: splitting recordable cases into the main
figures vs the 1904.31 log view, its warning, the TRIR count
and rate text, and the cross-month hours allocation notice.
Split from reports_common.py by job; ReportsCommonMixin
inherits this.
"""

from decimal import Decimal

from .. import rules, store
from .common import Connection, Row, esc
from .reports_base import ReportsBaseMixin
from .reports_types import HoursBreakdown, incidence_rate


class ReportsLogMixin(ReportsBaseMixin):
    def _log_view(
        self, conn: Connection, cases: list[Row]
    ) -> tuple[int, list[tuple[Row, Row]], list[tuple[Row, Row | None]]]:
        """Split recordable cases main vs 1904.31 log view.

        Log view: payroll employees plus workers supervised day to
        day. A worker recorded as not supervised day to day stays in
        the main count only; a case whose worker/supervision is not
        recorded is unclassified, never guessed into the log view.
        Returns (log_count, not_supervised, unclassified), the last
        two as (case, worker-or-None) lists.
        """
        log_count = 0
        not_supervised: list[tuple[Row, Row]] = []
        unclassified: list[tuple[Row, Row | None]] = []
        for case in cases:
            worker = conn.execute(
                "SELECT * FROM workers WHERE employee_id=?",
                (case["worker_employee_id"],),
            ).fetchone()
            supervised = (
                (worker["day_to_day_supervised"] or "").strip().lower()
                if worker
                else ""
            )
            if worker and (
                (worker["employment_type"] or "").strip().lower() == "employee"
                or supervised == "yes"
            ):
                log_count += 1
            elif worker and supervised == "no":
                not_supervised.append((case, worker))
            else:
                unclassified.append((case, worker))
        return log_count, not_supervised, unclassified

    def _log_view_warning(self, conn: Connection, cases: list[Row]) -> str:
        _log, not_supervised, unclassified = self._log_view(conn, cases)
        out = ""
        if not_supervised:
            named = "; ".join(
                f"case {esc(c['case_number'] or c['id'])} "
                f"({esc(w['employee_id'])} "
                f"{'Privacy Case' if c['privacy_case'] else esc(w['full_name'])})"
                for c, w in not_supervised
            )
            out += (
                "<div class='warn'><b>1904.31 warning:</b> "
                f"{named} — worker not supervised day to day by this "
                "company, so the case is counted in the main total "
                "above but not in the log-view count. The recording "
                "employer is the employer who supervises the worker "
                "day to day; coordinate with the payroll employer so "
                "the case is recorded once, on one log "
                f"(<a href='{rules.OSHA_1904_31}'>1904.31</a>). "
                "If supervision was recorded wrong, correct it on "
                "the worker screen and this warning clears.</div>"
            )
        if unclassified:
            named = "; ".join(
                f"case {esc(c['case_number'] or c['id'])} "
                f"({esc(c['worker_employee_id'] or 'no worker recorded')})"
                for c, _w in unclassified
            )
            out += (
                "<div class='warn'><b>Log view cannot classify:</b> "
                f"{named} — employment type / day-to-day supervision "
                "is not recorded, so the case is in the main total "
                "but not guessed into the log-view count. Record it "
                "on the worker screen "
                f"(<a href='{rules.OSHA_1904_31}'>1904.31</a>).</div>"
            )
        return out

    def _trir_count(self, conn: Connection, cases: list[Row]) -> tuple[int | None, str]:
        """(count, label) or (None, label) when the user must choose."""
        deaths = sum(1 for c in cases if c["outcome"] == "G")
        choice = store.get_setting(conn, "trir_numerator")
        if choice == "HIJ":
            return len(cases) - deaths, "H + I + J (forms-package worksheet)"
        if choice == "GHIJ":
            return len(cases), "G + H + I + J (including deaths)"
        if deaths == 0:
            return len(cases), "H + I + J = G + H + I + J (no deaths)"
        return None, "not chosen"

    def _rate_text(self, cases_count: int, hours: Decimal) -> str:
        rate = incidence_rate(cases_count, hours)
        return "—" if rate is None else f"{rate:.2f}"

    def _per_million_text(self, cases_count: int, hours: Decimal) -> str:
        """Rate per 1,000,000 hours; undefined at zero hours."""
        rate = rules.incidence_rate(cases_count, hours, base=1000000)
        return "—" if rate is None else f"{rate:.2f}"

    def _ltifr_text(self, lost_time_cases: int, hours: Decimal) -> str:
        return self._per_million_text(lost_time_cases, hours)

    def _trifr_text(self, recordable_cases: int, hours: Decimal) -> str:
        return self._per_million_text(recordable_cases, hours)

    def _allocation_notice(self, breakdown: HoursBreakdown) -> str:
        """Report text naming the chosen allocation method and any
        partial/cross-month hours period, so a rate never silently
        rests on an invented split. Shown whenever unallocated
        hours exist, even if no entry crosses a month. Each entry
        prints allocated + unallocated + outside = entry hours."""
        entries = breakdown.get("partial") or breakdown["cross_month"]
        seen = {c["id"] for c in entries}
        entries = entries + [c for c in breakdown["cross_month"] if c["id"] not in seen]
        if not entries and not breakdown["unallocated"]:
            return ""
        periods = "; ".join(
            f"{c['period_start']} to {c['period_end']} "
            f"({c['hours']} hours = {c['allocated']} allocated here"
            f" + {c['unallocated']} unallocated"
            f" + {c.get('outside', '0')} outside this period)"
            for c in entries
        )
        if breakdown["allocation"]:
            method = "Hours allocation: " + breakdown["allocation_label"] + "."
        else:
            method = (
                "Hours allocation is not chosen "
                "in Settings, so the share inside this period "
                "is unallocated instead of guessed; choose a "
                "method in Settings."
            )
        return (
            "<div class='warn'><b>Partial/cross-month hours period"
            f"{'s' if len(entries) > 1 else ''}"
            f":</b> {esc(periods)}. {esc(method)}</div>"
        )
