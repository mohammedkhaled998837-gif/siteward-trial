"""Equipment board: live items per site at an entered date.

A view over the equipment inspection register, not a second
register. Personal fall arrest systems are inspected before
each use and defective components removed from service (29 CFR
1926.502(d)(21)); ladders are inspected periodically
(1926.1053(b)(15)) and equipment frequently and regularly
(1926.20(b)(2)) without either rule naming a number of days,
so the basis and interval entered per item are the site
program's own
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.502).
The board is read at a date the manager enters; nothing is
assumed or preselected. Per site it counts live items cleared,
overdue, due before next use, out of service after a failed
inspection, and never inspected at the entered date (state
from the same equipment_state the register uses, on the last
standing inspection on or before that date), the cleared share
in Decimal (undefined when the site has no live item), items
still assigned out then and recalls assigned but no longer
cleared, and the oldest overdue item by name. Retired items
are counted apart, and inspections after the entered date
enter no count. Recording an inspection, assigning, returning,
correcting, retiring, or restoring an item on the equipment
screens moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from ..importing_common import identity_key
from .common import Connection, Fields, Files, PageMixin, Response, esc
from .drills_actions import csv_cell
from .equipment import equipment_state
from .grouped_board_common import (
    EQUIPMENT_NO_DATE_PROMPT,
    EquipmentGroup,
    board_asof_form,
    date_board_inputs,
    equipment_board_intro,
    equipment_inspections_and_assigned,
)
from .grouped_board_common import share_percent as _share


class _Site(EquipmentGroup):
    pass


class EquipmentBoardMixin(PageMixin):
    def _equipment_board_sites(
        self, conn: Connection, asof: date | None
    ) -> list[_Site]:
        sites: dict[str, _Site] = {}
        for row in conn.execute("SELECT name FROM sites ORDER BY name, id"):
            sites.setdefault(identity_key(str(row["name"])), _Site(str(row["name"])))
        inspections, assigned = equipment_inspections_and_assigned(conn, asof)
        rows = conn.execute(
            "SELECT * FROM equipment_items ORDER BY site, item_id, id"
        ).fetchall()
        for row in rows:
            name = str(row["site"])
            site = sites.setdefault(identity_key(name), _Site(name))
            if row["retired_reason"]:
                site.retired += 1
                continue
            site.live += 1
            if asof is None:
                continue
            item_inspections = inspections.get(int(row["id"]), [])
            latest = item_inspections[-1] if item_inspections else None
            label, next_due, cleared = equipment_state(row, latest, asof)
            site.record_state(
                str(row["item_id"]),
                label,
                next_due,
                cleared,
                assigned=int(row["id"]) in assigned,
            )
        return sorted(sites.values(), key=lambda s: s.name)

    def _equipment_board_asof(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return date_board_inputs(
            self,
            q,
            csv_export=csv_export,
            href="/equipment-board",
            title="Equipment board",
        )

    def equipment_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._equipment_board_asof(q, csv_export=False)
        if bad is not None:
            return bad
        sites = self._equipment_board_sites(conn, asof)
        live = sum(s.live for s in sites)
        retired = sum(s.retired for s in sites)
        form = board_asof_form(q, "asof", "YYYY-MM-DD")
        intro = equipment_board_intro("Equipment board", "site")
        if asof is None:
            body = (
                intro
                + EQUIPMENT_NO_DATE_PROMPT
                + f"<div class='card'><b>sites: {len(sites)}</b>"
                f" · live: {live}"
                f" · retired: {retired}</div>"
                + form
                + self._equipment_board_table(sites, None)
            )
            return self.html("Equipment board", body)
        cleared = sum(s.cleared for s in sites)
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · live: {live}"
            f" · cleared: {cleared}"
            f" · cleared share: {_share(cleared, live)}"
            f" · overdue: {sum(s.overdue for s in sites)}"
            f" · due before use: {sum(s.due_before_use for s in sites)}"
            f" · out of service: {sum(s.out_of_service for s in sites)}"
            f" · never inspected: {sum(s.never for s in sites)}"
            f" · assigned: {sum(s.assigned for s in sites)}"
            f" · recall: {sum(s.recall for s in sites)}"
            f" · retired: {retired}</div>"
            + form
            + f"<p><a href='/equipment-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._equipment_board_table(sites, asof)
        )
        return self.html("Equipment board", body)

    def _equipment_board_table(self, sites: list[_Site], asof: date | None) -> str:
        rows = ""
        for site in sites:
            counts, share = site.counts_at(asof)
            rows += (
                f"<tr><td>{esc(site.name)}</td>"
                f"<td>{esc(site.state_at(asof))}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{esc(site.oldest_item)}</td>"
                f"<td>{esc(site.oldest_overdue)}</td>"
                f"<td>{esc(site.next_due)}</td>"
                f"<td>{site.retired} retired</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>State</th>"
            "<th>Live items</th><th>Cleared share</th>"
            "<th>Oldest overdue item</th><th>Oldest overdue due</th>"
            "<th>Next due</th><th>Closed</th></tr>" + rows + "</table>"
        )

    def equipment_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._equipment_board_asof(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        sites = self._equipment_board_sites(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "site",
                "live",
                "cleared",
                "overdue",
                "cleared_share",
                "due_before_use",
                "out_of_service",
                "never_inspected",
                "assigned",
                "recall",
                "oldest_overdue_item",
                "oldest_overdue_due",
                "next_due",
                "retired",
            ]
        )
        for site in sites:
            values: list[object] = [
                asof.isoformat(),
                site.name,
                site.live,
                site.cleared,
                site.overdue,
                site.share,
                site.due_before_use,
                site.out_of_service,
                site.never,
                site.assigned,
                site.recall,
                site.oldest_item,
                site.oldest_overdue,
                site.next_due,
                site.retired,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("equipment-board.csv", out.getvalue())
