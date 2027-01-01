"""Trainer board: training records per trainer at a date.

A view over the training register, not a second register.
29 CFR 1926.21(b)(2) requires the employer to instruct each
employee in recognizing and avoiding unsafe conditions
(README, Training,
https://www.osha.gov/laws-regs/regulations/standardnumber/
1926/1926.21); it sets no general validity period and no
trainer quota, so none is assumed, each record's entered
expiry/review or trigger date decides its state exactly as on
the training screen, and a trainer typed respelled
(case or spacing) is the same trainer and counts once under
the first recorded spelling, a blank one shown as not
recorded and never merged into a person. The board is read
at a date and alert horizon the manager enters; nothing is assumed or preselected. Per
trainer it counts live records expired, trigger-due, expiring
within the entered horizon, and current, the in-date share in
Decimal (undefined when the trainer has no live record), the
topics and workers touched, and the oldest expired record by
name. Withdrawn and superseded records are counted apart and
records trained after the entered date enter no count.
Importing, withdrawing, or restoring a record on the training
screens moves the board.
"""

import csv
import io
from collections.abc import Callable
from datetime import date
from typing import cast
from urllib.parse import quote

from .. import rules
from ..importing_common import identity_key
from .board_common import TrainingBoardGroup, horizon_board_inputs, percent_share
from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell

training_state = cast(Callable[[Row, date, int | None], str], rules.training_state)


_share = percent_share
_Trainer = TrainingBoardGroup


class TrainerBoardMixin(PageMixin):
    def _trainer_board_rows(
        self, conn: Connection, asof: date | None, horizon: int | None
    ) -> tuple[list[_Trainer], int]:
        trainers: dict[str, _Trainer] = {}
        after = 0
        rows = conn.execute(
            "SELECT * FROM training_records ORDER BY training_date, id"
        ).fetchall()
        for row in rows:
            name = str(row["trainer_or_evaluator"])
            trainer = trainers.setdefault(identity_key(name), _Trainer(name))
            if asof is not None and row["training_date"] > asof.isoformat():
                after += 1
                continue
            if row["withdrawn"]:
                trainer.withdrawn += 1
                continue
            if row["superseded_by"]:
                trainer.superseded += 1
                continue
            trainer.live += 1
            trainer.topics.add(identity_key(str(row["topic"])))
            trainer.workers.add(identity_key(str(row["worker_id"])))
            if asof is None:
                continue
            state = training_state(cast(Row, row), asof, horizon)
            if state == "expired":
                trainer.expired += 1
                expiry = str(row["expiry_or_review_date"])
                if not trainer.oldest_expired or expiry < trainer.oldest_expired:
                    trainer.oldest_expired = expiry
                    trainer.oldest_record = str(row["record_id"])
            elif state == "trigger-due":
                trainer.trigger_due += 1
            elif state == "expiring":
                trainer.expiring += 1
            else:
                trainer.current += 1
        ordered = sorted(trainers.values(), key=lambda t: t.name)
        return ordered, after

    def _trainer_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, int | None, Response | None]:
        return horizon_board_inputs(
            self, q, csv_export=csv_export, href="/trainer-board", title="Trainer board"
        )

    def trainer_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, horizon, bad = self._trainer_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        trainers, after = self._trainer_board_rows(conn, asof, horizon)
        live = sum(t.live for t in trainers)
        withdrawn = sum(t.withdrawn for t in trainers)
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
            "<h1>Trainer board</h1>"
            "<p>Live training records per trainer, from the "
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
                f"<div class='card'><b>trainers: {len(trainers)}</b>"
                f" · live: {live}"
                f" · withdrawn: {withdrawn}</div>"
                + form
                + self._trainer_board_table(trainers, None)
            )
            return self.html("Trainer board", body)
        expired = sum(t.expired for t in trainers)
        trigger_due = sum(t.trigger_due for t in trainers)
        body = (
            intro + f"<p>As of {asof.isoformat()}, horizon {horizon} days.</p>"
            f"<div class='card'><b>trainers: {len(trainers)}</b>"
            f" · live: {live}"
            f" · expired: {expired}"
            f" · trigger-due: {trigger_due}"
            f" · expiring: {sum(t.expiring for t in trainers)}"
            f" · current: {sum(t.current for t in trainers)}"
            f" · in-date share: {_share(live - expired - trigger_due, live)}"
            f" · withdrawn: {withdrawn}"
            f" · superseded: {sum(t.superseded for t in trainers)}"
            f" · trained after as-of: {after}</div>"
            + form
            + f"<p><a href='/trainer-board.csv?asof="
            f"{quote(asof.isoformat())}&horizon_days={horizon}'>"
            "Download board CSV</a></p>" + self._trainer_board_table(trainers, asof)
        )
        return self.html("Trainer board", body)

    def _trainer_board_table(self, trainers: list[_Trainer], asof: date | None) -> str:
        rows = ""
        for trainer in trainers:
            if trainer.live == 0:
                state = "no live record"
            elif asof is None:
                state = "live"
            elif trainer.expired:
                days = (asof - date.fromisoformat(trainer.oldest_expired)).days
                state = f"expired, oldest {days} days"
            elif trainer.trigger_due:
                state = "trigger-due"
            elif trainer.expiring:
                state = "expiring"
            else:
                state = "current"
            if asof is None:
                counts = f"{trainer.live} live"
                share = "undefined"
            else:
                counts = (
                    f"{trainer.live} live · {trainer.expired} expired · "
                    f"{trainer.trigger_due} trigger-due · "
                    f"{trainer.expiring} expiring · "
                    f"{trainer.current} current"
                )
                share = trainer.share
            rows += (
                f"<tr><td>{esc(trainer.name) if trainer.name else 'not recorded'}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{len(trainer.topics)}</td>"
                f"<td>{len(trainer.workers)}</td>"
                f"<td>{esc(trainer.oldest_record)}</td>"
                f"<td>{esc(trainer.oldest_expired)}</td>"
                f"<td>{trainer.withdrawn} withdrawn · "
                f"{trainer.superseded} superseded</td></tr>"
            )
        return (
            "<table><tr><th>Trainer</th><th>State</th>"
            "<th>Live records</th><th>In-date share</th>"
            "<th>Topics</th><th>Workers</th>"
            "<th>Oldest expired record</th><th>Expired on</th>"
            "<th>Closed</th></tr>" + rows + "</table>"
        )

    def trainer_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, horizon, bad = self._trainer_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None and horizon is not None
        trainers, _after = self._trainer_board_rows(conn, asof, horizon)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "horizon_days",
                "trainer",
                "live",
                "expired",
                "trigger_due",
                "expiring",
                "current",
                "in_date_share",
                "topics",
                "workers",
                "oldest_expired_record",
                "oldest_expired_on",
                "withdrawn",
                "superseded",
            ]
        )
        for trainer in trainers:
            values: list[object] = [
                asof.isoformat(),
                horizon,
                trainer.name if trainer.name else "not recorded",
                trainer.live,
                trainer.expired,
                trainer.trigger_due,
                trainer.expiring,
                trainer.current,
                trainer.share,
                len(trainer.topics),
                len(trainer.workers),
                trainer.oldest_record,
                trainer.oldest_expired,
                trainer.withdrawn,
                trainer.superseded,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("trainer-board.csv", out.getvalue())
