"""Equipment kind board: live items per kind as recorded.

A view over the equipment inspection register, not a second
register. Personal fall arrest systems are inspected before
each use and defective components removed from service (29 CFR
1926.502(d)(21)); ladders are inspected periodically
(1926.1053(b)(15)) and equipment frequently and regularly
(1926.20(b)(2)) without either rule naming a number of days,
so the basis and interval entered per item are the site
program's own (README, Equipment inspections). The board is
read at a date the manager enters; nothing is assumed or
preselected and no kind quota or share target is assumed.
Per kind as recorded it counts live items cleared, overdue,
due before next use, out of service after a failed
inspection, and never inspected at the entered date (state
from the same equipment_state the register uses, on the last
standing inspection on or before that date), the cleared
share in Decimal (undefined when the kind has no live item),
sites and inspectors touched, items still assigned out then
and recalls assigned but no longer cleared, the latest
standing inspection, and the oldest overdue item by name.
Retired items are counted apart, and inspections after the
entered date enter no count. Recording an inspection,
assigning, returning, correcting, retiring, or restoring an
item on the equipment screens moves the board.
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
from .grouped_board_common import share_percent as _equipment_kind_share


class _Kind(EquipmentGroup):
    def __init__(self, name: str) -> None:
        super().__init__(name)
        self.sites: set[str] = set()
        self.inspectors: set[str] = set()
        self.latest_item = ""
        self.latest_date = ""


class EquipmentKindBoardMixin(PageMixin):
    def _equipment_kind_board_kinds(
        self, conn: Connection, asof: date | None
    ) -> list[_Kind]:
        inspections, assigned = equipment_inspections_and_assigned(conn, asof)
        kinds: dict[str, _Kind] = {}
        rows = conn.execute(
            "SELECT * FROM equipment_items ORDER BY kind, item_id, id"
        ).fetchall()
        for row in rows:
            kind = kinds.setdefault(
                identity_key(str(row["kind"])), _Kind(str(row["kind"]))
            )
            if row["retired_reason"]:
                kind.retired += 1
                continue
            kind.live += 1
            kind.sites.add(identity_key(str(row["site"])))
            if asof is None:
                continue
            item_inspections = inspections.get(int(row["id"]), [])
            for inspection in item_inspections:
                kind.inspectors.add(identity_key(str(inspection["inspector"])))
            latest = item_inspections[-1] if item_inspections else None
            if latest is not None and str(latest["inspection_date"]) >= (
                kind.latest_date
            ):
                kind.latest_date = str(latest["inspection_date"])
                kind.latest_item = str(row["item_id"])
            label, next_due, cleared = equipment_state(row, latest, asof)
            kind.record_state(
                str(row["item_id"]),
                label,
                next_due,
                cleared,
                assigned=int(row["id"]) in assigned,
            )
        return [kinds[name] for name in sorted(kinds)]

    def _equipment_kind_board_asof(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return date_board_inputs(
            self,
            q,
            csv_export=csv_export,
            href="/equipment-kind-board",
            title="Equipment kind board",
        )

    def equipment_kind_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._equipment_kind_board_asof(q, csv_export=False)
        if bad is not None:
            return bad
        kinds = self._equipment_kind_board_kinds(conn, asof)
        live = sum(k.live for k in kinds)
        retired = sum(k.retired for k in kinds)
        form = board_asof_form(q, "asof", "YYYY-MM-DD")
        intro = equipment_board_intro("Equipment kind board", "kind as recorded")
        if asof is None:
            body = (
                intro
                + EQUIPMENT_NO_DATE_PROMPT
                + f"<div class='card'><b>kinds: {len(kinds)}</b>"
                f" · live: {live}"
                f" · cleared share: undefined"
                f" · retired: {retired}</div>"
                + form
                + self._equipment_kind_board_table(kinds, None)
            )
            return self.html("Equipment kind board", body)
        cleared = sum(k.cleared for k in kinds)
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>kinds: {len(kinds)}</b>"
            f" · live: {live}"
            f" · cleared: {cleared}"
            f" · cleared share: {_equipment_kind_share(cleared, live)}"
            f" · overdue: {sum(k.overdue for k in kinds)}"
            f" · due before use: {sum(k.due_before_use for k in kinds)}"
            f" · out of service: {sum(k.out_of_service for k in kinds)}"
            f" · never inspected: {sum(k.never for k in kinds)}"
            f" · assigned: {sum(k.assigned for k in kinds)}"
            f" · recall: {sum(k.recall for k in kinds)}"
            f" · retired: {retired}</div>"
            + form
            + f"<p><a href='/equipment-kind-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._equipment_kind_board_table(kinds, asof)
        )
        return self.html("Equipment kind board", body)

    def _equipment_kind_board_table(self, kinds: list[_Kind], asof: date | None) -> str:
        rows = ""
        for kind in kinds:
            counts, share = kind.counts_at(asof)
            latest = ""
            if kind.latest_item:
                latest = f"{esc(kind.latest_item)} {esc(kind.latest_date)}"
                if asof is not None:
                    days = (asof - date.fromisoformat(kind.latest_date)).days
                    latest += f" {days} days before"
            rows += (
                f"<tr><td>{esc(kind.name)}</td>"
                f"<td>{esc(kind.state_at(asof))}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{len(kind.sites)} sites · "
                f"{len(kind.inspectors)} inspectors</td>"
                f"<td>{latest}</td>"
                f"<td>{esc(kind.oldest_item)}</td>"
                f"<td>{esc(kind.oldest_overdue)}</td>"
                f"<td>{esc(kind.next_due)}</td>"
                f"<td>{kind.retired} retired</td></tr>"
            )
        return (
            "<table><tr><th>Kind</th><th>State</th>"
            "<th>Live items</th><th>Cleared share</th>"
            "<th>Touched</th><th>Latest inspection</th>"
            "<th>Oldest overdue item</th><th>Oldest overdue due</th>"
            "<th>Next due</th><th>Closed</th></tr>" + rows + "</table>"
        )

    def equipment_kind_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._equipment_kind_board_asof(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        kinds = self._equipment_kind_board_kinds(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "kind",
                "live",
                "cleared",
                "overdue",
                "cleared_share",
                "due_before_use",
                "out_of_service",
                "never_inspected",
                "assigned",
                "recall",
                "sites",
                "inspectors",
                "latest_inspection_item",
                "latest_inspection_date",
                "oldest_overdue_item",
                "oldest_overdue_due",
                "next_due",
                "retired",
            ]
        )
        for kind in kinds:
            values: list[object] = [
                asof.isoformat(),
                kind.name,
                kind.live,
                kind.cleared,
                kind.overdue,
                kind.share,
                kind.due_before_use,
                kind.out_of_service,
                kind.never,
                kind.assigned,
                kind.recall,
                len(kind.sites),
                len(kind.inspectors),
                kind.latest_item,
                kind.latest_date,
                kind.oldest_item,
                kind.oldest_overdue,
                kind.next_due,
                kind.retired,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("equipment-kind-board.csv", out.getvalue())
