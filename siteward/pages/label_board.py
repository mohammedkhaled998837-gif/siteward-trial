"""Container label board: present chemicals by work area.

A view over the chemicals register, grouped by site and work area
as entered, checking the workplace-label information the register
holds: each container of hazardous chemicals in the workplace is
labeled, tagged, or marked with either the shipped-label elements
(29 CFR 1910.1200(f)(6)(i), (f)(1)(i)-(v)) or the product
identifier and words, pictures, symbols, or a combination thereof
giving at least general information regarding the hazards
((f)(6)(ii)). The register holds the product identifier and the
hazard wording as entered, so per work area the board counts
present chemicals, hazard wording entered, and hazard wording
missing named, with the entered share in Decimal (undefined when
nothing is present). The board reads entered wording only; it
cannot see the physical container, so it never claims a container
is labeled — the manager walks the area and checks the containers,
and correcting the wording on the chemicals screen moves the
board. Removed chemicals are counted apart and enter no work area
or share.
"""

import csv
import io

from ..importing_common import identity_key
from .boards_common import share as _share
from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell


class _Area:
    def __init__(self, site: str, area: str) -> None:
        self.site = site
        self.area = area
        self.rows: list[Row] = []
        self.missing: list[str] = []

    @property
    def entered(self) -> int:
        return len(self.rows) - len(self.missing)

    def add(self, row: Row) -> None:
        self.rows.append(row)
        if not str(row["hazard_wording"] or "").strip():
            self.missing.append(str(row["product_identifier"]))


class LabelBoardMixin(PageMixin):
    def _areas(self, conn: Connection) -> tuple[list[_Area], int, int]:
        rows = conn.execute(
            "SELECT c.*, s.name AS site_name FROM chemicals c"
            " JOIN sites s ON s.id=c.site_id"
            " ORDER BY s.name, c.work_area, c.product_identifier"
        ).fetchall()
        areas: dict[tuple[str, str], _Area] = {}
        present = 0
        removed = 0
        for row in rows:
            if row["status"] != "present":
                removed += 1
                continue
            present += 1
            site, area = str(row["site_name"]), str(row["work_area"])
            key = (identity_key(site), identity_key(area))
            areas.setdefault(key, _Area(site, area)).add(row)
        return list(areas.values()), present, removed

    def label_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        areas, present, removed = self._areas(conn)
        entered = sum(a.entered for a in areas)
        missing = present - entered
        body = (
            "<h1>Container label board</h1>"
            "<p>Present chemicals grouped by site and work area as "
            "entered, checking the workplace-label information the "
            "register holds: each container in the workplace is "
            "labeled, tagged, or marked with the product identifier "
            "and words, pictures, or symbols giving at least general "
            "hazard information (29 CFR 1910.1200(f)(6)(ii)), or the "
            "shipped-label elements ((f)(6)(i)). A present chemical "
            "with no hazard wording entered is named as a gap. The "
            "board reads entered wording only; it cannot see the "
            "physical container, so walk the area and check the "
            "containers themselves. Correct the wording, remove, or "
            "restore on the "
            "<a href='/chemicals'>chemicals screen</a>.</p>"
            f"<div class='card'><b>Present: {present}</b>"
            f" · hazard wording entered: {entered}"
            f" · hazard wording missing: {missing}"
            f" · entered share: {_share(entered, present)}"
            f" · work areas: {len(areas)}"
            f" · removed: {removed}</div>"
            "<p><a href='/label-board.csv'>Download board CSV</a></p>"
        )
        for area in areas:
            body += (
                f"<h2>{esc(area.site)} — {esc(area.area)} "
                f"({len(area.rows)} present, "
                f"hazard wording entered: {area.entered}, "
                f"hazard wording missing: {len(area.missing)}, "
                f"entered share: {_share(area.entered, len(area.rows))})</h2>"
                "<table><tr><th>Product</th><th>Manufacturer</th>"
                "<th>Hazard wording</th></tr>"
            )
            for row in area.rows:
                wording = str(row["hazard_wording"] or "").strip()
                body += (
                    f"<tr><td>{esc(row['product_identifier'])}</td>"
                    f"<td>{esc(row['manufacturer'] or 'not entered')}</td>"
                    f"<td>{esc(wording or 'hazard wording missing')}</td></tr>"
                )
            body += "</table>"
        body += (
            f"<h2>Removed ({removed})</h2>"
            "<p>Removed chemicals are counted here only; they enter "
            "no work area and no share. Restore one from the "
            "chemicals screen to bring it back.</p>"
        )
        return self.html("Container label board", body)

    def label_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        areas, _present, _removed = self._areas(conn)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "site",
                "work_area",
                "present",
                "hazard_wording_entered",
                "hazard_wording_missing",
                "hazard_wording_missing_products",
                "entered_share",
            ]
        )
        for area in areas:
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        area.site,
                        area.area,
                        len(area.rows),
                        area.entered,
                        len(area.missing),
                        "; ".join(area.missing),
                        _share(area.entered, len(area.rows)),
                    )
                ]
            )
        return self.download("label-board.csv", out.getvalue())
