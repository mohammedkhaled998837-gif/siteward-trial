"""Sampler board: exposure samples per sampler at a date.

A view over the existing exposure monitoring register, not a
second register. The limit on each sample is the one entered
from the standard cited on it, for example the respirable
crystalline silica PEL in 29 CFR 1926.1153
(https://www.ecfr.gov/current/title-29/section-1926.1153) or
the noise limits in 29 CFR 1926.52
(https://www.ecfr.gov/current/title-29/section-1926.52)
(README, Exposure monitoring); the board holds no limit of
its own, sets no sampling frequency, and assumes no sampler
quota, so the sampler is read as recorded and the board is
read at a date the manager enters with nothing preselected.
Per sampler it counts the live (non-withdrawn) samples taken
by then, over, at, and under the limit entered on each, the
over share in Decimal and undefined when there is no live
sample, the agents and sites covered, the highest percent of
limit named by sample, over-limit samples without a linked
corrective action, and the latest live sample named with how
many days before the entered date it was taken. Withdrawn
samples and samples taken after the entered date are counted
apart and enter no live count; a sampler with no live sample
by then is named. Recording, converting, correcting,
withdrawing, or restoring a sample on the exposure screen
moves the board.
"""

import csv
import io
from datetime import date
from decimal import Decimal
from urllib.parse import quote

from ..importing_common import identity_key
from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell
from .exposure_io import _percent, _status


class _Sampler:
    def __init__(self, name: str) -> None:
        self.name = name
        self.samples = 0
        self.over = 0
        self.at = 0
        self.under = 0
        self.over_without = 0
        self.withdrawn = 0
        self.after = 0
        self.agents: set[str] = set()
        self.sites: set[str] = set()
        self.highest_id = ""
        self.highest_pct = Decimal("-1")
        self.latest_id = ""
        self.latest_date = ""

    @property
    def share(self) -> str:
        return _share(self.over, self.samples)


class SamplerBoardMixin(BoardCommonMixin):
    def _sampler_board_rows(
        self, conn: Connection, asof: date | None
    ) -> list[_Sampler]:
        samplers: dict[str, _Sampler] = {}
        for row in conn.execute(
            "SELECT e.*, s.name AS site_name, "
            "a.created_date AS converted_on "
            "FROM exposure_samples e "
            "JOIN sites s ON s.id=e.site_id "
            "LEFT JOIN actions a ON a.id=e.action_id "
            "ORDER BY e.sampled_date, e.id"
        ):
            name = str(row["sampled_by"])
            sampler = samplers.get(identity_key(name))
            if sampler is None:
                sampler = _Sampler(name)
                samplers[identity_key(name)] = sampler
            if asof is not None and str(row["sampled_date"]) > asof.isoformat():
                sampler.after += 1
                continue
            if row["withdrawn"]:
                sampler.withdrawn += 1
                continue
            sampler.samples += 1
            status = _status(row)
            if status == "over limit":
                sampler.over += 1
                converted_on = str(row["converted_on"] or "")
                if not converted_on or (
                    asof is not None and converted_on > asof.isoformat()
                ):
                    sampler.over_without += 1
            elif status == "at limit":
                sampler.at += 1
            else:
                sampler.under += 1
            sampler.agents.add(identity_key(str(row["agent"])))
            sampler.sites.add(identity_key(str(row["site_name"])))
            pct = _percent(row)
            if pct > sampler.highest_pct:
                sampler.highest_pct = pct
                sampler.highest_id = str(row["sample_id"])
            sampler.latest_id = str(row["sample_id"])
            sampler.latest_date = str(row["sampled_date"])
        return list(samplers.values())

    def _sampler_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Sampler board",
            href="/sampler-board",
        )

    def sampler_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._sampler_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        samplers = self._sampler_board_rows(conn, asof)
        samples = sum(s.samples for s in samplers)
        over = sum(s.over for s in samplers)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Sampler board</h1>"
            "<p>Exposure samples per sampler as recorded, from "
            "the <a href='/exposure'>exposure monitoring "
            "register</a>: live samples taken by the date you "
            "enter, over, at, and under the limit entered on "
            "each sample, the agents and sites covered, the "
            "highest percent of limit, and the latest live "
            "sample. The board holds no limit of its own, sets "
            "no sampling frequency, and assumes no sampler "
            "quota; the as-of date is yours to enter. Record, "
            "convert, correct, withdraw, or restore a sample on "
            "the exposure screen and the board moves.</p>"
        )
        share = "undefined" if asof is None else _share(over, samples)
        summary = (
            f"<div class='card'><b>samplers: {len(samplers)}</b>"
            f" · samples: {samples}"
            f" · over limit: {over}"
            f" · at limit: {sum(s.at for s in samplers)}"
            f" · under limit: {sum(s.under for s in samplers)}"
            f" · over share: {share}"
            f" · over without action: {sum(s.over_without for s in samplers)}"
            f" · withdrawn samples: {sum(s.withdrawn for s in samplers)}"
            f" · after as-of: {sum(s.after for s in samplers)}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read the samples by "
                "sampler by then; no date is assumed.</p>"
                + summary
                + form
                + self._sampler_board_table(samplers, None)
            )
            return self.html("Sampler board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/sampler-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._sampler_board_table(samplers, asof)
        )
        return self.html("Sampler board", body)

    def _sampler_board_table(self, samplers: list[_Sampler], asof: date | None) -> str:
        rows = ""
        for sampler in samplers:
            counts = (
                f"{sampler.samples} samples · {sampler.over} over limit · "
                f"{sampler.at} at limit · {sampler.under} under limit · "
                f"{sampler.over_without} over without action · "
                f"{sampler.withdrawn} withdrawn samples · "
                f"{sampler.after} after as-of · {len(sampler.agents)} agents · "
                f"{len(sampler.sites)} sites"
            )
            share = "undefined" if asof is None else sampler.share
            if sampler.latest_id and asof is not None:
                days = (asof - date.fromisoformat(sampler.latest_date)).days
                latest = (
                    f"highest {esc(sampler.highest_id)} at "
                    f"{sampler.highest_pct}% of limit · latest "
                    f"{esc(sampler.latest_id)} on "
                    f"{esc(sampler.latest_date)}, {days} days before"
                )
            elif sampler.latest_id:
                latest = (
                    f"highest {esc(sampler.highest_id)} at "
                    f"{sampler.highest_pct}% of limit · latest "
                    f"{esc(sampler.latest_id)} on {esc(sampler.latest_date)}"
                )
            else:
                latest = "no live sample by then"
            rows += (
                f"<tr><td>{esc(sampler.name) if sampler.name else 'not recorded'}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Sampler</th><th>Samples</th>"
            "<th>Over share</th><th>Highest and latest live sample</th></tr>"
            + rows
            + "</table>"
        )

    def sampler_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._sampler_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        samplers = self._sampler_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "sampler",
                "samples",
                "over_limit",
                "at_limit",
                "under_limit",
                "over_share",
                "over_without_action",
                "withdrawn_samples",
                "after_asof",
                "agents",
                "sites",
                "highest_sample",
                "highest_percent_of_limit",
                "latest_sample",
                "latest_sample_date",
            ]
        )
        for sampler in samplers:
            values: list[object] = [
                asof.isoformat(),
                sampler.name if sampler.name else "not recorded",
                sampler.samples,
                sampler.over,
                sampler.at,
                sampler.under,
                sampler.share,
                sampler.over_without,
                sampler.withdrawn,
                sampler.after,
                len(sampler.agents),
                len(sampler.sites),
                sampler.highest_id,
                str(sampler.highest_pct) if sampler.highest_id else "",
                sampler.latest_id,
                sampler.latest_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("sampler-board.csv", out.getvalue())
