"""SDS access board: present chemicals by SDS access point.

A view over the chemicals register, grouped by site and the SDS
access point as entered: the employer has an SDS in the workplace
for each hazardous chemical used (29 CFR 1910.1200(g)(1)), readily
accessible to employees in their work areas during each work shift
((g)(8)). Per access point the board counts present chemicals, SDS
on file, and SDS missing named, with the on-file share in Decimal
(undefined when nothing is present) and the oldest entered SDS
revision among on-file chemicals. No SDS expiry or review interval
is claimed: (g)(1)/(g)(8) set none here, so the program invents
none. A present chemical with no access point entered is named as
a gap, never counted as accessible. Removed chemicals are counted
apart and enter no access point or share. Attaching an SDS,
correcting, removing, or restoring on the chemicals screen moves
the board.
"""

import csv
import io

from ..importing_common import identity_key
from .boards_common import share as _share
from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell


class _Point:
    def __init__(self, site: str, access: str) -> None:
        self.site = site
        self.access = access
        self.rows: list[Row] = []
        self.missing: list[str] = []
        self.revisions: list[str] = []

    @property
    def on_file(self) -> int:
        return len(self.rows) - len(self.missing)

    def add(self, row: Row) -> None:
        self.rows.append(row)
        if row["sds_data"] is None:
            self.missing.append(str(row["product_identifier"]))
        elif str(row["sds_revision_date"] or "").strip():
            self.revisions.append(str(row["sds_revision_date"]).strip())


class SdsBoardMixin(PageMixin):
    def _points(self, conn: Connection) -> tuple[list[_Point], int, int]:
        rows = conn.execute(
            "SELECT c.*, s.name AS site_name FROM chemicals c"
            " JOIN sites s ON s.id=c.site_id"
            " ORDER BY s.name, c.sds_accessible_at, c.product_identifier"
        ).fetchall()
        points: dict[tuple[int, str], _Point] = {}
        present = 0
        removed = 0
        for row in rows:
            if row["status"] != "present":
                removed += 1
                continue
            present += 1
            access = str(row["sds_accessible_at"] or "").strip()
            key = (int(row["site_id"]), identity_key(access))
            point = points.get(key)
            if point is None:
                point = _Point(str(row["site_name"]), access)
                points[key] = point
            point.add(row)
        return list(points.values()), present, removed

    def sds_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        points, present, removed = self._points(conn)
        on_file = sum(p.on_file for p in points)
        missing = present - on_file
        entered = [p for p in points if p.access]
        not_entered = sum(len(p.rows) for p in points if not p.access)
        body = (
            "<h1>SDS access board</h1>"
            "<p>Present chemicals grouped by site and the SDS access "
            "point as entered — an SDS in the workplace for each "
            "hazardous chemical used (29 CFR 1910.1200(g)(1)), "
            "readily accessible in work areas during each shift "
            "((g)(8)). A present chemical with no SDS file is named "
            "SDS missing, and one with no access point entered is "
            "named as a gap, never counted as accessible. No SDS "
            "expiry or review interval is claimed, because "
            "(g)(1)/(g)(8) set none here. Attach an SDS, correct, "
            "remove, or restore on the "
            "<a href='/chemicals'>chemicals screen</a>.</p>"
            f"<div class='card'><b>Present: {present}</b>"
            f" · SDS on file: {on_file}"
            f" · SDS missing: {missing}"
            f" · on-file share: {_share(on_file, present)}"
            f" · access points entered: {len(entered)}"
            f" · access point not entered: {not_entered}"
            f" · removed: {removed}</div>"
            "<p><a href='/sds-board.csv'>Download board CSV</a></p>"
        )
        for point in points:
            label = point.access or "access point not entered"
            oldest = (
                f"oldest entered SDS revision: {min(point.revisions)}"
                if point.revisions
                else "no SDS revision date entered"
            )
            body += (
                f"<h2>{esc(point.site)} — {esc(label)} "
                f"({len(point.rows)} present, "
                f"SDS on file: {point.on_file}, "
                f"SDS missing: {len(point.missing)}, "
                f"on-file share: {_share(point.on_file, len(point.rows))})</h2>"
                f"<p>{esc(oldest)}</p>"
                "<table><tr><th>Product</th><th>Work area</th>"
                "<th>SDS</th><th>SDS revision</th></tr>"
            )
            for row in point.rows:
                sds = "on file" if row["sds_data"] is not None else "SDS missing"
                body += (
                    f"<tr><td>{esc(row['product_identifier'])}</td>"
                    f"<td>{esc(row['work_area'])}</td>"
                    f"<td>{sds}</td>"
                    f"<td>{esc(row['sds_revision_date'] or 'not entered')}</td></tr>"
                )
            body += "</table>"
        body += (
            f"<h2>Removed ({removed})</h2>"
            "<p>Removed chemicals are counted here only; they enter "
            "no access point and no share. Restore one from the "
            "chemicals screen to bring it back.</p>"
        )
        return self.html("SDS access board", body)

    def sds_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        points, _present, _removed = self._points(conn)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "site",
                "sds_access_point",
                "present",
                "sds_on_file",
                "sds_missing",
                "sds_missing_products",
                "on_file_share",
                "oldest_entered_sds_revision",
            ]
        )
        for point in points:
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        point.site,
                        point.access or "access point not entered",
                        len(point.rows),
                        point.on_file,
                        len(point.missing),
                        "; ".join(point.missing),
                        _share(point.on_file, len(point.rows)),
                        min(point.revisions) if point.revisions else "",
                    )
                ]
            )
        return self.download("sds-board.csv", out.getvalue())
