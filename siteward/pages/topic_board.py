"""Topic board: toolbox talks per topic at a date.

A view over the existing toolbox talk register, not a second
register. The instruction duty behind the record is
1926.21(b)(2) (README, Toolbox talks); it prescribes no
frequency, duration or topic, so no topic quota or
attendance-share target is assumed and the topic is read as
recorded. The board is read at an as-of date the manager
enters and nothing is preselected. Per topic it shows live
talks held by then, attendance present and expected across
them with the share in Decimal and undefined when nobody was
expected, the sites and presenters covered, and the latest
live talk with its presenter and days before the date.
Withdrawn talks and talks dated after the entered date are
counted apart and enter no live count; a topic with no live
talk by then is named. Recording, correcting, withdrawing, or
restoring a talk on the toolbox screens moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from ..importing_common import identity_key
from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell


class _Topic:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.withdrawn = 0
        self.after = 0
        self.present = 0
        self.expected = 0
        self.sites: set[str] = set()
        self.presenters: set[str] = set()
        self.latest_date = ""
        self.latest_presenter = ""

    @property
    def share(self) -> str:
        return _share(self.present, self.expected)


class TopicBoardMixin(BoardCommonMixin):
    def _topic_board_rows(self, conn: Connection, asof: date | None) -> list[_Topic]:
        topics: dict[str, _Topic] = {}
        for row in conn.execute(
            "SELECT t.*, s.name AS site_name, "
            "(SELECT COUNT(*) FROM toolbox_attendance a "
            "WHERE a.talk_id=t.id) AS expected, "
            "(SELECT COUNT(*) FROM toolbox_attendance a "
            "WHERE a.talk_id=t.id AND a.present=1) AS present "
            "FROM toolbox_talks t JOIN sites s ON s.id=t.site_id "
            "ORDER BY t.talk_date, t.id"
        ):
            name = str(row["topic"])
            key = identity_key(name)
            topic = topics.get(key)
            if topic is None:
                topic = _Topic(name)
                topics[key] = topic
            if asof is not None and str(row["talk_date"]) > asof.isoformat():
                topic.after += 1
                continue
            if row["withdrawn"]:
                topic.withdrawn += 1
                continue
            topic.live += 1
            topic.present += int(row["present"])
            topic.expected += int(row["expected"])
            topic.sites.add(identity_key(str(row["site_name"])))
            topic.presenters.add(identity_key(str(row["presenter"])))
            topic.latest_date = str(row["talk_date"])
            topic.latest_presenter = str(row["presenter"])
        return list(topics.values())

    def _topic_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Topic board",
            href="/topic-board",
        )

    def topic_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._topic_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        topics = self._topic_board_rows(conn, asof)
        live = sum(t.live for t in topics)
        withdrawn = sum(t.withdrawn for t in topics)
        after = sum(t.after for t in topics)
        present = sum(t.present for t in topics)
        expected = sum(t.expected for t in topics)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Topic board</h1>"
            "<p>Toolbox talks per topic as recorded, from the "
            "<a href='/toolbox'>toolbox register</a>: live talks "
            "held by the date you enter, attendance present and "
            "expected, sites and presenters covered, and the "
            "latest live talk. No talk frequency, topic quota, "
            "or attendance-share target is built in; the as-of "
            "date is yours to enter. Record, correct, withdraw, "
            "or restore a talk on the toolbox screens and the "
            "board moves.</p>"
        )
        share = "undefined" if asof is None else _share(present, expected)
        summary = (
            f"<div class='card'><b>topics: {len(topics)}</b>"
            f" · live talks: {live}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}"
            f" · present: {present}"
            f" · expected: {expected}"
            f" · attendance share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which "
                "topics were covered by then; no date is assumed.</p>"
                + summary
                + form
                + self._topic_board_table(topics, None)
            )
            return self.html("Topic board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/topic-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._topic_board_table(topics, asof)
        )
        return self.html("Topic board", body)

    def _topic_board_table(self, topics: list[_Topic], asof: date | None) -> str:
        rows = ""
        for topic in topics:
            counts = (
                f"{topic.live} live · {topic.withdrawn} withdrawn · "
                f"{topic.after} after as-of · {topic.present} present · "
                f"{topic.expected} expected · {len(topic.sites)} sites · "
                f"{len(topic.presenters)} presenters"
            )
            share = "undefined" if asof is None else topic.share
            if topic.latest_date and asof is not None:
                days = (asof - date.fromisoformat(topic.latest_date)).days
                latest = (
                    f"{esc(topic.latest_presenter)} on "
                    f"{esc(topic.latest_date)}, {days} days before"
                )
            elif topic.live:
                latest = f"{esc(topic.latest_presenter)} on {esc(topic.latest_date)}"
            else:
                latest = "no live talk by then"
            rows += (
                f"<tr><td>{esc(topic.name)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Topic</th><th>Talks</th>"
            "<th>Attendance share</th><th>Latest live talk</th></tr>"
            + rows
            + "</table>"
        )

    def topic_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._topic_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        topics = self._topic_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "topic",
                "live_talks",
                "withdrawn",
                "after_asof",
                "present",
                "expected",
                "attendance_share",
                "sites",
                "presenters",
                "latest_live_date",
                "latest_live_presenter",
            ]
        )
        for topic in topics:
            values: list[object] = [
                asof.isoformat(),
                topic.name,
                topic.live,
                topic.withdrawn,
                topic.after,
                topic.present,
                topic.expected,
                topic.share,
                len(topic.sites),
                len(topic.presenters),
                topic.latest_date,
                topic.latest_presenter,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("topic-board.csv", out.getvalue())
