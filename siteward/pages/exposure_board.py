"""Exposure board: samples per site as of a day.

A view over the exposure monitoring register for the as-of date
the manager chooses: per site the standing samples on or before
that day, over / at / under the limit entered on each sample,
the over share in Decimal (undefined with no standing sample,
never zero), the latest sample, the highest percent of limit
named by sample, over-limit samples with and without a linked
corrective action, and agents named by count. No second
register and no limit of its own: recording, converting,
correcting, withdrawing, or restoring a sample on the exposure
screen moves the board. Withdrawn samples and samples after
the chosen day are counted apart and enter no site count; a
site with no standing sample by then is named apart.

The limit on each sample is the one the manager entered from
the standard cited in its limit-basis field, for example the
respirable crystalline silica PEL in 29 CFR 1926.1153
(https://www.ecfr.gov/current/title-29/section-1926.1153) or
the noise limits in 29 CFR 1926.52
(https://www.ecfr.gov/current/title-29/section-1926.52); the
board preselects no limit and sets no sampling frequency, so
dates, agents and limits shown are the ones entered.
"""

import csv
import io
from datetime import date

from ..importing_common import identity_key
from .boards_common import share as _share
from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell
from .exposure_io import _percent, _status


class _Site:
    def __init__(self, name: str) -> None:
        self.name = name
        self.samples: list[Row] = []

    def count(self, status: str) -> int:
        return sum(1 for s in self.samples if _status(s) == status)

    @property
    def over(self) -> list[Row]:
        return [s for s in self.samples if _status(s) == "over limit"]

    @property
    def over_without(self) -> int:
        return sum(1 for s in self.over if not s["action_id"])


class ExposureBoardMixin(PageMixin):
    # CorrectRecordsMixin provides these earlier in the MRO.
    def _asof(self, q: Fields) -> date:
        raise NotImplementedError

    def _bad_asof(self, q: Fields, title: str) -> Response | None:
        raise NotImplementedError

    def _exposure_board(
        self, conn: Connection, asof: date
    ) -> tuple[list[_Site], int, int]:
        rows = conn.execute("SELECT id, name FROM sites ORDER BY name, id").fetchall()
        sites = [_Site(str(row["name"])) for row in rows]
        by_id = {int(row["id"]): site for row, site in zip(rows, sites, strict=True)}
        withdrawn = 0
        after = 0
        for sample in conn.execute(
            "SELECT * FROM exposure_samples ORDER BY sampled_date, id"
        ):
            if sample["withdrawn"]:
                withdrawn += 1
                continue
            if str(sample["sampled_date"]) > asof.isoformat():
                after += 1
                continue
            by_id[int(sample["site_id"])].samples.append(sample)
        return sites, withdrawn, after

    def exposure_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        bad = self._bad_asof(q, "Exposure board")
        if bad is not None:
            return bad
        asof = self._asof(q)
        sites, withdrawn, after = self._exposure_board(conn, asof)
        with_sample = [s for s in sites if s.samples]
        samples = sum(len(s.samples) for s in sites)
        over = sum(len(s.over) for s in sites)
        body = (
            "<h1>Exposure board</h1>"
            f"<p>Exposure samples per site as of {asof.isoformat()}, "
            "from the exposure monitoring register, against the "
            "limit entered on each sample from the standard cited "
            "there (for example silica 29 CFR 1926.1153 or noise "
            "29 CFR 1926.52); the board holds no limit of its own "
            "and sets no sampling frequency. Record, convert, "
            "correct, withdraw, or restore on the "
            "<a href='/exposure'>exposure monitoring screen</a> "
            "and the board moves.</p>"
            "<form method='get' action='/exposure-board'>"
            f"<label>As of <input name='asof' value='{asof.isoformat()}'>"
            "</label> <button>Show board</button></form>"
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · with a sample: {len(with_sample)}"
            f" · without a sample: {len(sites) - len(with_sample)}"
            f" · samples: {samples}"
            f" · over limit: {over}"
            f" · at limit: {sum(s.count('at limit') for s in sites)}"
            f" · under limit: {sum(s.count('under limit') for s in sites)}"
            f" · over share: {_share(over, samples)}"
            f" · over without action: {sum(s.over_without for s in sites)}"
            f" · withdrawn samples: {withdrawn}"
            f" · samples after as-of: {after}</div>"
            f"<p><a href='/exposure-board.csv?asof={asof.isoformat()}'>"
            "Download exposure board CSV</a></p>"
        )
        for site in sites:
            if not site.samples:
                body += (
                    f"<h2>{esc(site.name)}</h2>"
                    "<p>no sample recorded by this day · "
                    "over share: undefined</p>"
                )
                continue
            highest = max(site.samples, key=_percent)
            # One agent respelled with different case or spacing is
            # the same agent, never two lines splitting its count;
            # the first recorded spelling stays the displayed name.
            agents: dict[str, tuple[str, int]] = {}
            for sample in site.samples:
                key = identity_key(str(sample["agent"]))
                name, count = agents.get(key, (str(sample["agent"]), 0))
                agents[key] = (name, count + 1)
            agent_text = "".join(
                f"<li>{esc(agent)}: {count}</li>"
                for agent, count in sorted(agents.values())
            )
            body += (
                f"<h2>{esc(site.name)}</h2>"
                f"<p>samples: {len(site.samples)}"
                f" · over limit: {len(site.over)}"
                f" · at limit: {site.count('at limit')}"
                f" · under limit: {site.count('under limit')}"
                f" · over share: {_share(len(site.over), len(site.samples))}"
                f" · latest sample {esc(str(site.samples[-1]['sampled_date']))}"
                f" · highest {esc(str(highest['sample_id']))} at "
                f"{_percent(highest)}% of limit"
                f" · over with action: {len(site.over) - site.over_without}"
                f" · over without action: {site.over_without}</p>"
                f"<ul>{agent_text}</ul>"
            )
        return self.html("Exposure board", body)

    def exposure_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        bad = self._bad_asof(q, "Exposure board")
        if bad is not None:
            return bad
        asof = self._asof(q)
        sites, _withdrawn, _after = self._exposure_board(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "site",
                "samples",
                "over_limit",
                "at_limit",
                "under_limit",
                "over_share",
                "latest_sample",
                "highest_sample",
                "highest_percent_of_limit",
                "over_with_action",
                "over_without_action",
            ]
        )
        for site in sites:
            highest = max(site.samples, key=_percent) if site.samples else None
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        asof.isoformat(),
                        site.name,
                        len(site.samples),
                        len(site.over),
                        site.count("at limit"),
                        site.count("under limit"),
                        _share(len(site.over), len(site.samples)),
                        str(site.samples[-1]["sampled_date"]) if site.samples else "",
                        str(highest["sample_id"]) if highest else "",
                        f"{_percent(highest)}%" if highest else "",
                        len(site.over) - site.over_without,
                        site.over_without,
                    )
                ]
            )
        return self.download("exposure-board.csv", out.getvalue())
