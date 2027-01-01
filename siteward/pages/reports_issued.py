"""Issuing and viewing frozen period reports."""

import calendar
import hashlib
import json
from datetime import date
from typing import TYPE_CHECKING

from .. import store
from .common import Connection, Fields, Files, Response, Row, esc
from .reports_common import ReportsBaseMixin, figures_table


class ReportsIssuedMixin(ReportsBaseMixin):
    if TYPE_CHECKING:
        # Provided by CorrectRecordsMixin in the combined app.
        @staticmethod
        def _control_char(
            label: str, value: str, long_text: bool = False
        ) -> str | None: ...

    def _issued_state(
        self, conn: Connection, kind: str, start: str, end: str, label: str
    ) -> tuple[Row | None, str | None]:
        """(current report, problem) for a period that must be issued.

        The latest version decides: if it was withdrawn, the period
        has no current issued report and the superseded earlier
        version does not silently come back."""
        latest = store.latest_issued_any(conn, kind, start, end)
        if latest is None:
            return None, None
        if latest["withdrawn"]:
            return None, (
                f"the latest issued {label} for {start} to {end} is "
                f"version {latest['version']} by "
                f"{latest['issued_by']}, withdrawn "
                f"({latest['withdraw_reason']}); the superseded "
                "earlier version does not come back — issue a new "
                f"version for {start} to {end} first"
            )
        return latest, None

    def _issue_report(
        self, conn: Connection, kind: str, start: str, end: str, reason: str
    ) -> tuple[int | None, list[str]]:
        # The reason is read as typed: stripping first would hide a
        # trailing VT/FF/NEL, and a control character frozen into
        # the supersedes reason of a document that is never edited
        # is not text. Tab and CR/LF stay allowed.
        control = self._control_char("Reason", reason, True)
        reason = reason.strip()
        manager = store.current_manager(conn)
        errors: list[str] = []
        sources: list[Row] = []
        if control:
            errors.append(control)
        if not manager:
            errors.append(
                "Record the safety manager in Settings "
                "before issuing a report; an issued report "
                "carries the name that issued it."
            )
        if len(reason) > 10000:
            errors.append(
                f"The reason is {len(reason)} characters; the limit "
                "is 10000 characters. Nothing was saved."
            )
        bad = [
            f"{field} '{value}'"
            for field, value in (("start", start), ("end", end))
            if not self.valid_date(value)
        ]
        if bad:
            errors.append(
                "A valid period start and end are required "
                "(YYYY-MM-DD); "
                + " and ".join(bad)
                + " is not a valid date. Nothing was saved."
            )
        elif end < start:
            errors.append(
                f"start {start} is after end {end}; the period is "
                "reversed. Nothing was saved."
            )
        elif start > self.today_fn().isoformat():
            errors.append(
                f"The period {start} to {end} has not begun "
                f"(today is {self.today_fn().isoformat()}); a report "
                "for a period that has not happened cannot be "
                "issued. Nothing was saved."
            )
        elif end > self.today_fn().isoformat():
            errors.append(
                f"The period {start} to {end} has not finished "
                f"(today is {self.today_fn().isoformat()}); issuing "
                "freezes the figures, so a period still running "
                "cannot be issued yet. Nothing was saved."
            )
        elif kind == "monthly":
            first = date.fromisoformat(start)
            month_end = date(
                first.year, first.month, calendar.monthrange(first.year, first.month)[1]
            ).isoformat()
            if first.day != 1 or end != month_end:
                errors.append(
                    "A monthly report covers one calendar month "
                    f"(the 1st to the month end); {start} to {end} "
                    "is not a calendar month."
                )
        elif kind == "quarterly":
            _qs, _qe, months = self._quarter_bounds(
                int(start[:4]), (int(start[5:7]) - 1) // 3 + 1
            )
            missing: list[str] = []
            withdrawn: list[str] = []
            for ms, me in months:
                report, problem = self._issued_state(
                    conn, "monthly", ms, me, "monthly report"
                )
                if problem:
                    withdrawn.append(problem)
                elif report is None:
                    missing.append(f"{ms} to {me}")
                else:
                    sources.append(report)
            if missing:
                errors.append(
                    "No issued monthly report for: "
                    + ", ".join(missing)
                    + "; issue each month first so the quarter "
                    "reconciliation is shown before it is frozen."
                )
            errors.extend(
                "Withdrawn monthly report: "
                + problem
                + ", so the quarter cannot be issued. "
                "Nothing was saved."
                for problem in withdrawn
            )
        elif kind == "annual":
            if start[5:] != "01-01" or end != start[:4] + "-12-31":
                errors.append(
                    "An annual report covers one calendar year "
                    f"(1 January to 31 December); {start} to {end} "
                    "is not a calendar year."
                )
            else:
                missing = []
                withdrawn = []
                for quarter in (1, 2, 3, 4):
                    qs, qe, _m = self._quarter_bounds(int(start[:4]), quarter)
                    report, problem = self._issued_state(
                        conn,
                        "quarterly",
                        qs,
                        qe,
                        f"Q{quarter} {start[:4]} quarterly report",
                    )
                    if problem:
                        withdrawn.append(problem)
                    elif report is None:
                        missing.append(f"Q{quarter} {start[:4]} ({qs} to {qe})")
                    else:
                        sources.append(report)
                if missing:
                    errors.append(
                        "No issued quarterly report for: "
                        + ", ".join(missing)
                        + "; issue each quarter first so the annual "
                        "reconciliation is shown before it is frozen."
                    )
                errors.extend(
                    "Withdrawn quarterly report: "
                    + problem
                    + ", so the annual report cannot be issued. "
                    "Nothing was saved."
                    for problem in withdrawn
                )
        previous = (
            store.latest_issued_any(conn, kind, start, end) if start and end else None
        )
        if previous is not None and not reason:
            errors.append(
                f"This period was already issued as version "
                f"{previous['version']} by {previous['issued_by']}; "
                "re-issuing creates a new version beside it and "
                "needs a written reason. The issued version is "
                "never edited."
            )
        if errors:
            return None, errors
        payload = self._period_payload(conn, start, end)
        if kind == "annual":
            payload["quarters"] = self._annual_quarters(conn, int(start[:4]))
        if sources:
            payload["reconciliation"] = self._reconciliation_data(
                conn, sources, "month" if kind == "quarterly" else "quarter"
            )
        version = (previous["version"] + 1) if previous else 1
        payload_text = json.dumps(payload)
        payload_hash = hashlib.sha256(payload_text.encode()).hexdigest()
        cur = conn.execute(
            "INSERT INTO issued_reports(kind,period_start,period_end,"
            "issued_by,issued_date,version,supersedes_id,reason,payload,"
            "payload_hash) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                kind,
                start,
                end,
                manager,
                self.today_fn().isoformat(),
                version,
                previous["id"] if previous else None,
                reason,
                payload_text,
                payload_hash,
            ),
        )
        store.audit(
            conn,
            "issued report",
            cur.lastrowid,
            "issued",
            f"{kind} {start} to {end} version {version} "
            f"issued by {manager}"
            + (
                f"; supersedes version {previous['version']}: {reason}"
                if previous
                else ""
            ),
            on=self.today_fn(),
        )
        return cur.lastrowid, []

    def report_issue(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method != "POST":
            return self.redirect("/reports")
        report_id, errors = self._issue_report(
            conn,
            "monthly",
            f.get("start", "").strip(),
            f.get("end", "").strip(),
            f.get("reason", ""),
        )
        if errors:
            return self.html(
                "Month-end report",
                self.errors_block(errors) + "<p><a href='/reports'>Month-end</a></p>",
            )
        return self.redirect(f"/reports/issued/{report_id}")

    def report_issued(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        report_id: str,
    ) -> Response:
        report = conn.execute(
            "SELECT * FROM issued_reports WHERE id=?", (report_id,)
        ).fetchone()
        if report is None:
            return self.html("Not found", "<h1>Report not found</h1>", "404 Not Found")
        payload = json.loads(report["payload"])
        kind_label = {
            "monthly": "Monthly report",
            "quarterly": "Quarterly report",
            "annual": "Annual report",
        }.get(report["kind"], "Issued report")
        recon_label = "annual" if report["kind"] == "quarterly" else "quarter"
        payload_hash = (
            report["payload_hash"]
            or hashlib.sha256(report["payload"].encode()).hexdigest()
        )
        body = (
            f"<h1>{kind_label} — {esc(report['period_start'])} to "
            f"{esc(report['period_end'])}</h1>"
            f"<p>Issued by <b>{esc(report['issued_by'])}</b> on "
            f"{esc(report['issued_date'])} · version "
            f"{report['version']}"
            + (
                f" · supersedes version "
                f"{report['version'] - 1}: {esc(report['reason'])}"
                if report["supersedes_id"]
                else ""
            )
            + f"</p><p class='small'>Payload SHA-256: "
            f"<code>{esc(payload_hash)}</code></p>"
            "<p class='small'>Frozen as issued. Later "
            "corrections do not change this document; they appear "
            f"in the {recon_label} reconciliation and in any "
            "superseding version.</p>"
        )
        if report["withdrawn"]:
            body += (
                f"<div class='warn'><b>Withdrawn:</b> "
                f"{esc(report['withdraw_reason'])}. The issued "
                "figures below are preserved as issued.</div>"
            )
        body += figures_table(
            "All sites combined",
            payload["combined"],
            payload["trir_count"],
            payload["trir_label"],
            legacy="hours_display" not in payload,
        )
        for site in payload["sites"]:
            figures = site["figures"]
            if "trir_count" in site:
                trir_count, trir_label = (site["trir_count"], site["trir_label"])
            else:  # payload issued before per-site freezing existed
                trir_count, trir_label = self._figures_trir(conn, figures)
            note = ""
            if site["opened_date"] and site["opened_date"] > report["period_start"]:
                note = f" (opened {site['opened_date']})"
            if site["closed_date"]:
                note += f" (closed {site['closed_date']})"
            body += figures_table(
                site["name"] + note,
                figures,
                trir_count,
                trir_label,
                legacy="hours_display" not in payload,
            )
        if payload.get("quarters"):
            body += self._quarters_breakdown_html(payload["quarters"], payload)
        if "reconciliation" in payload:
            body += self._reconciliation_html(payload["reconciliation"], payload)
        if not report["withdrawn"]:
            body += f"""
        <form method='post' action='/reports/issued/{report["id"]}/withdraw'
        class='card noprint'><h2>Withdraw this issued version</h2>
        <p>Withdrawing marks it withdrawn with a reason; the figures
        stay visible exactly as issued. Issue a new version from the
        report screen for this period to supersede it.</p>
        <label>Reason</label><input name='reason' required>
        <button>Withdraw issued version</button></form>"""
        body += (
            "<p class='noprint'><button "
            "onclick='window.print()'>Print</button> · "
            "<a href='/reports'>Month-end</a></p>"
        )
        return self.html(kind_label, body)

    def report_issued_withdraw(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        report_id: str,
    ) -> Response:
        raw_reason = f.get("reason", "")
        reason = raw_reason.strip()
        report = conn.execute(
            "SELECT * FROM issued_reports WHERE id=?", (report_id,)
        ).fetchone()
        if report is None:
            return self.html("Not found", "<h1>Report not found</h1>", "404 Not Found")
        control = self._control_char("Withdraw reason", raw_reason, True)
        if method == "POST" and control:
            return self.html("Report", self.errors_block([control]))
        if method != "POST" or not reason:
            return self.html(
                "Report",
                self.errors_block(
                    [
                        (
                            "A reason is required to withdraw an issued report. "
                            "Nothing was saved."
                        )
                    ]
                ),
            )
        if len(reason) > 10000:
            return self.html(
                "Report",
                self.errors_block(
                    [
                        (
                            f"The reason is {len(reason)} characters; the "
                            "limit is 10000 characters. Nothing was saved."
                        )
                    ]
                ),
            )
        if report["withdrawn"]:
            return self.html(
                "Report",
                self.errors_block(
                    [
                        (
                            f"This issued version was already withdrawn: "
                            f"{report['withdraw_reason']}. Nothing was saved; "
                            "the original reason stands."
                        )
                    ]
                ),
            )
        conn.execute(
            "UPDATE issued_reports SET withdrawn=1, withdraw_reason=? "
            "WHERE id=? AND withdrawn=0",
            (reason, report_id),
        )
        store.audit(
            conn, "issued report", report_id, "withdrawn", reason, on=self.today_fn()
        )
        return self.redirect(f"/reports/issued/{report_id}")
