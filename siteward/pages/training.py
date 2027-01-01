"""Training record pages: list, import, supersede, withdraw."""

import itertools
from collections.abc import Callable, Mapping
from datetime import date
from typing import Protocol, cast

from .. import importing, rules, store
from .common import (
    Connection,
    Fields,
    Files,
    Response,
    Row,
    esc,
    worker_company_ended,
)
from .training_withdraw import TrainingWithdrawMixin

# Typed views of helpers not annotated in their own modules yet;
# each signature is the one the helper implements.
training_state = cast(Callable[[Row, date, int | None], str], rules.training_state)
identity_key = cast(Callable[[object], str], importing.identity_key)


class _ParseTraining(Protocol):
    def __call__(
        self,
        text: str,
        *,
        worker_ids: set[str],
        existing_ids: set[str],
        slash_format: str,
        today: date,
        worker_company_ended: Mapping[str, tuple[str, str]],
    ) -> tuple[list[dict[str, str]], list[str], str]: ...


parse_training = cast(_ParseTraining, importing.parse_training)


class TrainingMixin(TrainingWithdrawMixin):
    # CorrectRecordsMixin provides these earlier in the SitewardApp MRO.
    @staticmethod
    def _too_long(label: str, value: str, limit: int) -> str | None: ...

    @staticmethod
    def _control_char(
        label: str, value: str, long_text: bool = False
    ) -> str | None: ...

    def _asof(self, q: Fields) -> date:
        raise NotImplementedError

    def _bad_asof(self, q: Fields, title: str) -> Response | None:
        raise NotImplementedError

    def _upload_text(self, f: Fields, files: Files) -> tuple[str, list[str]]:
        raise NotImplementedError

    def training(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        bad = self._bad_asof(q, "Training")
        if bad is not None:
            return bad
        asof = self._asof(q)
        horizon_raw = store.get_setting(conn, "training_alert_horizon_days")
        horizon = int(horizon_raw) if horizon_raw.isdigit() else None
        records = conn.execute(
            "SELECT * FROM training_records ORDER BY record_id"
        ).fetchall()
        counts = {"expired": 0, "expiring": 0, "trigger-due": 0, "current": 0}
        rows_html = ""
        for r in records:
            if r["withdrawn"]:
                state = "withdrawn"
            elif r["superseded_by"]:
                # Retraining superseded it (docs:53): stays visible
                # as history, never counted in the alerts.
                state = f"superseded by {r['superseded_by']}"
            else:
                state = training_state(r, asof, horizon)
                counts[state] += 1
            label = r["expiry_kind"].replace("_", " ")
            rows_html += (
                f"<tr><td>{esc(r['record_id'])}</td>"
                f"<td>{esc(r['worker_id'])}</td><td>{esc(r['topic'])}</td>"
                f"<td>{esc(r['standard'])}</td>"
                f"<td>{esc(r['training_date'])}</td>"
                f"<td>{esc(r['trainer_or_evaluator'])}"
                + (f"<br>{esc(r['correction_note'])}" if r["correction_note"] else "")
                + "</td>"
                f"<td>{esc(r['evidence'])}</td><td>{esc(label)}</td>"
                f"<td>{esc(r['expiry_or_review_date'])}</td>"
                f"<td>{esc(r['trigger_event'])}"
                + (f"<br>{esc(r['trigger_date'])}" if r["trigger_date"] else "")
                + "</td>"
                f"<td>{esc(state)}"
                + (f" — {esc(r['withdraw_reason'])}" if r["withdrawn"] else "")
                + "</td><td>"
                + (
                    ""
                    if r["withdrawn"] or r["superseded_by"]
                    else f"<form method='post' "
                    f"action='/training/{r['id']}/withdraw'>"
                    "<input name='reason' placeholder='withdraw reason'>"
                    "<button>Withdraw</button></form>"
                )
                + (
                    ""
                    if r["withdrawn"]
                    else f"<form method='post' "
                    f"action='/training/{r['id']}/correct-trainer'>"
                    f"<input name='trainer_or_evaluator' "
                    f"value='{esc(r['trainer_or_evaluator'])}'>"
                    f"<input name='training_date' "
                    f"value='{esc(r['training_date'])}'>"
                    "<input name='reason' placeholder='correction reason'>"
                    "<button>Correct trainer</button></form>"
                )
                + "</td></tr>"
            )
        body = f"<h1>Training</h1><p>As of {asof.isoformat()}.</p>"
        if horizon is None:
            body += (
                "<div class='warn'>Training alert horizon is "
                "not set — choose it in <a href='/settings'>"
                "Settings</a>; no default is assumed, so "
                "'expiring' cannot be counted yet.</div>"
            )
        body += (
            "<div class='card'><b>Alerts:</b> "
            + " · ".join(f"{k}: {v}" for k, v in counts.items())
            + "<p class='small'>Calendar expiry only where the "
            "cited standard sets a period (crane 1926.1427, "
            "forklift 1910.178(l) via 1926.602(d), "
            "respirator 1910.134 via "
            "1926.103); fall/scaffold/confined/signal are "
            "trigger-retraining duties, and an owner review "
            "date is the employer's, never an OSHA expiry. "
            "Sources: docs/training-permits-"
            "subcontractors.md.</p></div>"
        )
        body += (
            "<div class='card'><h2>Import training CSV</h2>"
            "<form method='post' action='/training/import' "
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
            "<table><tr><th>Record</th><th>Worker</th>"
            "<th>Topic</th><th>Standard</th>"
            "<th>Training date</th>"
            "<th>Trainer or evaluator</th><th>Evidence</th>"
            "<th>Expiry kind</th>"
            "<th>Expiry/review date</th><th>Trigger</th>"
            "<th>State</th><th></th></tr>" + rows_html + "</table>"
        )
        return self.html("Training", body)

    def _supersede_training(self, conn: Connection, r: Mapping[str, str]) -> None:
        """Recording a retraining supersedes the old record for the
        same worker+topic+standard; the old stays visible
        (docs/training-permits-subcontractors.md:53). Links form a
        chain by training date, so withdrawing a renewal restores
        exactly the record it superseded. A record imported late
        with an earlier date is itself superseded by the next-later
        record and resurrects no alert. Same-date records are left
        both active — which one is the renewal is not guessed."""
        # Topic/standard sameness is identity, not spelling: case,
        # zero-width and NFC/NFD variants are the same course,
        # including rows stored before canonical
        # storage, so compare in Python, not SQL lower(trim()).
        same = [
            p
            for p in conn.execute(
                "SELECT record_id, topic, standard, training_date, "
                "superseded_by FROM training_records WHERE worker_id=? "
                "AND withdrawn=0 AND record_id<>? "
                "ORDER BY training_date, id",
                (r["worker_id"], r["record_id"]),
            ).fetchall()
            if identity_key(p["topic"]) == identity_key(r["topic"])
            and identity_key(p["standard"]) == identity_key(r["standard"])
        ]
        later = [p for p in same if p["training_date"] > r["training_date"]]
        if later:
            conn.execute(
                "UPDATE training_records SET superseded_by=? WHERE record_id=?",
                (later[0]["record_id"], r["record_id"]),
            )
            return
        priors = [
            p["record_id"]
            for p in same
            if p["training_date"] < r["training_date"] and p["superseded_by"] == ""
        ]
        chain = [*priors, r["record_id"]]
        for old, new in itertools.pairwise(chain):
            conn.execute(
                "UPDATE training_records SET superseded_by=? WHERE record_id=?",
                (new, old),
            )

    @staticmethod
    def _identical_training_errors(
        conn: Connection, rows: list[dict[str, str]]
    ) -> list[str]:
        """The identical live record under a new record_id is the
        same training counted twice; refuse it naming the standing
        record. A withdrawn record does not block re-recording, and
        a same-day session differing in any field stands on its
        own."""
        fields = (
            "worker_id",
            "topic",
            "standard",
            "training_date",
            "trainer_or_evaluator",
            "expiry_kind",
            "expiry_or_review_date",
            "trigger_event",
            "trigger_date",
            "evidence",
        )

        def key(r: Mapping[str, str]) -> tuple[str, ...]:
            return tuple(identity_key(r[field]) for field in fields)

        standing = {
            key(dict(p)): p["record_id"]
            for p in conn.execute(
                "SELECT * FROM training_records WHERE withdrawn=0 AND superseded_by=''"
            ).fetchall()
        }
        errors: list[str] = []
        for r in rows:
            twin = standing.get(key(r))
            if twin is not None:
                errors.append(
                    f"record_id '{r['record_id']}' is identical to "
                    f"standing record '{twin}' (same worker, topic, "
                    "date, trainer and evidence) already recorded — "
                    "duplicate rejected, totals unchanged."
                )
            else:
                standing[key(r)] = r["record_id"]
        return errors

    def training_import(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method != "POST":
            return self.redirect("/training")
        text, errors = self._upload_text(f, files)
        rows: list[dict[str, str]] = []
        delimiter: str
        if not errors:
            worker_ids = {r[0] for r in conn.execute("SELECT employee_id FROM workers")}
            existing = {
                r[0] for r in conn.execute("SELECT record_id FROM training_records")
            }
            rows, errors, delimiter = parse_training(
                text,
                worker_ids=worker_ids,
                existing_ids=existing,
                slash_format=store.get_setting(conn, "import_date_format"),
                today=self.today_fn(),
                worker_company_ended=worker_company_ended(conn),
            )
            if not errors:
                errors = self._identical_training_errors(conn, rows)
        if errors:
            return self.html(
                "Training import",
                "<h1>Training "
                "import</h1><p><b>0 imported.</b></p>"
                + self.errors_block(errors)
                + "<p><a href='/training'>Training</a></p>",
            )
        for r in rows:
            conn.execute(
                "INSERT INTO training_records(record_id,worker_id,"
                "topic,standard,training_date,trainer_or_evaluator,"
                "expiry_kind,expiry_or_review_date,trigger_event,"
                "trigger_date,evidence) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (
                    r["record_id"],
                    r["worker_id"],
                    r["topic"],
                    r["standard"],
                    r["training_date"],
                    r["trainer_or_evaluator"],
                    r["expiry_kind"],
                    r["expiry_or_review_date"],
                    r["trigger_event"],
                    r["trigger_date"],
                    r["evidence"],
                ),
            )
            self._supersede_training(conn, r)
        store.audit(
            conn,
            "training",
            "",
            "imported",
            f"{len(rows)} training records imported (delimiter '{delimiter}').",
            on=self.today_fn(),
        )
        return self.html(
            "Training import",
            f"<h1>Training import</h1><div class='ok'>"
            f"{len(rows)} imported (delimiter "
            f"'{esc(delimiter)}').</div>"
            "<p><a href='/training'>Training</a></p>",
        )

    def training_correct_trainer(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        record_pk: str,
    ) -> Response:
        """Correct a misspelled trainer name or mistyped training date."""
        rec = conn.execute(
            "SELECT * FROM training_records WHERE id=?", (int(record_pk),)
        ).fetchone()
        trainer = f.get("trainer_or_evaluator", "").strip()
        # Absent field (old form) keeps the recorded date; a blank
        # submitted date is refused, never filled in.
        training_date = (
            f.get("training_date", "").strip()
            if "training_date" in f
            else (str(rec["training_date"]) if rec is not None else "")
        )
        reason = f.get("reason", "").strip()
        errors: list[str] = []
        if rec is None:
            errors.append("Training record not found; nothing was saved.")
        elif rec["withdrawn"]:
            errors.append(f"Record {rec['record_id']} is withdrawn; nothing was saved.")
        date_changed = rec is not None and training_date != rec["training_date"]
        if not trainer:
            errors.append("trainer_or_evaluator is empty; nothing was saved.")
        elif (
            rec is not None
            and trainer == rec["trainer_or_evaluator"]
            and not date_changed
        ):
            errors.append(
                f"trainer_or_evaluator is already {trainer}; nothing was saved."
            )
        elif control := self._control_char(
            "trainer_or_evaluator", f.get("trainer_or_evaluator", "")
        ):
            errors.append(control + "; nothing was saved.")
        if "training_date" in f and not training_date:
            errors.append("training_date is empty; nothing was saved.")
        elif training_date and not self.valid_date(training_date):
            errors.append(
                f"training_date '{training_date}' is not a valid "
                "YYYY-MM-DD date; nothing was saved."
            )
        elif training_date and training_date > self.today_fn().isoformat():
            errors.append(
                f"training_date {training_date} is after today "
                f"({self.today_fn()}); training already done cannot "
                "be dated in the future; nothing was saved."
            )
        elif rec is not None and date_changed:
            if rec["expiry_or_review_date"] and (
                training_date > rec["expiry_or_review_date"]
            ):
                errors.append(
                    f"training_date {training_date} is after the "
                    f"expiry/review date {rec['expiry_or_review_date']}; "
                    "nothing was saved."
                )
            if rec["trigger_date"] and training_date > rec["trigger_date"]:
                errors.append(
                    f"training_date {training_date} is after the "
                    f"trigger date {rec['trigger_date']}; nothing was saved."
                )
            ended = worker_company_ended(conn).get(identity_key(rec["worker_id"]))
            if ended and training_date > ended[1]:
                errors.append(
                    f"training_date {training_date} for {rec['worker_id']} "
                    f"is after {ended[1]}, when their company "
                    f"'{ended[0]}' ended its engagement; nothing was saved."
                )
            # Moving the date must not reorder the supersede chain:
            # another standing record for the same worker, topic and
            # standard, or this record already superseded, means the
            # chain order is recorded history, not corrected here.
            chain = [
                p
                for p in conn.execute(
                    "SELECT record_id, topic, standard FROM training_records "
                    "WHERE worker_id=? AND withdrawn=0 AND id<>?",
                    (rec["worker_id"], rec["id"]),
                ).fetchall()
                if identity_key(p["topic"]) == identity_key(rec["topic"])
                and identity_key(p["standard"]) == identity_key(rec["standard"])
            ]
            if rec["superseded_by"] or chain:
                other = rec["superseded_by"] or chain[0]["record_id"]
                errors.append(
                    f"Record {rec['record_id']} stands in a retraining "
                    f"chain with {other}; its training_date is not "
                    "corrected here — withdraw and re-record it so the "
                    "chain is rebuilt. Nothing was saved."
                )
        if not reason:
            errors.append("reason is empty; nothing was saved.")
        if (
            rec is not None
            and not rec["withdrawn"]
            and not rec["superseded_by"]
            and trainer
            and (trainer != rec["trainer_or_evaluator"] or date_changed)
        ):
            # The same identity rule as import: correcting the
            # trainer must not make this standing record identical
            # to another standing one, or one training would count
            # twice. A withdrawn or superseded record does not
            # block, matching the import door.
            fields = (
                "worker_id",
                "topic",
                "standard",
                "training_date",
                "expiry_kind",
                "expiry_or_review_date",
                "trigger_event",
                "trigger_date",
                "evidence",
            )
            for other in conn.execute(
                "SELECT * FROM training_records WHERE withdrawn=0 "
                "AND superseded_by='' AND id<>?",
                (rec["id"],),
            ):
                candidate = dict(rec)
                candidate["training_date"] = training_date
                if identity_key(other["trainer_or_evaluator"]) == identity_key(
                    trainer
                ) and all(
                    identity_key(other[field]) == identity_key(candidate[field])
                    for field in fields
                ):
                    errors.append(
                        f"Correcting the trainer to {trainer} would make "
                        f"record {rec['record_id']} identical to standing "
                        f"record {other['record_id']} (same worker, topic, "
                        "date, trainer and evidence) already recorded — "
                        "duplicate rejected, nothing was saved."
                    )
                    break
        if errors or rec is None:
            return self.html(
                "Training",
                self.errors_block(errors) + "<p><a href='/training'>Training</a></p>",
            )
        changes = []
        if trainer != rec["trainer_or_evaluator"]:
            changes.append(f"trainer {rec['trainer_or_evaluator']} -> {trainer}")
        if date_changed:
            changes.append(f"training_date {rec['training_date']} -> {training_date}")
        note = "; ".join(changes) + f": {reason}"
        if rec["correction_note"]:
            note = rec["correction_note"] + "; " + note
        conn.execute(
            "UPDATE training_records SET trainer_or_evaluator=?, "
            "training_date=?, correction_note=? WHERE id=?",
            (trainer, training_date, note, int(record_pk)),
        )
        store.audit(conn, "training", record_pk, "trainer corrected", note)
        return self.redirect("/training")
