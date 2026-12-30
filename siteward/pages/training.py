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
    PageMixin,
    Response,
    Row,
    esc,
    worker_company_ended,
)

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


class TrainingMixin(PageMixin):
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
                f"<td>{esc(r['trainer_or_evaluator'])}</td>"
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
        )
        return self.html(
            "Training import",
            f"<h1>Training import</h1><div class='ok'>"
            f"{len(rows)} imported (delimiter "
            f"'{esc(delimiter)}').</div>"
            "<p><a href='/training'>Training</a></p>",
        )

    def training_withdraw(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        record_pk: str,
    ) -> Response:
        raw_reason = f.get("reason", "")
        reason = raw_reason.strip()
        if method != "POST" or not reason:
            return self.html(
                "Training",
                self.errors_block(
                    [
                        (
                            "A written withdraw reason is required; the record "
                            "stays in history, nothing is deleted."
                        )
                    ]
                )
                + "<p><a href='/training'>Training</a></p>",
            )
        problem = self._control_char(
            "Withdraw reason", raw_reason, long_text=True
        ) or self._too_long("Withdraw reason", reason, 10000)
        if problem:
            return self.html(
                "Training",
                self.errors_block([problem])
                + "<p><a href='/training'>Training</a></p>",
            )
        rec = conn.execute(
            "SELECT record_id, superseded_by FROM training_records "
            "WHERE id=? AND withdrawn=0",
            (int(record_pk),),
        ).fetchone()
        cur = conn.execute(
            "UPDATE training_records SET withdrawn=1, "
            "withdraw_reason=? WHERE id=? AND withdrawn=0",
            (reason, int(record_pk)),
        )
        if cur.rowcount != 1:
            row = conn.execute(
                "SELECT record_id,withdraw_reason FROM training_records WHERE id=?",
                (int(record_pk),),
            ).fetchone()
            if row is None:
                return self.html("Not found", "<h1>Not found</h1>", "404 Not Found")
            return self.html(
                "Training",
                self.errors_block(
                    [
                        (
                            f"Record {row['record_id']} is already withdrawn "
                            f"({row['withdraw_reason']}); nothing changed and "
                            f"the first reason stays in history."
                        )
                    ]
                )
                + "<p>Nothing was saved.</p>"
                + "<p><a href='/training'>Training</a></p>",
            )
        if rec:
            # Undo from the screen: withdrawing a renewal restores
            # the record it superseded (repointed to whatever
            # superseded the renewal, usually nothing).
            conn.execute(
                "UPDATE training_records SET superseded_by=? WHERE superseded_by=?",
                (rec["superseded_by"], rec["record_id"]),
            )
        store.audit(conn, "training", record_pk, "withdrawn", reason)
        return self.redirect("/training")
