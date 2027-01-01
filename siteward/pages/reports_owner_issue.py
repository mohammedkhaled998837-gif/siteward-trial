"""Owner monthly report issuing.

Split from reports_owner_pages.py by job: issuing (freezing) an
owner report lives here, the draft/issued/withdraw pages stay
there. ReportsOwnerPagesMixin inherits this mixin, so the real
_owner_control_char there overrides the stub below.
"""

import hashlib
import json
from typing import TYPE_CHECKING

from .. import forms as formlib
from .. import store
from .common import Connection, Fields, Files, Response
from .reports_common import ReportsBaseMixin


class ReportsOwnerIssueMixin(ReportsBaseMixin):
    if TYPE_CHECKING:
        # Provided by ReportsOwnerPagesMixin, which inherits this mixin.
        @staticmethod
        def _owner_control_char(
            label: str, value: str, long_text: bool = False
        ) -> str | None: ...

    def report_owner_issue(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method != "POST":
            return self.redirect("/reports/owner")
        month = f.get("month", "").strip()
        site_param = f.get("site", "all").strip() or "all"
        # Canonical spelling ("02" is site 2) for the frozen scope,
        # so issuing site=02 then site=2 is one report, not two.
        _canonical = formlib.canonical_whole_number(site_param)
        if _canonical is not None:
            site_param = str(int(_canonical))
        raw_issuer = f.get("issuer", "")
        issuer = raw_issuer.strip()
        cutoff = f.get("cutoff", "").strip()
        raw_nchoice = f.get("narrative_choice", "")
        nchoice = raw_nchoice.strip()
        raw_narrative = f.get("narrative", "")
        narrative = raw_narrative.strip()
        raw_names = f.get("names_choice", "")
        names = raw_names.strip()
        raw_reason = f.get("reason", "")
        reason = raw_reason.strip()
        start, end = self._owner_bounds(month)
        # Issuing for a ghost site froze an ALL report
        # with zero figures; refuse by name, nothing saved.
        site_errors = self._report_errors(conn, {"site": site_param})
        errors = list(site_errors)
        if start is None:
            errors.append(f"month '{month}' must be YYYY-MM; nothing was saved.")
        if not issuer:
            errors.append("issuer (issuing manager) is required")
        if not cutoff or not self.valid_date(cutoff):
            errors.append("cutoff date is required")
        # The final issue step applies the same not-yet-happened
        # guard as the monthly/quarterly/annual issue: a month that
        # has not begun, or a data cutoff after today, cannot be
        # frozen as an issued owner report. The draft stays a
        # preview. Both are named at once, nothing is saved.
        today = self.today_fn().isoformat()
        if start is not None and end is not None and start > today:
            errors.append(
                f"The month {start} to {end} has not begun "
                f"(today is {today}); an owner report for a period "
                "that has not happened cannot be issued. "
                "Nothing was saved."
            )
        if cutoff and self.valid_date(cutoff) and cutoff > today:
            errors.append(
                f"The data cutoff date {cutoff} is after today "
                f"({today}); data cannot be cut off in the future. "
                "Nothing was saved."
            )
        if start is not None and cutoff and self.valid_date(cutoff) and cutoff < start:
            errors.append(
                f"The data cutoff date {cutoff} is before the month "
                f"begins ({start}); it cannot cover any data in "
                "this month. Nothing was saved."
            )
        # The frozen payload covers the whole month, so the cutoff
        # named on the issued face must cover that data: the month
        # end for a finished month, today for a month still
        # running. A cutoff inside the month would freeze cases
        # recorded after it under a face saying data stopped
        # before them.
        if (
            start is not None
            and end is not None
            and cutoff
            and self.valid_date(cutoff)
            and start <= today
        ):
            covers = min(end, today)
            if cutoff < covers:
                errors.append(
                    f"The data cutoff date {cutoff} does not cover "
                    f"the figures being frozen, which run to "
                    f"{covers} (month {start} to {end}, today is "
                    f"{today}); enter a cutoff on or after {covers} "
                    "so the issued report does not name a cutoff "
                    "before data inside it. Nothing was saved."
                )
        # The two choices are read as typed: stripping first would
        # trim a whitespace control character (VT/FF/NEL) around
        # "yes"/"text" into a clean choice never typed, and an
        # unknown typed value must be named, not hidden behind
        # "required". Nothing is issued on either refusal.
        for field, raw, value, allowed in (
            ("narrative_choice", raw_nchoice, nchoice, ("text", "none")),
            ("names_choice", raw_names, names, ("yes", "no")),
        ):
            control = self._owner_control_char(field, raw)
            if control:
                errors.append(control)
            elif value and value not in allowed:
                errors.append(
                    f"{field} '{value}' is not one of "
                    f"{' or '.join(allowed)} — nothing was issued."
                )
        if not nchoice:
            errors.append("narrative choice is required")
        elif nchoice == "text" and not narrative:
            errors.append("narrative text is required, or choose no narrative")
        if not names:
            errors.append("names choice is required")
        # Issuer/narrative/reason freeze into the issued payload and
        # audit history, read-only forever; cap them like the other
        # issued reports (names 300, long text 10000), refused by
        # name with actual length and limit, nothing frozen.
        for label, value, raw, limit in (
            ("issuer", issuer, raw_issuer, 300),
            ("narrative", narrative, raw_narrative, 10000),
            ("reason", reason, raw_reason, 10000),
        ):
            if len(value) > limit:
                errors.append(
                    f"{label} is {len(value)} characters; the "
                    f"limit is {limit}. Nothing was saved."
                )
            # Guard reads the value as typed: a whitespace control
            # character (VT/FF/NEL) at either edge would otherwise
            # be stripped away and the clean text frozen silently.
            control = self._owner_control_char(label, raw, limit > 300)
            if control:
                errors.append(control)
        previous = None
        if start and not site_errors:
            previous = conn.execute(
                "SELECT * FROM issued_reports WHERE kind='owner' AND "
                "period_start=? AND period_end=? AND scope=? "
                "ORDER BY version DESC LIMIT 1",
                (start, end, site_param),
            ).fetchone()
            if previous is not None and not reason:
                errors.append(
                    f"Already issued as version {previous['version']} "
                    f"by {previous['issued_by']}; a correction "
                    "version needs a written reason. The issued "
                    "version is never edited."
                )
        if errors:
            return self.html("Owner monthly report", self.errors_block(errors))
        payload = self._owner_payload(conn, month, site_param, names)
        payload["narrative"] = narrative if nchoice == "text" else ""
        payload["cutoff"] = cutoff
        payload["issuer"] = issuer
        version = previous["version"] + 1 if previous else 1
        text = json.dumps(payload)
        cur = conn.execute(
            "INSERT INTO issued_reports(kind,period_start,period_end,"
            "issued_by,issued_date,version,supersedes_id,reason,"
            "payload,payload_hash,scope) VALUES('owner',?,?,?,?,?,"
            "?,?,?,?,?)",
            (
                start,
                end,
                issuer,
                self.today_fn().isoformat(),
                version,
                previous["id"] if previous else None,
                reason,
                text,
                hashlib.sha256(text.encode()).hexdigest(),
                site_param,
            ),
        )
        store.audit(
            conn,
            "issued report",
            cur.lastrowid,
            "issued",
            f"owner {payload['identity']} version {version} "
            f"issued by {issuer}"
            + (
                f"; supersedes version {previous['version']}: {reason}"
                if previous
                else ""
            ),
            on=self.today_fn(),
        )
        return self.redirect(f"/reports/owner/issued/{cur.lastrowid}")
