"""Corrections page: the audit log of screen-made changes."""

from typing import TYPE_CHECKING

from .common import Connection, Fields, Files, PageMixin, Response, Row, esc


class AuditCorrectionsMixin(PageMixin):
    if TYPE_CHECKING:
        # Provided by CorrectRecordsMixin in the combined app.
        @staticmethod
        def _control_char(
            label: str, value: str, long_text: bool = False
        ) -> str | None: ...

    def corrections(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        # Permit close/cancel history shows the entered closed_at,
        # including rows audited before it was part of the detail.
        permit_closed: dict[str, str] = {
            r["permit_id"]: r["closed_at"]
            for r in conn.execute(
                "SELECT permit_id, closed_at FROM permits WHERE closed_at<>''"
            )
        }

        def detail(r: Row) -> str:
            text: str = r["detail"]
            closed_at: str = permit_closed.get(r["entity_id"], "")
            if (
                r["entity"] == "permit"
                and closed_at
                and r["event"]
                in ("closed", "cancelled", "cancelled_retained", "terminated")
                and closed_at not in text
            ):
                text = f"closed_at: {closed_at} — {text}"
            return text

        rows = "".join(
            f"<tr><td>{esc(r['event_date'])}</td><td>{esc(r['entity'])} "
            f"{esc(r['entity_id'])}</td><td>{esc(r['event'])}</td>"
            f"<td>{esc(detail(r))}</td></tr>"
            for r in conn.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT 200")
        )
        total = conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
        note = (
            f"<p class='small'>Showing latest 200 of {total} "
            "corrections; older corrections are not shown.</p>"
            if total > 200
            else ""
        )
        body = (
            "<h1>Corrections</h1><p>Every undo, edit, withdrawal and "
            "reversal made from the screen, newest first.</p>"
            + note
            + "<div class='card'><table><tr><th>Date</th><th>Record</th>"
            f"<th>Change</th><th>Detail</th></tr>{rows}</table></div>"
        )
        return self.html("Corrections", body)
