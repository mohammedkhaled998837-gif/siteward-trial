"""Permit pages: list, issue, import, close, and cancel."""

from collections.abc import Callable
from datetime import date, datetime
from typing import cast

from .. import importing, rules, store
from .common import Connection, Fields, Files, Response, Row, esc
from .permit_board import PermitBoardMixin
from .permit_events_board import PermitEventsBoardMixin
from .permits_finish import PermitsFinishMixin
from .permits_import import PermitsImportMixin, parse_permits
from .permits_import import identity_key as identity_key

# Typed views of helpers not annotated in their own modules yet;
# each signature is the one the helper implements.
permit_state = cast(Callable[[Row, date], str], rules.permit_state)
permit_datetime = cast(
    Callable[[str, str, Callable[[str], None]], datetime | None],
    importing._permit_datetime,
)


class PermitsMixin(
    PermitsFinishMixin, PermitsImportMixin, PermitBoardMixin, PermitEventsBoardMixin
):
    # CorrectRecordsMixin provides these earlier in the SitewardApp MRO.
    @staticmethod
    def _control_char(
        label: str, value: str, long_text: bool = False
    ) -> str | None: ...

    def _asof(self, q: Fields) -> date:
        raise NotImplementedError

    def _bad_asof(self, q: Fields, title: str) -> Response | None:
        raise NotImplementedError

    def permits(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            return self._permit_create(conn, f)
        bad = self._bad_asof(q, "Permits")
        if bad is not None:
            return bad
        asof = self._asof(q)
        permits = conn.execute("SELECT * FROM permits ORDER BY permit_id").fetchall()
        extensions: dict[int, list[str]] = {}
        for e in conn.execute(
            "SELECT permit_id, at, note FROM permit_events "
            "WHERE event='extended' ORDER BY id"
        ):
            extensions.setdefault(int(e["permit_id"]), []).append(
                f"extended to {e['at']} — {e['note']}"
            )
        counts: dict[str, int] = {}
        rows_html = ""
        for p in permits:
            state = permit_state(p, asof)
            counts[state] = counts.get(state, 0) + 1
            retain = ""
            if p["state"] in ("cancelled_retained", "terminated") and p["closed_at"]:
                # At least 1 year (1926.1205(f)): a leap-day closure
                # has no anniversary in a non-leap year, so retain
                # until the next real day (1 Mar), never a date that
                # does not exist and never a day early.
                closed = date.fromisoformat(p["closed_at"][:10])
                try:
                    retain_until = closed.replace(year=closed.year + 1)
                except ValueError:
                    retain_until = date(closed.year + 1, 3, 1)
                retain = f" retain until {retain_until.isoformat()} (1926.1205(f))"
            rows_html += (
                f"<tr><td>{esc(p['permit_id'])}</td>"
                f"<td>{esc(p['type'])}</td><td>{esc(p['site'])}</td>"
                f"<td>{esc(p['location'])}</td>"
                f"<td>{esc(p['starts_at'])} → {esc(p['ends_at'])}</td>"
                f"<td>{esc(state)}{esc(retain)}"
                + (f" — {esc(p['close_note'])}" if p["close_note"] else "")
                # The entered close/cancel time is evidence: show it,
                # never leave it stored-only.
                + (f"<br>closed_at: {esc(p['closed_at'])}" if p["closed_at"] else "")
                + "".join(
                    f"<br>{esc(note)}" for note in extensions.get(int(p["id"]), [])
                )
                + f"<br>issued by {esc(p['issued_by'])}"
                # The entered controls are evidence: show them,
                # never leave them stored-only.
                + (f"<br>controls: {esc(p['controls'])}" if p["controls"] else "")
                + (f"<br>{esc(p['correction_note'])}" if p["correction_note"] else "")
                + "</td><td>"
                + (
                    f"<form method='post' action='/permits/{p['id']}"
                    "/close'><input name='closed_at' "
                    "placeholder='closed at YYYY-MM-DDTHH:MM'>"
                    "<input name='reason' placeholder='close reason'>"
                    "<button>Close</button></form>"
                    f"<form method='post' action='/permits/{p['id']}"
                    "/cancel'><input name='cancelled_at' "
                    "placeholder='cancelled at YYYY-MM-DDTHH:MM'>"
                    "<input name='reason' placeholder='cancel reason'>"
                    "<button>Cancel permit</button></form>"
                    f"<form method='post' action='/permits/{p['id']}"
                    "/extend'><input name='ends_at' "
                    "placeholder='new ends at YYYY-MM-DDTHH:MM'>"
                    "<input name='reason' placeholder='extension reason'>"
                    "<button>Extend permit</button></form>"
                    if p["state"] in ("issued", "open", "suspended")
                    # A draft was never issued: cancelling it
                    # is its only way out of the register.
                    else (
                        f"<form method='post' action='/permits/{p['id']}"
                        "/cancel'><input name='cancelled_at' "
                        "placeholder='cancelled at YYYY-MM-DDTHH:MM'>"
                        "<input name='reason' placeholder='cancel reason'>"
                        "<button>Cancel draft</button></form>"
                        if p["state"] == "draft"
                        else ""
                    )
                )
                + f"<form method='post' action='/permits/{p['id']}"
                "/correct-issuer'><input name='issued_by' "
                f"value='{esc(p['issued_by'])}'>"
                "<input name='reason' placeholder='correction reason'>"
                "<button>Correct issuer</button></form>"
                + f"<form method='post' action='/permits/{p['id']}"
                "/correct-location'><input name='location' "
                f"value='{esc(p['location'])}'>"
                "<input name='reason' placeholder='correction reason'>"
                "<button>Correct location</button></form>"
                + f"<form method='post' action='/permits/{p['id']}"
                "/correct-start'><input name='starts_at' "
                f"value='{esc(p['starts_at'])}'>"
                "<input name='reason' placeholder='correction reason'>"
                "<button>Correct start</button></form>" + "</td></tr>"
            )
        order = [
            "closed",
            "cancelled_retained",
            "cancelled",
            "terminated",
            "expired-unclosed",
            "open",
            "issued",
            "suspended",
            "draft",
        ]
        summary = (
            " · ".join(f"{s}: {counts[s]}" for s in order if s in counts) or "none yet"
        )
        body = (
            f"<h1>Permits</h1><p><a href='/fire-watch'>Hot-work "
            "fire watch log</a></p>"
            f"<p>As of {asof.isoformat()}. "
            "Expired-unclosed permits are flagged, never "
            "auto-closed.</p><div class='card'><b>By state:</b> " + summary + "</div>"
        )
        body += (
            "<div class='card'><h2>Import permits CSV</h2>"
            "<form method='post' action='/permits/import' "
            "enctype='multipart/form-data'>"
            "<label>Encoding</label><select name='encoding' "
            "required><option value=''>— choose —</option>"
            "<option value='utf-8'>UTF-8</option>"
            "<option value='windows-1256'>Windows-1256</option>"
            "</select><label>File</label>"
            "<input type='file' name='file' required>"
            "<button>Import</button></form></div>"
        )
        body += (
            "<form method='post' class='card'><h2>New permit</h2>"
            + "".join(
                f"<label>{label}</label><input name='{name}'>"
                for name, label in [
                    ("permit_id", "Permit ID"),
                    ("type", "Type (hot_work, confined_space, electrical, lifting)"),
                    ("site", "Site"),
                    ("location", "Location"),
                    ("company_id", "Company"),
                    ("issued_by", "Issued by"),
                    ("starts_at", "Starts at (ISO date-time)"),
                    (
                        "ends_at",
                        "Ends at — issuer enters it; no validity is preselected",
                    ),
                    ("workers", "Workers (IDs, ; separated)"),
                    ("controls", "Controls (attendant, fire watch, locks…)"),
                    ("work_ended_at", "Work ended at (hot work)"),
                ]
            )
            + "<button>Issue permit</button></form>"
        )
        body += (
            "<table><tr><th>Permit</th><th>Type</th><th>Site</th>"
            "<th>Location</th><th>Window</th><th>State</th>"
            "<th></th></tr>" + rows_html + "</table>"
        )
        return self.html("Permits", body)

    def _permit_create(self, conn: Connection, f: Fields) -> Response:
        # Guard the typed values before stripping: strip() removes
        # a whitespace control character (VT, FF, NEL) at either
        # end, so the shared parser would only ever see the clean
        # spelling and issue silently instead of refusing by name
        # as it does for an internal control character. Tab is
        # ordinary whitespace, and CR/LF are ordinary in the
        # long-text workers/controls fields.
        control_errors = [
            problem
            for field, long_text in (
                ("permit_id", False),
                ("location", False),
                ("issued_by", False),
                ("workers", True),
                ("controls", True),
            )
            if (problem := self._control_char(field, f.get(field, ""), long_text))
        ]
        if control_errors:
            return self.html(
                "Permits",
                self.errors_block(control_errors)
                + "<p><a href='/permits'>Permits</a></p>",
            )
        row = {k: f.get(k, "").strip() for k in importing.PERMIT_REQUIRED}
        row.update(state="open", closed_at="", close_note="")
        crane = self._crane_expiry(conn)
        existing = {r[0] for r in conn.execute("SELECT permit_id FROM permits")}
        (
            site_names,
            company_refs,
            worker_ids,
            closed_sites,
            opened_sites,
            ended_companies,
            ended_workers,
            hire_dates,
        ) = self._permit_refs(conn)
        import csv as _csv
        import io as _io

        buf = _io.StringIO()
        _csv.DictWriter(buf, fieldnames=importing.PERMIT_REQUIRED).writeheader()
        _csv.DictWriter(buf, fieldnames=importing.PERMIT_REQUIRED).writerow(row)
        rows, errors, _d = parse_permits(
            buf.getvalue(),
            existing_ids=existing,
            crane_expiry=crane,
            site_names=site_names,
            company_refs=company_refs,
            worker_ids=worker_ids,
            closed_sites=closed_sites,
            opened_sites=opened_sites,
            ended_companies=ended_companies,
            worker_company_ended=ended_workers,
            hire_dates=hire_dates,
            today=self.today_fn(),
            future_horizon_days=store.future_horizon_days(conn),
        )
        errors = [e.split(": ", 1)[-1] for e in errors]
        # work_ended_at is stored evidence for the fire-watch
        # check; garbage or a timezone offset stored now would
        # break closure later, so name it at issue.
        work_ended_at = f.get("work_ended_at", "").strip()
        if work_ended_at:
            ended_errors: list[str] = []
            ended = permit_datetime(work_ended_at, "work_ended_at", ended_errors.append)
            starts = None
            if ended is not None:

                def ignore(_msg: str) -> None:
                    return None

                starts = permit_datetime(row["starts_at"], "starts_at", ignore)
            if ended is not None and starts is not None and ended < starts:
                ended_errors.append(
                    f"work_ended_at {work_ended_at} is before "
                    f"starts_at {row['starts_at']} — the work "
                    "cannot end before the permit starts."
                )
            horizon = store.future_horizon_days(conn)
            if (
                ended is not None
                and horizon is not None
                and (ended.date() - self.today_fn()).days > horizon
            ):
                # Same chosen horizon as the close/cancel actual
                # time, so the fire-watch closure check stays
                # satisfiable; with none chosen, no limit.
                ended_errors.append(
                    f"work_ended_at {work_ended_at} is more than "
                    f"{horizon} days ahead of today, the "
                    "future-date horizon you chose in Settings — "
                    "that is a likely wrong year for when the "
                    "work ended, so nothing was saved."
                )
            errors.extend(ended_errors)
        if not errors:
            duplicate = self._duplicate_permit_error(conn, rows[0])
            if duplicate:
                errors.append(duplicate)
        if errors:
            return self.html(
                "Permits",
                self.errors_block(errors) + "<p><a href='/permits'>Permits</a></p>",
            )
        r = rows[0]
        conn.execute(
            "INSERT INTO permits(permit_id,type,site,location,"
            "company_id,issued_by,starts_at,ends_at,state,workers,"
            "controls,work_ended_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                r["permit_id"],
                r["type"],
                r["site"],
                r["location"],
                r["company_id"],
                r["issued_by"],
                r["starts_at"],
                r["ends_at"],
                "open",
                r["workers"],
                r["controls"],
                work_ended_at,
            ),
        )
        store.audit(
            conn,
            "permit",
            r["permit_id"],
            "issued",
            f"{r['type']} at {r['site']} {r['location']}",
            on=self.today_fn(),
        )
        return self.redirect("/permits")
