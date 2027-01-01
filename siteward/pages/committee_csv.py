"""Safety committee CSV export pages."""

import csv
import io

from .committee_common import CommitteeCommonMixin, _csv_cell, _next_due
from .common import Connection, Fields, Files, Response, Row


class CommitteeCsvMixin(CommitteeCommonMixin):
    # -- export -----------------------------------------------------------
    def _committee_csv_rows(
        self, conn: Connection, meetings: list[Row], today: str
    ) -> str:
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "meeting_id",
                "site",
                "meeting_date",
                "chair",
                "cadence_days",
                "next_meeting_due",
                "status",
                "present",
                "absent",
                "decision",
                "decision_owner",
                "decision_due",
                "overdue",
                "action_title",
                "action_status",
                "correction_note",
            ]
        )
        for m in meetings:
            present, absent = conn.execute(
                "SELECT SUM(present), SUM(1-present) FROM committee_attendees "
                "WHERE meeting_id=?",
                (m["id"],),
            ).fetchone()
            base = [
                m["meeting_id"],
                m["site_name"],
                m["meeting_date"],
                m["chair"],
                m["cadence_days"],
                _next_due(m),
                "withdrawn" if m["withdrawn"] else "held",
                int(present or 0),
                int(absent or 0),
            ]
            note = "; ".join(
                f"corrected {e['event_date']}: {e['detail']}"
                for e in conn.execute(
                    "SELECT event_date, detail FROM audit_log WHERE "
                    "entity='committee_meeting' AND entity_id=? AND "
                    "event IN ('chair_corrected','decision_owner_corrected',"
                    "'withdrawn','restored',"
                    "'decision_text_corrected','decision_due_corrected') "
                    "ORDER BY event_date, id",
                    (str(m["id"]),),
                ).fetchall()
            )
            decs = self._decision_rows(conn, m["id"])
            if not decs:
                writer.writerow([_csv_cell(v) for v in base + [""] * 6 + [note]])
            for d in decs:
                writer.writerow(
                    [
                        _csv_cell(v)
                        for v in [
                            *base,
                            d["decision"],
                            d["owner"],
                            d["due_date"],
                            "overdue"
                            if self._overdue(d, today) and not m["withdrawn"]
                            else "",
                            d["action_title"] or "",
                            d["action_status"] or "",
                            note,
                        ]
                    ]
                )
        return out.getvalue()

    def committee_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        meetings = conn.execute(
            "SELECT m.*, s.name AS site_name FROM committee_meetings m "
            "JOIN sites s ON s.id=m.site_id ORDER BY m.meeting_date, m.id"
        ).fetchall()
        return self.download(
            "safety-committee.csv",
            self._committee_csv_rows(conn, meetings, self.today_fn().isoformat()),
        )

    def committee_one_csv(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        m = self._meeting(conn, pk)
        if m is None:
            return self.html(
                "Safety committee meeting", "<h1>Not found</h1>", "404 Not Found"
            )
        return self.download(
            f"{m['meeting_id']}.csv",
            self._committee_csv_rows(conn, [m], self.today_fn().isoformat()),
        )
