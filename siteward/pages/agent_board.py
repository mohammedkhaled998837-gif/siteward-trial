"""Agent board: exposure samples per agent at a date.

A view over the existing exposure monitoring register, not a
second register. The limit on each sample is the one entered
from the standard cited on it, for example the respirable
crystalline silica PEL in 29 CFR 1926.1153
(https://www.ecfr.gov/current/title-29/section-1926.1153) or
the noise limits in 29 CFR 1926.52
(https://www.ecfr.gov/current/title-29/section-1926.52)
(README, Exposure monitoring); the board holds no limit of
its own, sets no sampling frequency, and assumes no agent
quota, so the agent is read as recorded and the board is
read at a date the manager enters with nothing preselected.
Per agent it counts the live (non-withdrawn) samples taken
by then, over, at, and under the limit entered on each, the
over share in Decimal and undefined when there is no live
sample, the samplers, sites, and task
areas covered, the highest percent of
limit named by sample, over-limit samples without a linked
corrective action, and the latest live sample named with how
many days before the entered date it was taken. Withdrawn
samples and samples taken after the entered date are counted
apart and enter no live count; an agent with no live sample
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


class _Agent:
    def __init__(self, name: str) -> None:
        self.name = name
        self.samples = 0
        self.over = 0
        self.at = 0
        self.under = 0
        self.over_without = 0
        self.withdrawn = 0
        self.after = 0
        self.samplers: set[str] = set()
        self.task_areas: set[str] = set()
        self.sites: set[str] = set()
        self.highest_id = ""
        self.highest_pct = Decimal("-1")
        self.latest_id = ""
        self.latest_date = ""

    @property
    def share(self) -> str:
        return _share(self.over, self.samples)


class AgentBoardMixin(BoardCommonMixin):
    def _agent_board_rows(self, conn: Connection, asof: date | None) -> list[_Agent]:
        agents: dict[str, _Agent] = {}
        for row in conn.execute(
            "SELECT e.*, s.name AS site_name "
            "FROM exposure_samples e "
            "JOIN sites s ON s.id=e.site_id "
            "ORDER BY e.sampled_date, e.id"
        ):
            name = str(row["agent"])
            agent = agents.get(identity_key(name))
            if agent is None:
                agent = _Agent(name)
                agents[identity_key(name)] = agent
            if asof is not None and str(row["sampled_date"]) > asof.isoformat():
                agent.after += 1
                continue
            if row["withdrawn"]:
                agent.withdrawn += 1
                continue
            agent.samples += 1
            status = _status(row)
            if status == "over limit":
                agent.over += 1
                if not row["action_id"]:
                    agent.over_without += 1
            elif status == "at limit":
                agent.at += 1
            else:
                agent.under += 1
            agent.samplers.add(identity_key(str(row["sampled_by"])))
            agent.sites.add(identity_key(str(row["site_name"])))
            agent.task_areas.add(identity_key(str(row["task_area"])))
            pct = _percent(row)
            if pct > agent.highest_pct:
                agent.highest_pct = pct
                agent.highest_id = str(row["sample_id"])
            agent.latest_id = str(row["sample_id"])
            agent.latest_date = str(row["sampled_date"])
        return list(agents.values())

    def _agent_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Agent board",
            href="/agent-board",
        )

    def agent_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._agent_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        agents = self._agent_board_rows(conn, asof)
        samples = sum(s.samples for s in agents)
        over = sum(s.over for s in agents)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Agent board</h1>"
            "<p>Exposure samples per agent as recorded, from "
            "the <a href='/exposure'>exposure monitoring "
            "register</a>: live samples taken by the date you "
            "enter, over, at, and under the limit entered on "
            "each sample, the samplers, sites, and task "
            "areas covered, the "
            "highest percent of limit, and the latest live "
            "sample. The board holds no limit of its own, sets "
            "no sampling frequency, and assumes no agent "
            "quota; the as-of date is yours to enter. Record, "
            "convert, correct, withdraw, or restore a sample on "
            "the exposure screen and the board moves.</p>"
        )
        share = "undefined" if asof is None else _share(over, samples)
        summary = (
            f"<div class='card'><b>agents: {len(agents)}</b>"
            f" · samples: {samples}"
            f" · over limit: {over}"
            f" · at limit: {sum(s.at for s in agents)}"
            f" · under limit: {sum(s.under for s in agents)}"
            f" · over share: {share}"
            f" · over without action: {sum(s.over_without for s in agents)}"
            f" · withdrawn samples: {sum(s.withdrawn for s in agents)}"
            f" · after as-of: {sum(s.after for s in agents)}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read the samples by "
                "agent by then; no date is assumed.</p>"
                + summary
                + form
                + self._agent_board_table(agents, None)
            )
            return self.html("Agent board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/agent-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._agent_board_table(agents, asof)
        )
        return self.html("Agent board", body)

    def _agent_board_table(self, agents: list[_Agent], asof: date | None) -> str:
        rows = ""
        for agent in agents:
            counts = (
                f"{agent.samples} samples · {agent.over} over limit · "
                f"{agent.at} at limit · {agent.under} under limit · "
                f"{agent.over_without} over without action · "
                f"{agent.withdrawn} withdrawn samples · "
                f"{agent.after} after as-of · {len(agent.samplers)} samplers · "
                f"{len(agent.sites)} sites · {len(agent.task_areas)} task areas"
            )
            share = "undefined" if asof is None else agent.share
            if agent.latest_id and asof is not None:
                days = (asof - date.fromisoformat(agent.latest_date)).days
                latest = (
                    f"highest {esc(agent.highest_id)} at "
                    f"{agent.highest_pct}% of limit · latest "
                    f"{esc(agent.latest_id)} on "
                    f"{esc(agent.latest_date)}, {days} days before"
                )
            elif agent.latest_id:
                latest = (
                    f"highest {esc(agent.highest_id)} at "
                    f"{agent.highest_pct}% of limit · latest "
                    f"{esc(agent.latest_id)} on {esc(agent.latest_date)}"
                )
            else:
                latest = "no live sample by then"
            rows += (
                f"<tr><td>{esc(agent.name) if agent.name else 'not recorded'}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Agent</th><th>Samples</th>"
            "<th>Over share</th><th>Highest and latest live sample</th></tr>"
            + rows
            + "</table>"
        )

    def agent_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._agent_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        agents = self._agent_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "agent",
                "samples",
                "over_limit",
                "at_limit",
                "under_limit",
                "over_share",
                "over_without_action",
                "withdrawn_samples",
                "after_asof",
                "samplers",
                "sites",
                "task_areas",
                "highest_sample",
                "highest_percent_of_limit",
                "latest_sample",
                "latest_sample_date",
            ]
        )
        for agent in agents:
            values: list[object] = [
                asof.isoformat(),
                agent.name if agent.name else "not recorded",
                agent.samples,
                agent.over,
                agent.at,
                agent.under,
                agent.share,
                agent.over_without,
                agent.withdrawn,
                agent.after,
                len(agent.samplers),
                len(agent.sites),
                len(agent.task_areas),
                agent.highest_id,
                str(agent.highest_pct) if agent.highest_id else "",
                agent.latest_id,
                agent.latest_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("agent-board.csv", out.getvalue())
