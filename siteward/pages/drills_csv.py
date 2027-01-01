"""Emergency drill CSV export: muster roll and drill register
downloads, plus the cell/figure helpers the export shares with
the drill pages.  Split from drills_actions.py by job;
DrillsActionsMixin inherits this and re-exports the helpers.
"""

import csv
import io
from datetime import date, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

from .common import Connection, Fields, Files, PageMixin, Response, Row, median_value


def csv_cell(value: object) -> str:
    text = "" if value is None else str(value)
    if text[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def next_due(drill: Row) -> str:
    start = date.fromisoformat(drill["drill_date"])
    return (start + timedelta(days=int(drill["cadence_days"]))).isoformat()


def missing(drill: Row) -> int:
    return int(drill["expected_headcount"]) - int(drill["accounted_headcount"])


def median_evacuation_seconds(seconds: list[int]) -> Decimal | None:
    """Median measured evacuation time of the live drills.

    The middle measured time, or the mean of the two middle
    times for an even count (NIST/SEMATECH e-Handbook of
    Statistical Methods, section 1.3.5.1,
    https://www.itl.nist.gov/div898/handbook/eda/section3/eda351.htm),
    so one slow drill does not move the typical time the way a
    mean would. Withdrawn drills are outside it. No live drill
    is undefined, never 0, and 1926.35 sets no evacuation-time
    target to set against it.
    """
    return median_value(seconds)


def median_evacuation_text(value: Decimal | None) -> str:
    if value is None:
        return ""
    return format(value.normalize(), "f")


class DrillsCsvMixin(PageMixin):
    if TYPE_CHECKING:
        # Provided by DrillsActionsMixin in the combined class.
        def _drill(self, conn: Connection, pk: str) -> Row | None: ...

        def _finding_rows(self, conn: Connection, drill_pk: object) -> list[Row]: ...

        @staticmethod
        def _finding_overdue(finding: Row, today: str) -> bool: ...

        def _muster_rows(self, conn: Connection, drill_pk: object) -> list[Row]: ...

    def drill_muster_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files, pk: str
    ) -> Response:
        d = self._drill(conn, pk)
        if d is None:
            return self.html("Emergency drill", "<h1>Not found</h1>", "404 Not Found")
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "drill_id",
                "person_name",
                "muster_point",
                "status",
                "counted_by",
                "counted_at",
                "entry_status",
                "history",
            ]
        )
        for e in self._muster_rows(conn, d["id"]):
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        d["drill_id"],
                        e["person_name"],
                        e["muster_point"],
                        e["status"],
                        e["counted_by"],
                        e["counted_at"],
                        "withdrawn" if e["withdrawn"] else "standing",
                        e["history"],
                    )
                ]
            )
        return self.download(f"{d['drill_id']}-muster.csv", out.getvalue())

    # -- export -----------------------------------------------------------
    def _drill_csv_rows(self, conn: Connection, drills: list[Row], today: str) -> str:
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "drill_id",
                "site",
                "drill_date",
                "kind",
                "conducted_by",
                "scenario",
                "assembly_point",
                "evacuation_seconds",
                "expected_headcount",
                "accounted_headcount",
                "missing",
                "cadence_days",
                "next_drill_due",
                "status",
                "finding",
                "finding_owner",
                "finding_due",
                "overdue",
                "action_title",
                "action_status",
                "median_evacuation_seconds",
                "correction_note",
            ]
        )
        # The median is over every live drill in the register,
        # so the list screen, the register CSV and a one-drill
        # CSV all carry the same figure; withdrawn drills and
        # their rows never enter it, and with no live drill the
        # cell is blank, never 0.
        median_text = median_evacuation_text(
            median_evacuation_seconds(
                [
                    int(r["evacuation_seconds"])
                    for r in conn.execute(
                        "SELECT evacuation_seconds FROM emergency_drills "
                        "WHERE withdrawn=0"
                    )
                ]
            )
        )
        for d in drills:
            base = [
                d["drill_id"],
                d["site_name"],
                d["drill_date"],
                d["kind"],
                d["conducted_by"],
                d["scenario"],
                d["assembly_point"],
                d["evacuation_seconds"],
                d["expected_headcount"],
                d["accounted_headcount"],
                missing(d),
                d["cadence_days"],
                next_due(d),
                "withdrawn" if d["withdrawn"] else "held",
            ]
            finds = self._finding_rows(conn, d["id"])
            if not finds:
                writer.writerow(
                    [
                        csv_cell(v)
                        for v in base + [""] * 6 + [median_text, d["correction_note"]]
                    ]
                )
            for x in finds:
                writer.writerow(
                    [
                        csv_cell(v)
                        for v in [
                            *base,
                            x["finding"],
                            x["owner"],
                            x["due_date"],
                            "overdue"
                            if self._finding_overdue(x, today) and not d["withdrawn"]
                            else "",
                            x["action_title"] or "",
                            x["action_status"] or "",
                            median_text,
                            d["correction_note"],
                        ]
                    ]
                )
        return out.getvalue()

    def drills_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        drills = conn.execute(
            "SELECT d.*, s.name AS site_name FROM emergency_drills d "
            "JOIN sites s ON s.id=d.site_id ORDER BY d.drill_date, d.id"
        ).fetchall()
        return self.download(
            "emergency-drills.csv",
            self._drill_csv_rows(conn, drills, self.today_fn().isoformat()),
        )

    def drill_one_csv(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        d = self._drill(conn, pk)
        if d is None:
            return self.html("Emergency drill", "<h1>Not found</h1>", "404 Not Found")
        return self.download(
            f"{d['drill_id']}.csv",
            self._drill_csv_rows(conn, [d], self.today_fn().isoformat()),
        )
