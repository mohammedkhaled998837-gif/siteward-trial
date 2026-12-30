"""Training board: live training records per site at a date.

A view over the training register, not a second register.
29 CFR 1926.21(b)(2) requires the employer to instruct each
employee in recognizing and avoiding unsafe conditions
(https://www.osha.gov/laws-regs/regulations/standardnumber/
1926/1926.21); it sets no general validity period, so each
record's entered expiry/review or trigger date decides its
state, exactly as on the training screen. The board is read
at a date and alert horizon the manager enters; nothing is
assumed or preselected. Per site (the worker's site) it
counts live records expired, trigger-due, expiring within
the entered horizon, and current, the in-date share in
Decimal (undefined when the site has no live record), and
the oldest expired record by name. Withdrawn and superseded
records are counted apart, records trained after the entered
date enter no count, and records whose worker has no site
are named unassigned. Importing, withdrawing, or restoring
a record on the training screens moves the board.
"""

import csv
import io
from collections.abc import Callable
from datetime import date
from typing import cast
from urllib.parse import quote

from .. import rules
from .board_common import TrainingBoardGroup, horizon_board_inputs, percent_share
from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell

training_state = cast(Callable[[Row, date, int | None], str], rules.training_state)


_share = percent_share
_Site = TrainingBoardGroup


class TrainingBoardMixin(PageMixin):
    def _training_board_sites(
        self, conn: Connection, asof: date | None, horizon: int | None
    ) -> tuple[list[_Site], int, int]:
        sites: dict[int, _Site] = {}
        for row in conn.execute("SELECT id, name FROM sites ORDER BY name, id"):
            sites[int(row["id"])] = _Site(str(row["name"]))
        after = 0
        unassigned = 0
        rows = conn.execute(
            "SELECT t.*, w.site_id AS worker_site FROM training_records t "
            "LEFT JOIN workers w ON w.employee_id = t.worker_id "
            "ORDER BY t.training_date, t.id"
        ).fetchall()
        for row in rows:
            if asof is not None and row["training_date"] > asof.isoformat():
                after += 1
                continue
            site_id = row["worker_site"]
            if site_id is None or int(site_id) not in sites:
                if not row["withdrawn"] and not row["superseded_by"]:
                    unassigned += 1
                continue
            site = sites[int(site_id)]
            if row["withdrawn"]:
                site.withdrawn += 1
                continue
            if row["superseded_by"]:
                site.superseded += 1
                continue
            site.live += 1
            if asof is None:
                continue
            state = training_state(cast(Row, row), asof, horizon)
            if state == "expired":
                site.expired += 1
                expiry = str(row["expiry_or_review_date"])
                if not site.oldest_expired or expiry < site.oldest_expired:
                    site.oldest_expired = expiry
                    site.oldest_record = str(row["record_id"])
            elif state == "trigger-due":
                site.trigger_due += 1
            elif state == "expiring":
                site.expiring += 1
            else:
                site.current += 1
        ordered = sorted(sites.values(), key=lambda s: s.name)
        return ordered, after, unassigned

    def _training_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, int | None, Response | None]:
        return horizon_board_inputs(
            self,
            q,
            csv_export=csv_export,
            href="/training-board",
            title="Training board",
        )

    def training_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, horizon, bad = self._training_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        sites, after, unassigned = self._training_board_sites(conn, asof, horizon)
        live = sum(s.live for s in sites)
        withdrawn = sum(s.withdrawn for s in sites)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<label>Alert horizon (days)</label>"
            f"<input name='horizon_days' "
            f"value='{esc(q.get('horizon_days', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Training board</h1>"
            "<p>Live training records per site, from the "
            "<a href='/training'>training register</a>: each "
            "record's entered expiry/review or trigger date "
            "decides its state, and the in-date share is live "
            "records neither expired nor trigger-due over live "
            "records. Import, withdraw, or restore a record on "
            "the training screens and the board moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date and the alert "
                "horizon in days to read which records are "
                "expired, trigger-due, expiring, or current "
                "then; no date or horizon is assumed.</p>"
                f"<div class='card'><b>sites: {len(sites)}</b>"
                f" · live: {live}"
                f" · withdrawn: {withdrawn}"
                f" · unassigned: {unassigned}</div>"
                + form
                + self._training_board_table(sites, None)
            )
            return self.html("Training board", body)
        expired = sum(s.expired for s in sites)
        trigger_due = sum(s.trigger_due for s in sites)
        body = (
            intro + f"<p>As of {asof.isoformat()}, horizon {horizon} days.</p>"
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · live: {live}"
            f" · expired: {expired}"
            f" · trigger-due: {trigger_due}"
            f" · expiring: {sum(s.expiring for s in sites)}"
            f" · current: {sum(s.current for s in sites)}"
            f" · in-date share: {_share(live - expired - trigger_due, live)}"
            f" · withdrawn: {withdrawn}"
            f" · superseded: {sum(s.superseded for s in sites)}"
            f" · trained after as-of: {after}"
            f" · unassigned: {unassigned}</div>"
            + form
            + f"<p><a href='/training-board.csv?asof="
            f"{quote(asof.isoformat())}&horizon_days={horizon}'>"
            "Download board CSV</a></p>" + self._training_board_table(sites, asof)
        )
        return self.html("Training board", body)

    def _training_board_table(self, sites: list[_Site], asof: date | None) -> str:
        rows = ""
        for site in sites:
            if site.live == 0:
                state = "no live record"
            elif asof is None:
                state = "live"
            elif site.expired:
                days = (asof - date.fromisoformat(site.oldest_expired)).days
                state = f"expired, oldest {days} days"
            elif site.trigger_due:
                state = "trigger-due"
            elif site.expiring:
                state = "expiring"
            else:
                state = "current"
            if asof is None:
                counts = f"{site.live} live"
                share = "undefined"
            else:
                counts = (
                    f"{site.live} live · {site.expired} expired · "
                    f"{site.trigger_due} trigger-due · "
                    f"{site.expiring} expiring · "
                    f"{site.current} current"
                )
                share = site.share
            rows += (
                f"<tr><td>{esc(site.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{esc(site.oldest_record)}</td>"
                f"<td>{esc(site.oldest_expired)}</td>"
                f"<td>{site.withdrawn} withdrawn · "
                f"{site.superseded} superseded</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>State</th>"
            "<th>Live records</th><th>In-date share</th>"
            "<th>Oldest expired record</th><th>Expired on</th>"
            "<th>Closed</th></tr>" + rows + "</table>"
        )

    def training_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, horizon, bad = self._training_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None and horizon is not None
        sites, _after, _unassigned = self._training_board_sites(conn, asof, horizon)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "horizon_days",
                "site",
                "live",
                "expired",
                "trigger_due",
                "expiring",
                "current",
                "in_date_share",
                "oldest_expired_record",
                "oldest_expired_on",
                "withdrawn",
                "superseded",
            ]
        )
        for site in sites:
            values: list[object] = [
                asof.isoformat(),
                horizon,
                site.name,
                site.live,
                site.expired,
                site.trigger_due,
                site.expiring,
                site.current,
                site.share,
                site.oldest_record,
                site.oldest_expired,
                site.withdrawn,
                site.superseded,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("training-board.csv", out.getvalue())
