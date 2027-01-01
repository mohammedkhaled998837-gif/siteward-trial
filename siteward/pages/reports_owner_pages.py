"""Owner monthly report pages."""

import json
import unicodedata
from typing import cast

from .. import store
from .common import Connection, Fields, Files, Response, Row, esc
from .reports_owner_issue import ReportsOwnerIssueMixin


class ReportsOwnerPagesMixin(ReportsOwnerIssueMixin):
    @staticmethod
    def _owner_control_char(
        label: str, value: str, long_text: bool = False
    ) -> str | None:
        # A control character (NUL, BEL, ESC, DEL, ...) is not
        # text: issuer, narrative and reasons freeze into the
        # issued payload and audit history, read-only forever,
        # so a pasted binary byte would print on the issued
        # owner report and its CSV with no way to edit it out.
        # Tab is whitespace; newline/CR are legitimate in the
        # narrative and reasons.
        bad = next(
            (
                ch
                for ch in value
                if ch not in ("\t\r\n" if long_text else "\t")
                and unicodedata.category(ch) == "Cc"
            ),
            None,
        )
        if bad is None:
            return None
        return (
            f"{label} contains the control character "
            f"U+{ord(bad):04X}; remove it and type the text "
            "without control characters. Nothing was saved."
        )

    def _owner_month_typed(self, q: Fields) -> tuple[str, str | None]:
        # Read presence as typed: a blank month in the address
        # was silently replaced by the current month, and a
        # whitespace control character around the month was
        # refused without naming the invisible character.
        # Absent still means the current month, as before.
        if "month" not in q:
            return self.today_fn().strftime("%Y-%m"), None
        raw = q["month"]
        bad = next(
            (ch for ch in raw if ch != "\t" and unicodedata.category(ch) == "Cc"),
            None,
        )
        if bad is not None:
            return raw, (
                f"Month contains the control character "
                f"U+{ord(bad):04X}; remove it and type the month "
                "as YYYY-MM. No figures are shown or produced."
            )
        if not raw.strip(" \t"):
            return raw, (
                "Month is blank; type the month as YYYY-MM, or "
                "leave it out of the address for the current "
                "month. No figures are shown or produced for a "
                "blank month."
            )
        return raw, None

    def report_owner(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        month, month_error = self._owner_month_typed(q)
        site_param = q.get("site", "all")
        start, _end = self._owner_bounds(month)
        # A ghost/garbage site was shown as ALL with
        # zero figures. Refuse it by name, like the month-end
        # report, instead of filtering to an empty site list.
        errors = list(self._address_errors)
        errors += self._report_errors(conn, {"site": site_param})
        if month_error is not None:
            errors.append(month_error)
        elif start is None:
            errors.append(
                f"Month '{month}' must be YYYY-MM; no figures are shown for it."
            )
        if errors:
            return self.html(
                "Owner monthly report",
                self.errors_block(errors)
                + "<p>No figures are shown for a site that does "
                "not exist.</p>",
                "400 Bad Request",
            )
        payload = self._owner_payload(conn, month, site_param)
        body = self._owner_body(
            payload,
            "Owner monthly report — DRAFT, not issued",
            "<div class='warn'><b>DRAFT — not issued.</b> Draft "
            "figures move as records move.</div>",
        )
        issued_total = conn.execute(
            "SELECT COUNT(*) FROM issued_reports WHERE kind='owner'"
        ).fetchone()[0]
        issued_note = (
            f"<p class='small'>Showing latest 50 of {issued_total} "
            "issued owner reports; older reports are not shown.</p>"
            if issued_total > 50
            else ""
        )
        issued = "".join(
            f"<tr><td>{esc(json.loads(r['payload']).get('identity', ''))}"
            f"</td><td>version {r['version']}</td>"
            f"<td>{esc(r['issued_by'])}</td><td>{esc(r['issued_date'])}"
            f"</td><td>{'withdrawn' if r['withdrawn'] else 'issued'}"
            f"</td><td><a href='/reports/owner/issued/{r['id']}'>"
            "View as issued</a></td></tr>"
            for r in conn.execute(
                "SELECT * FROM issued_reports WHERE kind='owner' "
                "ORDER BY id DESC LIMIT 50"
            )
        )
        owner_csv_href = (
            f"/reports/owner.csv?month={esc(month)}&amp;site={esc(site_param)}"
        )
        body += f"""
        <form method='get' class='card noprint'><label>Month</label>
        <input name='month' value='{esc(month)}'>
        <label>Site</label><select name='site'>
        {self.site_options(conn, site_param, include_all=True)}</select>
        <button>Show draft</button></form>
        <form method='post' action='/reports/owner/issue'
        class='card noprint'><h2>Issue this owner report</h2>
        <input type='hidden' name='month' value='{esc(month)}'>
        <input type='hidden' name='site' value='{esc(site_param)}'>
        <label>Issuing manager (issuer, entered by you)</label>
        <input name='issuer'>
        <label>Data cutoff date</label>
        <input type='date' name='cutoff'>
        <label>Narrative choice</label><select name='narrative_choice'>
        <option value=''>— choose —</option>
        <option value='text'>Write a narrative</option>
        <option value='none'>No narrative</option></select>
        <label>Narrative</label><textarea name='narrative'></textarea>
        <label>Names in action lists?</label>
        <select name='names_choice'><option value=''>— choose —</option>
        <option value='yes'>Show names</option>
        <option value='no'>Counts only, no names</option></select>
        <label>Reason (required only for a correction version)</label>
        <input name='reason'>
        <button>Issue owner report</button></form>
        <div class='card'><h2>Issued owner reports</h2>
        {issued_note}<table>{issued or "<tr><td>None issued yet.</td></tr>"}</table>
        <p class='noprint'><a href='{owner_csv_href}'>
        Download draft CSV</a> · <button onclick='window.print()'>
        Print</button></p></div>"""
        return self.html("Owner monthly report", body)

    def report_owner_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        month, month_error = self._owner_month_typed(q)
        errors = list(self._address_errors)
        errors += self._report_errors(conn, {"site": q.get("site", "all")})
        if month_error is not None:
            errors.append(month_error)
        elif self._owner_bounds(month)[0] is None:
            errors.append(
                f"Month '{month}' must be YYYY-MM; no figures are shown for it."
            )
        if errors:
            return self.html(
                "Owner monthly report", self.errors_block(errors), "400 Bad Request"
            )
        payload = self._owner_payload(conn, month, q.get("site", "all"))
        return self.download(
            f"DRAFT-{payload['identity']}.csv", self._owner_csv(payload)
        )

    def _owner_issued_row(self, conn: Connection, report_id: str) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT * FROM issued_reports WHERE id=? AND kind='owner'",
                (report_id,),
            ).fetchone(),
        )

    def report_owner_issued(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        report_id: str,
    ) -> Response:
        report = self._owner_issued_row(conn, report_id)
        if report is None:
            return self.html("Not found", "<h1>Report not found</h1>", "404 Not Found")
        payload = json.loads(report["payload"])
        meta = (
            f"<p>Issued by <b>{esc(report['issued_by'])}</b> on "
            f"{esc(report['issued_date'])} · version "
            f"{report['version']} · cutoff "
            f"{esc(payload.get('cutoff', ''))}"
            + (
                f" · supersedes version {report['version'] - 1}: "
                f"{esc(report['reason'])}"
                if report["supersedes_id"]
                else ""
            )
            + f"</p><p class='small'>Payload SHA-256: <code>"
            f"{esc(report['payload_hash'])}</code> Frozen as "
            "issued; later corrections never rewrite it.</p>"
        )
        if report["withdrawn"]:
            meta += (
                f"<div class='warn'><b>Withdrawn:</b> "
                f"{esc(report['withdraw_reason'])}</div>"
            )
        diff: tuple[list[tuple[str, str, str]], list[str]] | None = None
        if report["supersedes_id"]:
            old = conn.execute(
                "SELECT payload FROM issued_reports WHERE id=?",
                (report["supersedes_id"],),
            ).fetchone()
            if old:
                old_flat = self._owner_flat(json.loads(old["payload"]))
                new_flat = self._owner_flat(payload)
                changed = [
                    (k, old_flat.get(k, ""), new_flat.get(k, ""))
                    for k in new_flat
                    if old_flat.get(k) != new_flat.get(k)
                ]
                unchanged = [k for k in new_flat if old_flat.get(k) == new_flat.get(k)]
                diff = (changed, unchanged)
        body = self._owner_body(payload, "Owner monthly report", meta, diff)
        if not report["withdrawn"]:
            body += f"""
        <form method='post'
        action='/reports/owner/issued/{report["id"]}/withdraw'
        class='card noprint'><h2>Withdraw this version</h2>
        <label>Reason</label><input name='reason' required>
        <button>Withdraw issued version</button></form>"""
        body += (
            f"<p class='noprint'><a href='/reports/owner/issued/"
            f"{report['id']}.csv'>Download CSV as issued</a> · "
            "<button onclick='window.print()'>Print</button> · "
            "<a href='/reports/owner'>Owner monthly</a></p>"
        )
        return self.html("Owner monthly report", body)

    def report_owner_issued_csv(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        report_id: str,
    ) -> Response:
        report = self._owner_issued_row(conn, report_id)
        if report is None:
            return self.html("Not found", "<h1>Report not found</h1>", "404 Not Found")
        payload = json.loads(report["payload"])
        return self.download(
            f"{payload['identity']}-v{report['version']}.csv", self._owner_csv(payload)
        )

    def report_owner_withdraw(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        report_id: str,
    ) -> Response:
        report = self._owner_issued_row(conn, report_id)
        if report is None:
            return self.html("Not found", "<h1>Report not found</h1>", "404 Not Found")
        raw_reason = f.get("reason", "")
        reason = raw_reason.strip()
        if method != "POST" or not reason:
            return self.html(
                "Owner monthly report",
                self.errors_block(
                    ["A reason is required to withdraw. Nothing was saved."]
                ),
            )
        if len(reason) > 10000:
            return self.html(
                "Owner monthly report",
                self.errors_block(
                    [
                        (
                            f"reason is {len(reason)} characters; the "
                            "limit is 10000. Nothing was saved."
                        )
                    ]
                ),
            )
        control = self._owner_control_char("reason", raw_reason, True)
        if control:
            return self.html("Owner monthly report", self.errors_block([control]))
        if report["withdrawn"]:
            return self.html(
                "Owner monthly report",
                self.errors_block(
                    [
                        (
                            "This issued version was already "
                            f"withdrawn: "
                            f"{report['withdraw_reason']}. "
                            "Nothing was saved."
                        )
                    ]
                ),
            )
        conn.execute(
            "UPDATE issued_reports SET withdrawn=1,withdraw_reason=? "
            "WHERE id=? AND withdrawn=0",
            (reason, report_id),
        )
        store.audit(
            conn, "issued report", report_id, "withdrawn", reason, on=self.today_fn()
        )
        return self.redirect(f"/reports/owner/issued/{report_id}")
