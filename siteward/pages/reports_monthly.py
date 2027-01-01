"""Monthly report pages."""

from .. import rules, store
from ..forms_tables import display_hours
from .common import Connection, Fields, Files, Response, esc
from .reports_common import hours_total, plan_summary, recordable_cases
from .reports_monthly_csv import ReportsMonthlyCsvMixin
from .reports_monthly_issued import ReportsMonthlyIssuedMixin
from .reports_monthly_rates import (
    _mean_text,
    _median_text,
    mean_dart_days,
    median_dart_days,
)

__all__ = [
    "ReportsMonthlyMixin",
    "mean_dart_days",
    "median_dart_days",
]


class ReportsMonthlyMixin(ReportsMonthlyCsvMixin, ReportsMonthlyIssuedMixin):
    def reports(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        errors = list(self._address_errors) + self._report_errors(conn, q)
        if errors:
            return self.html(
                "Month-end report",
                "<h1>Month-end rates and report</h1>"
                + self.errors_block(errors)
                + "<p>No figures are shown for a period or "
                "site that does not exist.</p>",
                "400 Bad Request",
            )
        (start, end, site_param, site_id, cases, hours, dart, breakdown) = (
            self._report_data(conn, q)
        )
        site_name = "All sites"
        if site_id:
            row = conn.execute(
                "SELECT name FROM sites WHERE id=?", (site_id,)
            ).fetchone()
            site_name = row["name"] if row else "?"
        body = f"""
        <h1>Month-end rates and report</h1>
        <form method='get' class='card noprint'>
        <label>Site</label><select name='site'>
        {self.site_options(conn, site_param, include_all=True)}</select>
        <div class='grid'><div><label>Period start</label>
        <input type='date' name='start' value='{esc(start)}'></div>
        <div><label>Period end</label>
        <input type='date' name='end' value='{esc(end)}'></div></div>
        <button>Show report</button></form>
        <div class='card'><h2>{esc(site_name)} — {esc(start)} to {esc(end)}</h2>"""
        body += self._orphan_warning(self._orphan_hours(conn, start, end, site_id))
        body += self._allocation_notice(breakdown)
        body += self._issued_difference_line(conn, start, end, site_id, cases, hours)
        plan_rows = conn.execute(
            "SELECT o.*,i.title,i.owner,i.item_type,s.name site_name "
            "FROM plan_occurrences o JOIN plan_items i ON i.id=o.item_id "
            "JOIN sites s ON s.id=i.site_id WHERE o.due_date>=? "
            "AND o.due_date<=? ORDER BY o.due_date,o.id",
            (start, end),
        ).fetchall()
        if site_id:
            plan_rows = [r for r in plan_rows if r["site_name"] == site_name]
        ps = plan_summary(plan_rows, end)
        body += (
            f"<div class='card'><h2>Inspection plan</h2><p>"
            f"{ps['planned']} = {ps['on_time']} + {ps['late']} + "
            f"{ps['missed']} + {ps['overdue']} + {ps['not_yet']} + "
            f"{ps['cancelled']} (on time + late + missed + overdue "
            f"+ not yet due + cancelled-with-reason); denominator "
            f"{ps['denominator']}; completion {ps['completion']}; "
            f"on time {ps['on_time_pct']}; event-triggered "
            f"{ps['event']} (subset of planned {ps['planned']} "
            f"— do not add).</p></div>"
        )
        if hours <= 0:
            # Hours may exist but allocate nothing here — e.g.
            # imported 2026-12-01..2026-12-31 while the default
            # period ends 2026-12-30. Saying "import hours
            # first" then invites a duplicate import; name the
            # periods that do exist instead.
            existing_sql = (
                "SELECT period_start, period_end, COUNT(*) n FROM hours_entries"
            )
            existing_params: tuple[int, ...] = ()
            if site_id:
                existing_sql += " WHERE site_id=?"
                existing_params = (site_id,)
            existing = conn.execute(
                existing_sql + " GROUP BY period_start, period_end "
                "ORDER BY period_start, period_end",
                existing_params,
            ).fetchall()
            if existing:
                periods = "; ".join(
                    f"{esc(r['period_start'])} to {esc(r['period_end'])}"
                    f" ({r['n']} entr{'y' if r['n'] == 1 else 'ies'})"
                    for r in existing
                )
                body += (
                    f"<div class='warn'><b>Hours exist for "
                    f"{esc(site_name)} ({periods}), but none are "
                    f"allocated to this period ({esc(start)} to "
                    f"{esc(end)})</b> under the hours allocation "
                    f"({esc(breakdown['allocation_label'])}), so no "
                    "rate is printed over a zero or guessed "
                    "denominator. Widen the report period to cover "
                    "an imported period, or check the allocation "
                    "in <a href='/settings'>Settings</a> — do not "
                    "import the same hours again.</div>"
                )
            else:
                body += (
                    f"<div class='warn'><b>No hours imported for "
                    f"{esc(site_name)} in this period</b>, so no rate is "
                    "printed over a zero or guessed denominator. Import "
                    "hours first (<a href='/import'>Import</a>).</div>"
                )
        figures = self._monthly_figures(conn, start, end, site_id, cases)
        deaths = figures["deaths"]
        days_away_cases = figures["days_away_cases"]
        restricted_cases = figures["restricted_cases"]
        lost_time_cases = figures["lost_time_cases"]
        severity_days = figures["severity_days"]
        near_misses = figures["near_misses"]
        median_days = figures["median_days"]
        mean_days = figures["mean_days"]
        shown_hours = display_hours(hours)
        trir_count, trir_label = self._trir_count(conn, cases)
        if trir_count is None:
            trir_row = (
                f"<tr><th>TRIR, columns H + I + J = {len(cases) - deaths} "
                f"× 200,000 ÷ {shown_hours}</th>"
                f"<td><b>{self._rate_text(len(cases) - deaths, hours)}</b></td></tr>"
                f"<tr><th>TRIR, columns G + H + I + J = {len(cases)} "
                f"× 200,000 ÷ {shown_hours}</th>"
                f"<td><b>{self._rate_text(len(cases), hours)}</b></td></tr>"
                "<tr><td colspan='2'>OSHA sources differ on whether deaths "
                "are in the TRIR numerator; both are shown. Choose the "
                "headline numerator in <a href='/settings'>Settings</a>.</td></tr>"
            )
        else:
            trir_row = (
                f"<tr><th>TRIR ({trir_label}) = {trir_count} × 200,000 "
                f"÷ {shown_hours}</th>"
                f"<td><b>{self._rate_text(trir_count, hours)}</b></td></tr>"
            )
        if trir_count is None:
            trifr_row = (
                f"<tr><th>TRIFR, columns H + I + J = {len(cases) - deaths} "
                f"× 1,000,000 ÷ {shown_hours}</th>"
                f"<td><b>{self._trifr_text(len(cases) - deaths, hours)}</b>"
                "</td></tr>"
                f"<tr><th>TRIFR, columns G + H + I + J = {len(cases)} "
                f"× 1,000,000 ÷ {shown_hours}</th>"
                f"<td><b>{self._trifr_text(len(cases), hours)}</b></td></tr>"
            )
        else:
            trifr_row = (
                f"<tr><th>TRIFR ({trir_label}) = {trir_count} × 1,000,000 "
                f"÷ {shown_hours}</th>"
                f"<td><b>{self._trifr_text(trir_count, hours)}</b></td></tr>"
            )
        dart_rate_text, dafw_rate_text, restricted_rate_text = self._dart_rate_texts(
            dart, days_away_cases, restricted_cases, hours
        )
        log_count, _ns, _un = self._log_view(conn, cases)
        body += self._log_view_warning(conn, cases)
        main_cases_row = (
            "<tr><th>Main recordable cases (all workers on "
            f"site)</th><td>{len(cases)}</td></tr>"
        )
        log_cases_row = (
            "<tr><th>Log-view recordable cases (1904.31: "
            "payroll employees + workers supervised day to "
            f"day)</th><td>{log_count}</td></tr>"
        )
        (w_start, w_end, w_hours, w_cases, w_dart, w_trir, w_deaths) = self._rolling12(
            conn, end, site_id
        )
        window_hours = display_hours(w_hours)
        if w_trir is None:
            rolling_trir_row = (
                f"<tr><th>Rolling TRIR, columns H + I + J = "
                f"{w_cases - w_deaths} × 200,000 ÷ {window_hours}</th>"
                f"<td><b>{self._rate_text(w_cases - w_deaths, w_hours)}</b>"
                "</td></tr>"
                f"<tr><th>Rolling TRIR, columns G + H + I + J = "
                f"{w_cases} × 200,000 ÷ {window_hours}</th>"
                f"<td><b>{self._rate_text(w_cases, w_hours)}</b></td></tr>"
            )
        else:
            rolling_trir_row = (
                f"<tr><th>Rolling TRIR = {w_trir} × 200,000 "
                f"÷ {window_hours}</th>"
                f"<td><b>{self._rate_text(w_trir, w_hours)}</b></td></tr>"
            )
        rolling_rows = (
            f"<tr><th>Rolling 12 months ({w_start} to {w_end}) "
            f"hours</th><td>{window_hours}</td></tr>"
            f"<tr><th>Rolling recordable cases</th><td>{w_cases}</td></tr>"
            f"<tr><th>Rolling DART cases</th><td>{w_dart}</td></tr>"
            f"{rolling_trir_row}"
            f"<tr><th>Rolling DART rate = {w_dart} × 200,000 "
            f"÷ {window_hours}</th>"
            f"<td><b>{self._rate_text(w_dart, w_hours)}</b></td></tr>"
        )
        body += f"""
        <table>
        <tr><th>Total hours worked (imported)</th><td>{shown_hours}</td></tr>
        {main_cases_row}
        {log_cases_row}
        <tr><th>Deaths (column G, shown separately)</th><td>{deaths}</td></tr>
        <tr><th>DART cases (days away / restriction / transfer)</th><td>{dart}</td></tr>
        {trir_row}
        <tr><th>DART rate = {dart} × 200,000 ÷ {shown_hours}</th>
        <td><b>{dart_rate_text}</b></td></tr>
        <tr><th>Days-away cases (column H, DAFW)</th>
        <td>{days_away_cases}</td></tr>
        <tr><th>DAFW rate = {days_away_cases} × 200,000 ÷ {shown_hours}</th>
        <td><b>{dafw_rate_text}</b></td></tr>
        <tr><th>Job transfer / restriction cases (column I)</th>
        <td>{restricted_cases}</td></tr>
        <tr><th>Restricted rate = {restricted_cases} × 200,000 ÷ {shown_hours}</th>
        <td><b>{restricted_rate_text}</b></td></tr>
        <tr><th>Lost-time cases (fatalities + days away,
        columns G + H)</th><td>{lost_time_cases}</td></tr>
        <tr><th>LTIFR = {lost_time_cases} × 1,000,000 ÷ {shown_hours}</th>
        <td><b>{self._ltifr_text(lost_time_cases, hours)}</b></td></tr>
        {trifr_row}
        <tr><th>Severity days (columns K + L)</th><td>{severity_days}</td></tr>
        <tr><th>Severity rate = {severity_days} × 200,000 ÷ {shown_hours}</th>
        <td><b>{self._rate_text(severity_days, hours)}</b></td></tr>
        <tr><th>Median DART days per case (columns K + L, cases
        H + I)</th><td><b>{_median_text(median_days)}</b></td></tr>
        <tr><th>Mean DART days per case (columns K + L, cases
        H + I)</th><td><b>{_mean_text(mean_days)}</b></td></tr>
        <tr><th>Near misses reported in period (live; not recordable
        cases)</th><td>{near_misses}</td></tr>
        <tr><th>Near-miss rate = {near_misses} × 200,000 ÷ {shown_hours}</th>
        <td><b>{self._rate_text(near_misses, hours)}</b></td></tr>
        {rolling_rows}
        </table>
        <p class='small'>Rate = cases × 200,000 ÷ hours worked; 200,000 hours
        is 100 full-time workers (40 hours × 50 weeks). DART counts cases
        with days away, restriction or transfer (columns H + I). Beside
        it the DAFW rate counts days-away cases only (column H, with or
        without later restriction), the case type BLS publishes beside
        DART (https://www.bls.gov/news.release/archives/osh_01222026.pdf);
        the death, restricted-only (I) and other recordable (J) cases
        never enter it, and it is undefined at zero hours, never 0.
        Beside it the restricted rate counts job-transfer-or-
        restriction-only cases (column I) on the same base, the other
        case type BLS publishes beside DART, so DAFW plus restricted
        is the DART rate; the two parts are rounded in cents by
        largest remainder so the printed parts sum to the printed
        DART rate, so a part can differ by 0.01 from rounding it
        alone; the death, days-away (H) and other
        recordable (J) cases never enter it, and it is undefined at
        zero hours, never 0. The
        LTIFR (lost-time injury frequency rate) counts fatalities plus
        days-away cases (columns G + H) per 1,000,000 hours worked, the
        ILO 16th ICLS (1998) frequency-rate base; restricted (I) and
        other recordable (J) cases are excluded, definitions differ by
        country so the numerator is named in the row, and the rate is
        undefined at zero hours, never 0. The TRIFR (total recordable
        injury frequency rate) puts the same chosen TRIR numerator over
        the same per-million-hours base beside the LTIFR, so a client
        asking per million hours gets both the lost-time and the total
        recordable figure; when the numerator is not chosen both
        numerators are shown, as for TRIR, and it is undefined at zero
        hours, never 0. The
        severity rate puts the days themselves (columns K + L) over the
        same 200,000-hour base, so a few long cases are not hidden
        behind a low case count; it is undefined at zero hours, never
        0. Beside it the median DART days per case (K + L over the
        H + I cases, the median BLS uses to summarise how long cases
        last) shows the typical case length, and the mean DART days
        per case beside it (the mean BLS publishes in the same
        table) shows the average, so a few long cases are not
        hidden behind the median; both undefined when there is
        no DART case, never 0. Beside them the median days away
        per days-away case (column K over the H cases, the
        median days away from work BLS publishes in the same
        table) shows the typical days-away case apart from
        restricted-only cases, whose days never enter it;
        undefined when there is no days-away case, never 0.
        Beside it the median restriction days per
        restriction-only case (column L over the I cases, the
        median days of job transfer or restriction BLS
        publishes for DJTR cases in the same table) shows the
        typical restriction-only case apart from days-away
        cases, whose later restriction days never enter it;
        undefined when there is no restriction-only case,
        never 0.
        The near-miss rate counts live
        near-miss reports reported in the period on the same
        200,000-hour base; a near miss is not a recordable case
        and never enters TRIR or DART, and the rate is undefined
        when no hours are recorded. Reporting near misses
        follows OSHA 3886, <a href='http://www.osha.gov/sites/default/files/publications/OSHA3886.pdf'>Recommended
        Practices for Safety and Health Programs in Construction</a>.
        The rolling 12-month TRIR and DART rate use the same base
        and the same chosen TRIR numerator over the 12 months ending
        at the period end (window stated in the table), so one bad
        month is read against the year around it; undefined at zero
        window hours, never 0. Sources:
        <a href='{rules.FORMS_PACKAGE}'>OSHA forms package incidence-rate
        worksheet</a>; <a href='{rules.BLS_RATE}'>BLS, How to compute
        your firm's incidence rate</a>.</p></div>"""
        if not site_id:
            rows = ""
            for s in conn.execute("SELECT * FROM sites ORDER BY name"):
                s_cases = recordable_cases(conn, start, end, s["id"])
                s_hours = hours_total(conn, start, end, s["id"])
                s_dart = sum(1 for c in s_cases if c["outcome"] in ("H", "I"))
                note = "" if s_hours > 0 else " — no hours allocated in this period"
                s_trir, _label = self._trir_count(conn, s_cases)
                s_trir_text = (
                    self._rate_text(s_trir, s_hours)
                    if s_trir is not None
                    else "see above"
                )
                rows += (
                    f"<tr><td>{esc(s['name'])}</td><td>{display_hours(s_hours)}{note}</td>"
                    f"<td>{len(s_cases)}</td><td>{s_dart}</td>"
                    f"<td>{s_trir_text}</td>"
                    f"<td>{self._rate_text(s_dart, s_hours)}</td></tr>"
                )
            body += (
                "<div class='card'><h2>By site</h2><table><tr><th>Site</th>"
                "<th>Hours</th><th>Recordable</th><th>DART cases</th>"
                f"<th>TRIR</th><th>DART rate</th></tr>{rows}</table></div>"
            )
        body += self._companies_html(
            self._company_figures(conn, start, end, site_id),
            "By company",
            f"{site_name} site" if site_id else "all sites",
        )
        today = self.today_fn().isoformat()
        open_actions = conn.execute(
            "SELECT COUNT(*) FROM actions WHERE status='open'"
        ).fetchone()[0]
        overdue = conn.execute(
            "SELECT COUNT(*) FROM actions WHERE status='open' AND due_date<?", (today,)
        ).fetchone()[0]
        inspections = conn.execute(
            "SELECT COUNT(*) FROM inspections i WHERE "
            "i.inspection_date>=? AND i.inspection_date<=? "
            "AND i.withdrawn=0 AND i.review_status NOT IN "
            "('superseded','withdrawn') AND i.version=(SELECT MAX(v.version) "
            "FROM inspections v WHERE v.round_id=i.round_id "
            "AND v.withdrawn=0)",
            (start, end),
        ).fetchone()[0]
        by_area = conn.execute(
            "SELECT i.area, COUNT(*) n FROM observations o "
            "JOIN inspections i ON i.id=o.inspection_id "
            "WHERE o.observed_date>=? AND o.observed_date<=? "
            "AND o.withdrawn=0 AND i.withdrawn=0 "
            "AND i.review_status NOT IN ('superseded','withdrawn') "
            "AND i.version=(SELECT MAX(v.version) FROM inspections v "
            "WHERE v.round_id=i.round_id AND v.withdrawn=0) "
            "GROUP BY i.area ORDER BY n DESC",
            (start, end),
        ).fetchall()
        action_rows = "".join(
            f"<tr><td>{esc(a['title'])}</td><td>{esc(a['owner'])}</td>"
            f"<td>{esc(a['due_date'])}</td><td>{esc(a['status'])}"
            f"{' (overdue)' if a['status'] == 'open' and a['due_date'] < today else ''}"
            "</td></tr>"
            for a in conn.execute(
                "SELECT * FROM actions WHERE status!='withdrawn' ORDER BY due_date, id"
            )
        )
        issued_total = conn.execute("SELECT COUNT(*) FROM issued_reports").fetchone()[0]
        issued_note = (
            f"<p class='small'>Showing latest 50 of {issued_total} "
            "issued reports; older reports are not shown.</p>"
            if issued_total > 50
            else ""
        )
        issued_rows = "".join(
            f"<tr><td>{esc(r['kind'])}</td><td>{esc(r['period_start'])}"
            f" to {esc(r['period_end'])}</td><td>version {r['version']}"
            f"</td><td>{esc(r['issued_by'])}</td>"
            f"<td>{esc(r['issued_date'])}</td>"
            f"<td>{'withdrawn' if r['withdrawn'] else 'issued'}</td>"
            f"<td><a href='/reports/issued/{r['id']}'>View as issued</a>"
            "</td></tr>"
            for r in conn.execute(
                "SELECT * FROM issued_reports ORDER BY id DESC LIMIT 50"
            )
        )
        body += f"""
        <form method='post' action='/reports/issue' class='card noprint'>
        <h2>Issue this monthly report</h2>
        <p>Issuing freezes the figures above as issued by
        <b>{
            esc(store.current_manager(conn))
            or "(no safety manager recorded — set one in Settings)"
        }</b>.
        Later corrections never rewrite an issued report; re-issuing
        creates a new version beside it with a written reason, and
        the quarter reconciliation names the difference.</p>
        <input type='hidden' name='start' value='{esc(start)}'>
        <input type='hidden' name='end' value='{esc(end)}'>
        <label>Reason (required only when superseding an issued
        month)</label><input name='reason'>
        <button>Issue monthly report</button></form>
        <div class='card'><h2>Issued reports</h2>
        <p><a href='/reports/owner'>Owner monthly report</a> ·
        <a href='/reports/quarter'>Quarterly report and
        reconciliation against issued monthlies</a> ·
        <a href='/reports/annual'>Annual report and reconciliation
        against issued quarters</a></p>
        {issued_note}
        <table><tr><th>Kind</th><th>Period</th><th>Version</th>
        <th>Issued by</th><th>Issued</th><th>Status</th><th></th></tr>
        {issued_rows or "<tr><td colspan='7'>None issued yet.</td></tr>"}
        </table></div>"""
        body += f"""
        <div class='card'><h2>Management summary (all sites)</h2>
        <p class='small'>Corrective actions, inspections, and
        observations in this section are all-sites figures, even
        when the report above is for one site; do not add them to
        the site figures above.</p>
        <p>Open corrective actions (all sites): {open_actions} ({overdue} overdue) ·
        Inspections in period (all sites): {inspections}</p>
        <p>Observations by area (all sites): {
            ", ".join(f"{esc(r['area'] or '(no area)')}: {r['n']}" for r in by_area)
            or "none in period"
        }</p>
        <table><tr><th>Corrective action</th><th>Owner</th><th>Due</th>
        <th>Status</th></tr>{action_rows}</table>
        <p class='noprint'><a href='/reports.csv?site={esc(site_param)}&amp;start={
            esc(start)
        }&amp;end={esc(end)}'>
        Download this report as CSV</a> ·
        <button onclick='window.print()'>Print</button></p></div>"""
        return self.html("Month-end report", body)
