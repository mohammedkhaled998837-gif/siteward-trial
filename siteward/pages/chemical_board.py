"""Chemical storage board: present chemicals by storage place.

A view over the chemicals register, grouped by site and the work
area / storage place as entered: the list by work area that the
written hazard communication program must include
(29 CFR 1910.1200(e)(1)(i)), with each present chemical's SDS on
file or named SDS missing ((g)(1), (g)(8)). Quantity totals are
summed with Decimal per entered unit and never across units; a
chemical with no quantity entered claims no total. Removed
chemicals are counted apart and enter no place or total. No
storage limit or threshold is claimed: 1910.1200 sets none for
quantities or storage places, so the program invents none.
Attaching an SDS, correcting, removing, or restoring on the
chemicals screen moves the board.
"""

import csv
import io
from decimal import Decimal

from ..importing_common import identity_key
from .boards_common import decimal_text, exact_decimal_sum
from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell


class _Place:
    def __init__(self, site: str, area: str) -> None:
        self.site = site
        self.area = area
        self.rows: list[Row] = []
        self.missing: list[str] = []
        self.totals: dict[str, Decimal] = {}
        self.unit_names: dict[str, str] = {}
        self.no_quantity = 0

    def add(self, row: Row) -> None:
        self.rows.append(row)
        if row["sds_data"] is None:
            self.missing.append(str(row["product_identifier"]))
        quantity = str(row["quantity"] or "").strip()
        unit = str(row["unit"] or "").strip()
        if quantity and unit:
            # A respelled unit is the same unit: one total, shown
            # under the first spelling recorded.
            name = self.unit_names.setdefault(identity_key(unit), unit)
            self.totals[name] = exact_decimal_sum(
                (self.totals.get(name, Decimal(0)), Decimal(quantity))
            )
        else:
            self.no_quantity += 1


class ChemicalBoardMixin(PageMixin):
    def _places(self, conn: Connection) -> tuple[list[_Place], int, int]:
        rows = conn.execute(
            "SELECT c.*, s.name AS site_name FROM chemicals c"
            " JOIN sites s ON s.id=c.site_id"
            " ORDER BY s.name, c.work_area, c.product_identifier"
        ).fetchall()
        places: dict[tuple[str, str], _Place] = {}
        present = 0
        removed = 0
        for row in rows:
            if row["status"] != "present":
                removed += 1
                continue
            present += 1
            # A respelled site or storage place is the same place:
            # one row, shown under the first spelling recorded.
            site = str(row["site_name"])
            area = str(row["work_area"])
            key = (identity_key(site), identity_key(area))
            places.setdefault(key, _Place(site, area)).add(row)
        return list(places.values()), present, removed

    def chemical_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        places, present, removed = self._places(conn)
        missing = sum(len(p.missing) for p in places)
        body = (
            "<h1>Chemical storage board</h1>"
            "<p>Present chemicals grouped by site and storage place "
            "as entered — the chemical list by work area "
            "(29 CFR 1910.1200(e)(1)(i)). A present chemical with "
            "no SDS file is named SDS missing, never shown as "
            "covered ((g)(1), (g)(8)). Quantity totals are per "
            "entered unit and never added across units; no storage "
            "limit is claimed, because 1910.1200 sets none for "
            "quantities or storage places. In the CSV, counts "
            "appear on the first CSV row per storage place only; "
            "later unit rows leave them blank, so the count "
            "columns sum to the totals above. Attach an SDS, correct, "
            "remove, or restore on the "
            "<a href='/chemicals'>chemicals screen</a>.</p>"
            f"<div class='card'><b>Present: {present}</b>"
            f" · SDS missing: {missing}"
            f" · removed: {removed}"
            f" · storage places: {len(places)}</div>"
            "<p><a href='/chemical-board.csv'>Download board CSV</a></p>"
        )
        for place in places:
            totals = ", ".join(
                f"{decimal_text(total)} {esc(unit)}"
                for unit, total in sorted(place.totals.items())
            )
            if place.no_quantity:
                totals = (
                    f"{totals}; " if totals else ""
                ) + f"{place.no_quantity} with no quantity entered"
            body += (
                f"<h2>{esc(place.site)} — {esc(place.area)} "
                f"({len(place.rows)} present, "
                f"SDS missing: {len(place.missing)})</h2>"
                f"<p>Quantity totals: {totals or 'none entered'}</p>"
                "<table><tr><th>Product</th><th>Quantity</th>"
                "<th>SDS</th></tr>"
            )
            for row in place.rows:
                qty = (
                    f"{esc(row['quantity'])} {esc(row['unit'])}"
                    if str(row["quantity"] or "").strip()
                    else "not entered"
                )
                sds = "on file" if row["sds_data"] is not None else "SDS missing"
                body += (
                    f"<tr><td>{esc(row['product_identifier'])}</td>"
                    f"<td>{qty}</td><td>{sds}</td></tr>"
                )
            body += "</table>"
        body += (
            f"<h2>Removed ({removed})</h2>"
            "<p>Removed chemicals are counted here only; they enter "
            "no storage place and no quantity total. Restore one "
            "from the chemicals screen to bring it back.</p>"
        )
        return self.html("Chemical storage board", body)

    def chemical_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        places, _present, _removed = self._places(conn)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "site",
                "storage_place",
                "present",
                "sds_missing",
                "sds_missing_products",
                "quantity_total",
                "unit",
            ]
        )
        for place in places:
            unit_rows: list[tuple[str, str]] = [
                (decimal_text(total), unit)
                for unit, total in sorted(place.totals.items())
            ]
            if place.no_quantity or not unit_rows:
                unit_rows.append(("", ""))
            for index, (quantity_total, unit) in enumerate(unit_rows):
                # Counts (and the missing names) print on the first
                # row per place only; repeating them on every unit
                # row would make the columns sum past the board
                # totals. Later rows leave them blank.
                first = index == 0
                writer.writerow(
                    [
                        csv_cell(v)
                        for v in (
                            place.site,
                            place.area,
                            len(place.rows) if first else "",
                            len(place.missing) if first else "",
                            "; ".join(place.missing) if first else "",
                            quantity_total,
                            unit,
                        )
                    ]
                )
        return self.download("chemical-board.csv", out.getvalue())
