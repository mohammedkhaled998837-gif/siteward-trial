"""Muster roll board: latest drill headcount per site, by name.

A view over the emergency drills and their named muster for the
as-of date the manager chooses: each site's latest standing
drill on or before that day, its expected/accounted/missing
headcount, the people named accounted and missing on that
drill's muster, the named entries (named accounted + named
missing), and the unnamed gap between the expected headcount
and the named entries. Missing is expected minus accounted
headcount and the unnamed gap is expected minus named
entries, so named missing + gap need not equal missing; and
whether the next drill (drill date plus the cadence the
manager entered) is overdue. No second register: recording,
correcting, withdrawing, or restoring a drill or a muster
entry on the drills screen moves the board.
Withdrawn drills and entries and drills after the chosen day
enter no count; a site with no standing drill by then is named
apart. The accounted share is Decimal and undefined when the
expected headcount is zero, never zero.

29 CFR 1926.35(b)(3) requires the emergency action plan to
include procedures to account for all employees after an
emergency evacuation, and 1926.35(e) covers training and
reviewing the plan
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.35);
that text sets no drill frequency, so the cadence is the
manager's own entry on each drill and nothing is preselected.
"""

import csv
import io
from datetime import date, timedelta

from .boards_common import share as _share
from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell


class _Site:
    """One site's latest standing drill as of the chosen day."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.drill: Row | None = None
        self.named_accounted = 0
        self.named_missing = 0
        self.missing_names: list[str] = []

    @property
    def expected(self) -> int:
        return int(self.drill["expected_headcount"]) if self.drill else 0

    @property
    def accounted(self) -> int:
        return int(self.drill["accounted_headcount"]) if self.drill else 0

    @property
    def missing(self) -> int:
        return self.expected - self.accounted

    @property
    def named(self) -> int:
        return self.named_accounted + self.named_missing

    @property
    def gap(self) -> int:
        return self.expected - self.named

    def due(self) -> date | None:
        if self.drill is None:
            return None
        return date.fromisoformat(str(self.drill["drill_date"])) + timedelta(
            days=int(self.drill["cadence_days"])
        )

    def state(self, asof: date) -> str:
        due = self.due()
        if due is None:
            return "no drill recorded"
        if asof > due:
            return f"overdue by {(asof - due).days} days"
        if asof == due:
            return "next drill due today"
        return "next drill not yet due"


class MusterBoardMixin(PageMixin):
    # CorrectRecordsMixin provides these earlier in the MRO.
    def _asof(self, q: Fields) -> date:
        raise NotImplementedError

    def _bad_asof(self, q: Fields, title: str) -> Response | None:
        raise NotImplementedError

    def _muster_sites(self, conn: Connection, asof: date) -> list[_Site]:
        rows = conn.execute("SELECT id, name FROM sites ORDER BY name, id").fetchall()
        sites = [_Site(str(row["name"])) for row in rows]
        by_id = {int(row["id"]): site for row, site in zip(rows, sites, strict=True)}
        drills = conn.execute(
            "SELECT * FROM emergency_drills WHERE withdrawn=0 "
            "AND drill_date<=? ORDER BY drill_date, id",
            (asof.isoformat(),),
        ).fetchall()
        for drill in drills:  # last standing drill per site wins
            by_id[int(drill["site_id"])].drill = drill
        for site in sites:
            if site.drill is None:
                continue
            for entry in conn.execute(
                "SELECT person_name, status FROM drill_muster "
                "WHERE drill_id=? AND withdrawn=0 "
                "ORDER BY person_name, id",
                (site.drill["id"],),
            ):
                if entry["status"] == "accounted":
                    site.named_accounted += 1
                else:
                    site.named_missing += 1
                    site.missing_names.append(str(entry["person_name"]))
        return sites

    def muster_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        bad = self._bad_asof(q, "Muster roll board")
        if bad is not None:
            return bad
        asof = self._asof(q)
        sites = self._muster_sites(conn, asof)
        with_drill = [s for s in sites if s.drill is not None]
        overdue = sum(1 for s in with_drill if s.state(asof).startswith("overdue"))
        expected = sum(s.expected for s in with_drill)
        accounted = sum(s.accounted for s in with_drill)
        body = (
            "<h1>Muster roll board</h1>"
            f"<p>Latest emergency drill per site as of "
            f"{asof.isoformat()}, from the drills and their named "
            "muster. 29 CFR 1926.35(b)(3) requires procedures to "
            "account for all employees after an evacuation; it "
            "sets no drill frequency, so the cadence shown is the "
            "one entered on each drill. Missing is expected minus "
            "accounted headcount; the unnamed gap is expected "
            "minus named entries (named accounted + named "
            "missing), so named missing + gap need not equal "
            "missing. Record, correct, "
            "withdraw, or restore on the "
            "<a href='/drills'>emergency drills screen</a> and "
            "the board moves.</p>"
            "<form method='get' action='/muster-board'>"
            f"<label>As of <input name='asof' value='{asof.isoformat()}'>"
            "</label> <button>Show board</button></form>"
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · with a drill: {len(with_drill)}"
            f" · without a drill: {len(sites) - len(with_drill)}"
            f" · overdue: {overdue}"
            f" · expected: {expected}"
            f" · accounted: {accounted}"
            f" · missing: {expected - accounted}"
            f" · accounted share: {_share(accounted, expected)}"
            f" · named accounted: {sum(s.named_accounted for s in with_drill)}"
            f" · named missing: {sum(s.named_missing for s in with_drill)}"
            f" · named entries: {sum(s.named for s in with_drill)}"
            f" · unnamed gap: {sum(s.gap for s in with_drill)}</div>"
            f"<p><a href='/muster-board.csv?asof={asof.isoformat()}'>"
            "Download muster board CSV</a></p>"
        )
        for site in sites:
            if site.drill is None:
                body += (
                    f"<h2>{esc(site.name)}</h2><p>no drill recorded "
                    f"by {asof.isoformat()}; accounted share: "
                    "undefined.</p>"
                )
                continue
            drill = site.drill
            since = (asof - date.fromisoformat(str(drill["drill_date"]))).days
            body += (
                f"<h2>{esc(site.name)}</h2><p>"
                f"latest drill {esc(drill['drill_id'])} on "
                f"{esc(drill['drill_date'])} ({since} days since drill)"
                f" · assembly point {esc(drill['assembly_point'])}"
                f" · expected: {site.expected}"
                f" · accounted: {site.accounted}"
                f" · missing: {site.missing}"
                f" · accounted share: {_share(site.accounted, site.expected)}"
                f" · named accounted: {site.named_accounted}"
                f" · named missing: {site.named_missing}"
                f" · named entries: {site.named}"
                f" · unnamed gap: {site.gap}"
                f" · next drill due {site.due()} ({site.state(asof)})</p>"
            )
            if site.missing_names:
                body += (
                    "<p>Named missing: "
                    + ", ".join(esc(name) for name in site.missing_names)
                    + "</p>"
                )
        return self.html("Muster roll board", body)

    def muster_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        bad = self._bad_asof(q, "Muster roll board")
        if bad is not None:
            return bad
        asof = self._asof(q)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "site",
                "drill_id",
                "drill_date",
                "assembly_point",
                "expected",
                "accounted",
                "missing",
                "accounted_share",
                "named_accounted",
                "named_missing",
                "missing_names",
                "named_entries",
                "unnamed_gap",
                "next_due",
                "state",
                "asof",
            ]
        )
        for site in self._muster_sites(conn, asof):
            drill = site.drill
            due = site.due()
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        site.name,
                        drill["drill_id"] if drill else "",
                        drill["drill_date"] if drill else "",
                        drill["assembly_point"] if drill else "",
                        site.expected if drill else "",
                        site.accounted if drill else "",
                        site.missing if drill else "",
                        _share(site.accounted, site.expected),
                        site.named_accounted if drill else "",
                        site.named_missing if drill else "",
                        "; ".join(site.missing_names),
                        site.named if drill else "",
                        site.gap if drill else "",
                        due.isoformat() if due else "",
                        site.state(asof),
                        asof.isoformat(),
                    )
                ]
            )
        return self.download("muster-board.csv", out.getvalue())
