"""Ladder inspection correction, void and restore actions.

Split from ladders.py by job (direction-2340);
LaddersMixin inherits this. Move only."""

from datetime import date

from .. import store
from ..importing_common import identity_key
from .common import Connection, Fields, Files, PageMixin, Response, Row
from .equipment_common import (
    LADDER_FAIL_NOTES_ERROR,
    equipment_site,
    ladder_blank_fail_error,
    void_reveals_blank_ladder_fail_error,
)
from .inspection_shared import (
    apply_inspection_correction,
    corrected_inspection_values,
    duplicate_inspection_errors,
)


def _ladder_site(conn: Connection, site_name: str) -> Row | None:
    """The named site, respellings of its name counting as it."""
    key = identity_key(site_name)
    rows: list[Row] = conn.execute("SELECT * FROM sites").fetchall()
    for row in rows:
        if identity_key(str(row["name"])) == key:
            return row
    return None


class LaddersInspectionMixin(PageMixin):
    # LaddersMixin provides this.
    def _ladder_refuse(self, errors: list[str]) -> Response:
        raise NotImplementedError

    def ladder_inspection_correct_inspector(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        row: Row | None = conn.execute(
            "SELECT i.*, e.item_id AS item_code, e.kind AS item_kind, "
            "e.site AS item_site "
            "FROM equipment_inspections i "
            "JOIN equipment_items e ON e.id=i.item_id WHERE i.id=?",
            (int(pk),),
        ).fetchone()
        inspector = f.get("inspector", "").strip()
        reason = f.get("reason", "").strip()
        errors: list[str] = []
        if row is None:
            errors.append("Inspection not found.")
        elif str(row["item_kind"]).strip().lower() != "ladder":
            errors.append(
                f"{row['item_code']} is not a ladder; correct its "
                "inspections on the Equipment page, nothing changed here."
            )
        when, result, notes, value_errors = corrected_inspection_values(
            f, row, self.today_fn(), LADDER_FAIL_NOTES_ERROR
        )
        errors += value_errors
        same_inspector = row is not None and identity_key(inspector) == identity_key(
            str(row["inspector"])
        )
        same_date = (
            row is not None
            and when is not None
            and when.isoformat() == str(row["inspection_date"])
        )
        same_result = row is not None and result == str(row["result"])
        same_notes = row is not None and identity_key(notes) == identity_key(
            str(row["notes"] or "")
        )
        if not inspector:
            errors.append("inspector is required — the competent person.")
        elif len(inspector) > 200:
            errors.append(
                f"inspector is too long: {len(inspector)} characters; limit 200."
            )
        elif same_inspector and same_date and same_result and same_notes:
            assert row is not None
            errors.append(
                f"inspector is already {str(row['inspector']).strip()} "
                f"on {row['inspection_date']}; nothing changed."
            )
        elif row is not None and not row["void_reason"] and inspector and when:
            item = conn.execute(
                "SELECT * FROM equipment_items WHERE id=?", (row["item_id"],)
            ).fetchone()
            if item is not None:
                problem = self.lifecycle_error(
                    equipment_site(conn, str(row["item_site"])),
                    when.isoformat(),
                    "ladder inspection",
                )
                if problem:
                    errors.append(problem)
                errors += duplicate_inspection_errors(
                    conn, item, when, inspector, result, notes, row["id"]
                )
        if not reason:
            errors.append("A written reason is required; nothing changed.")
        if errors:
            return self._ladder_refuse(errors)
        assert row is not None and when is not None
        same = (same_inspector, same_date, same_result, same_notes)
        apply_inspection_correction(
            conn, row, inspector, when, result, notes, reason, same, None
        )
        return self.redirect("/ladders")

    def ladder_inspection_void(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        return self._ladder_inspection_void_restore(conn, f, pk, void=True)

    def ladder_inspection_restore(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        return self._ladder_inspection_void_restore(conn, f, pk, void=False)

    def _ladder_inspection_void_restore(
        self, conn: Connection, f: Fields, pk: str, void: bool
    ) -> Response:
        row: Row | None = conn.execute(
            "SELECT i.*, e.item_id AS item_code, e.kind AS item_kind, "
            "e.site AS item_site, e.retired_reason AS item_retired_reason "
            "FROM equipment_inspections i "
            "JOIN equipment_items e ON e.id=i.item_id WHERE i.id=?",
            (int(pk),),
        ).fetchone()
        reason = f.get("reason", "").strip()
        errors: list[str] = []
        if row is None:
            errors.append("Inspection not found.")
        elif str(row["item_kind"]).strip().lower() != "ladder":
            errors.append(
                f"{row['item_code']} is not a ladder; change its "
                "inspections on the Equipment page, nothing changed here."
            )
        elif void and row["void_reason"]:
            errors.append(f"That inspection is already void: {row['void_reason']}.")
        elif void:
            problem = void_reveals_blank_ladder_fail_error(
                conn, row["item_id"], row["item_code"], row["item_kind"], row["id"]
            )
            if problem:
                errors.append(problem)
        elif not void and not row["void_reason"]:
            errors.append("That inspection is not void; nothing changed.")
        elif not void and row["item_retired_reason"]:
            # A live inspection must not stand on a retired ladder:
            # recording one there is refused, so restoring one is
            # too, until the ladder itself is restored, as on the
            # Equipment page for the same records.
            errors.append(
                f"{row['item_code']} is retired "
                f"({row['item_retired_reason']}); restore it before "
                "restoring an inspection on it, so no live inspection "
                "stands on a retired ladder. Nothing was saved."
            )
        elif not void:
            blank_fail = ladder_blank_fail_error(
                row["item_kind"], row["result"], row["notes"]
            )
            if blank_fail:
                errors.append(blank_fail)
            problem = self.lifecycle_error(
                _ladder_site(conn, str(row["item_site"])),
                str(row["inspection_date"]),
                "ladder inspection",
            )
            if problem:
                errors.append(problem)
            item = conn.execute(
                "SELECT * FROM equipment_items WHERE id=?", (row["item_id"],)
            ).fetchone()
            if item is not None:
                # The identical inspection re-recorded while this one
                # was void already stands; restoring beside it would
                # count one check twice, as recording it again would.
                errors += duplicate_inspection_errors(
                    conn,
                    item,
                    date.fromisoformat(str(row["inspection_date"])),
                    str(row["inspector"]),
                    str(row["result"]),
                    str(row["notes"] or ""),
                    row["id"],
                )
        if not reason:
            errors.append("A written reason is required; the record stays visible.")
        if errors:
            return self._ladder_refuse(errors)
        assert row is not None
        conn.execute(
            "UPDATE equipment_inspections SET void_reason=? WHERE id=?",
            (reason if void else "", row["id"]),
        )
        store.audit(
            conn,
            "equipment",
            row["item_code"],
            "inspection voided" if void else "inspection restored",
            reason if void else f"void was: {row['void_reason']} — {reason}",
            on=self.today_fn(),
        )
        return self.redirect("/ladders")
