"""Toolbox talk withdraw/restore and attendance CSV, split
from toolbox_detail.py by job; ToolboxDetailMixin inherits
this, so the combined class is unchanged.
"""

import csv
import io
from typing import TYPE_CHECKING, cast

from .. import store
from .common import (
    Connection,
    Fields,
    Files,
    PageMixin,
    Response,
    Row,
    before_hire_worker_error,
    ended_company_worker_error,
)
from .drills_actions import csv_cell as _csv_safe

__all__ = ["ToolboxWithdrawMixin"]


class ToolboxWithdrawMixin(PageMixin):
    if TYPE_CHECKING:
        # Provided by ToolboxDetailMixin/ToolboxMixin combined.
        def _attendance(self, conn: Connection, talk_id: int) -> list[Row]: ...

        def _duplicate_talk(
            self,
            conn: Connection,
            site_id: int,
            talk_date: str,
            topic: str,
            exclude_id: int | None = None,
        ) -> Row | None: ...

        def _talk_or_404(
            self, conn: Connection, talk_id: str
        ) -> tuple[Row | None, Response | None]: ...

        @staticmethod
        def _corrections(conn: Connection, talk_id: int) -> list[Row]: ...

    def toolbox_withdraw(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        talk_id: str,
        action: str,
    ) -> Response:
        talk, missing_resp = self._talk_or_404(conn, talk_id)
        if talk is None:
            return cast(Response, missing_resp)
        reason = f.get("reason", "").strip()
        errors: list[str] = []
        if not reason:
            errors.append(f"{action.capitalize()} reason is required.")
        if action == "withdraw" and talk["withdrawn"]:
            errors.append(
                "This talk is already withdrawn — "
                f"{talk['withdraw_reason']}; nothing was saved."
            )
        if action == "restore" and not talk["withdrawn"]:
            errors.append(
                "This talk is not withdrawn, so there is nothing "
                "to restore; nothing was saved."
            )
        if action == "restore" and talk["withdrawn"]:
            # The site may have closed before the talk date while
            # the talk was withdrawn; restoring would revive a
            # talk dated outside the site's life.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (talk["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, str(talk["talk_date"]), "toolbox talk")
            if problem:
                errors.append(problem)
            # The same talk may have been recorded again while this
            # one was withdrawn; restoring would count it twice.
            # The frozen roster was expected on the talk date:
            # hired on or before it and not with a company whose
            # engagement ended before it. Either may have changed
            # while the talk stood withdrawn (a withdrawn talk
            # does not block ending the company), and restoring
            # would revive attendance recording would refuse.
            for row in self._attendance(conn, talk["id"]):
                worker = conn.execute(
                    "SELECT * FROM workers WHERE employee_id=?",
                    (row["employee_id"],),
                ).fetchone()
                if worker is None:
                    continue
                ended = ended_company_worker_error(
                    conn,
                    worker,
                    str(talk["talk_date"]),
                    f"restoring this talk dated {talk['talk_date']}",
                )
                if ended:
                    errors.append(ended)
                before_hire = before_hire_worker_error(
                    worker,
                    str(talk["talk_date"]),
                    "Restoring this talk",
                )
                if before_hire:
                    errors.append(before_hire)
            dup = self._duplicate_talk(
                conn,
                talk["site_id"],
                talk["talk_date"],
                talk["topic"],
                exclude_id=talk["id"],
            )
            if dup is not None:
                errors.append(
                    f"A talk on '{dup['topic']}' at this site on "
                    f"{talk['talk_date']} is already recorded "
                    f"(#{dup['id']}); restoring this one would count "
                    "the talk and its attendance twice, so nothing "
                    "was saved. Withdraw that talk first if this "
                    "sheet is the right one."
                )
        if errors:
            return self.html(
                "Toolbox talk",
                "<h1>Toolbox talk</h1>" + self.errors_block(errors),
                "400 Bad Request",
            )
        if action == "withdraw":
            conn.execute(
                "UPDATE toolbox_talks SET withdrawn=1,withdraw_reason=? WHERE id=?",
                (reason, talk["id"]),
            )
        else:
            conn.execute(
                "UPDATE toolbox_talks SET withdrawn=0,withdraw_reason='' WHERE id=?",
                (talk["id"],),
            )
        store.audit(
            conn,
            "toolbox_talk",
            talk["id"],
            "withdrawn" if action == "withdraw" else "restored",
            reason,
            on=self.today_fn(),
        )
        return self.redirect(f"/toolbox/{talk['id']}")

    def toolbox_csv(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        talk_id: str,
    ) -> Response:
        talk, missing_resp = self._talk_or_404(conn, talk_id)
        if talk is None:
            return cast(Response, missing_resp)
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        writer.writerow(
            [
                "talk_date",
                "site",
                "topic",
                "presenter",
                "employee_id",
                "full_name",
                "attendance",
                "correction",
            ]
        )
        correction = "; ".join(
            f"{c['event']} {c['event_date']}: {c['detail']}"
            if c["event"] != "corrected"
            else f"{c['event_date']}: {c['detail']}"
            for c in self._corrections(conn, talk["id"])
        )
        for r in self._attendance(conn, talk["id"]):
            writer.writerow(
                [
                    talk["talk_date"],
                    _csv_safe(talk["site_name"]),
                    _csv_safe(talk["topic"]),
                    _csv_safe(talk["presenter"]),
                    _csv_safe(r["employee_id"]),
                    _csv_safe(r["full_name"]),
                    "present" if r["present"] else "missing",
                    _csv_safe(correction),
                ]
            )
        return self.download(
            f"toolbox-{talk['talk_date']}-{talk['id']}.csv", buf.getvalue()
        )
