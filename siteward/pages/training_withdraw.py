"""Training record withdraw, split from training.py by job;
TrainingMixin inherits this, so the combined class is
unchanged.
"""

from typing import TYPE_CHECKING

from .. import store
from .common import Connection, Fields, Files, PageMixin, Response


class TrainingWithdrawMixin(PageMixin):
    if TYPE_CHECKING:
        # CorrectRecordsMixin provides these earlier in the SitewardApp MRO.
        @staticmethod
        def _too_long(label: str, value: str, limit: int) -> str | None: ...

        @staticmethod
        def _control_char(
            label: str, value: str, long_text: bool = False
        ) -> str | None: ...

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
        store.audit(
            conn, "training", record_pk, "withdrawn", reason, on=self.today_fn()
        )
        return self.redirect("/training")
