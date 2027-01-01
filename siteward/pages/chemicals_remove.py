"""Chemical remove/correct actions, split from chemicals.py
by job; ChemicalsMixin inherits this, combined class unchanged.
"""

from decimal import Decimal, InvalidOperation

from .chemicals_common import (
    expiry_error,
    key,
    quantity_error,
    revision_error,
    valid_date,
)
from .common import Connection, Fields, Files, PageMixin, Response, esc


class ChemicalsRemoveMixin(PageMixin):
    def chemical_remove(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        chemical_id: str,
        action: str,
    ) -> Response:
        row = conn.execute(
            "SELECT * FROM chemicals WHERE id=?", (int(chemical_id),)
        ).fetchone()
        if row is None or method != "POST":
            return self.html("Not found", "<h1>Not found</h1>", "404 Not Found")
        site = conn.execute(
            "SELECT * FROM sites WHERE id=?", (row["site_id"],)
        ).fetchone()
        if action == "restore":
            life = self.lifecycle_error(
                site, self.today_fn().isoformat(), "chemical restore"
            )
            if life:
                return self.html(
                    "Chemicals",
                    f"<h1>Chemicals</h1><div class='err'>{esc(life)} "
                    "Nothing changed.</div>",
                    "400 Bad Request",
                )
            if row["status"] != "removed":
                return self.html(
                    "Chemicals",
                    "<h1>Chemicals</h1><div class='err'>"
                    f"{esc(row['product_identifier'])} is not removed; "
                    "nothing changed.</div>",
                    "400 Bad Request",
                )
            try:
                stored_zero = Decimal(str(row["quantity"])) == 0
            except InvalidOperation:
                stored_zero = False
            zero = (
                quantity_error(str(row["quantity"]), str(row["unit"] or ""))
                if stored_zero
                else None
            )
            if zero:
                return self.html(
                    "Chemicals",
                    "<h1>Chemicals</h1><div class='err'>"
                    f"{esc(zero)}; correct the quantity to what is "
                    "actually back on site first, then restore. "
                    "Nothing changed.</div>",
                    "400 Bad Request",
                )
            clash = [
                r[0]
                for r in conn.execute(
                    "SELECT product_identifier FROM chemicals"
                    " WHERE site_id=? AND status='present' AND id<>?",
                    (row["site_id"], row["id"]),
                )
                if key(r[0]) == key(row["product_identifier"])
            ]
            if clash:
                return self.html(
                    "Chemicals",
                    "<h1>Chemicals</h1><div class='err'>"
                    f"{esc(clash[0])} is already present at this site; "
                    "restore refused, nothing changed.</div>",
                    "400 Bad Request",
                )
            # Keep the removal named after restore: clearing the
            # removed fields must not erase when and why it left.
            removal = f"removed {row['removed_date']}: {row['removed_reason']}"
            history = (
                f"restored {self.today_fn().isoformat()}"
                if removal in (row["correction_note"] or "")
                else f"{removal}; restored {self.today_fn().isoformat()}"
            )
            note = (
                f"{row['correction_note']} | {history}"
                if row["correction_note"]
                else history
            )
            conn.execute(
                "UPDATE chemicals SET status='present', removed_date='',"
                " removed_reason='', correction_note=? WHERE id=?",
                (note, row["id"]),
            )
            event, detail = "restored", row["product_identifier"]
        else:
            removed_date = (f.get("removed_date") or "").strip()
            reason = (f.get("reason") or "").strip()
            errors = []
            if row["status"] != "present":
                errors.append("this chemical is not present; nothing changed")
            if not valid_date(removed_date):
                errors.append("removed date must be YYYY-MM-DD")
            future = self.future_event_date_error(removed_date, "removed date")
            if future:
                errors.append(future)
            life = self.lifecycle_error(site, removed_date, "chemical removal")
            if life:
                errors.append(life)
            if not reason:
                errors.append("write why it left the site")
            if errors:
                return self.html(
                    "Chemicals",
                    "<h1>Chemicals</h1><div class='err'><ul>"
                    + "".join(f"<li>{esc(e)}</li>" for e in errors)
                    + "</ul></div><p><a href='/chemicals'>Back</a></p>",
                    "400 Bad Request",
                )
            history = f"removed {removed_date}: {reason}"
            note = (
                f"{row['correction_note']} | {history}"
                if row["correction_note"]
                else history
            )
            conn.execute(
                "UPDATE chemicals SET status='removed', removed_date=?,"
                " removed_reason=?, correction_note=? WHERE id=?",
                (removed_date, reason, note, row["id"]),
            )
            event, detail = "removed", f"{removed_date}: {reason}"
        conn.execute(
            "INSERT INTO audit_log (entity, entity_id, event, detail, event_date)"
            " VALUES ('chemical', ?, ?, ?, ?)",
            (str(row["id"]), event, detail, self.today_fn().isoformat()),
        )
        conn.commit()
        return self.redirect("/chemicals")

    def chemical_correct(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        chemical_id: str,
    ) -> Response:
        row = conn.execute(
            "SELECT * FROM chemicals WHERE id=?", (int(chemical_id),)
        ).fetchone()
        if row is None or method != "POST":
            return self.html("Not found", "<h1>Not found</h1>", "404 Not Found")
        fields = (
            "product_identifier",
            "manufacturer",
            "hazard_wording",
            "work_area",
            "quantity",
            "unit",
            "sds_revision_date",
            "sds_accessible_at",
            "container_expiry_date",
        )
        values = {name: (f.get(name) or "").strip() for name in fields}
        if "sds_revision_date" not in f:
            values["sds_revision_date"] = row["sds_revision_date"] or ""
        reason = (f.get("reason") or "").strip()
        errors: list[str] = []
        if not values["product_identifier"]:
            errors.append("product identifier is empty; copy it from the SDS")
        if not values["work_area"]:
            errors.append("work area / storage place is empty")
        qerr = quantity_error(
            values["quantity"], values["unit"], present=row["status"] == "present"
        )
        if qerr:
            errors.append(qerr)
        xerr = expiry_error(values["container_expiry_date"])
        if xerr:
            errors.append(xerr)
        rerr = revision_error(values["sds_revision_date"], self.today_fn())
        if rerr:
            errors.append(rerr)
        if not reason:
            errors.append("write why this correction is being made")
        # The duplicate-present rule binds present rows only: a
        # removed batch corrected beside a present batch of the
        # same product stays removed, so it is not registered
        # twice and its history can still be put straight.
        if values["product_identifier"] and row["status"] == "present":
            for other in conn.execute(
                "SELECT product_identifier FROM chemicals"
                " WHERE site_id=? AND status='present' AND id<>?",
                (row["site_id"], row["id"]),
            ):
                if key(other[0]) == key(values["product_identifier"]):
                    errors.append(
                        f"{other[0]} is already present at this site; "
                        "the same product identifier is not registered twice"
                    )
        changed = []
        for name in fields:
            old = row[name] or ""
            if name == "quantity":
                try:
                    if Decimal(str(old)) == Decimal(values[name]):
                        continue
                except InvalidOperation:
                    pass
            if old != values[name]:
                changed.append(f"{name}: {old} -> {values[name]}")
        if not changed:
            errors.append(
                f"{row['product_identifier']} already stands with these "
                "values; a correction that changes nothing is not recorded"
            )
        if errors:
            return self.html(
                "Chemicals",
                "<h1>Chemicals</h1><div class='err'><p>Nothing was saved:</p>"
                "<ul>"
                + "".join(f"<li>{esc(e)}</li>" for e in errors)
                + "</ul></div><p><a href='/chemicals'>Back</a></p>",
                "400 Bad Request",
            )
        note = "; ".join(changed) + f" — {reason}"
        conn.execute(
            "UPDATE chemicals SET product_identifier=?, manufacturer=?,"
            " hazard_wording=?, work_area=?, quantity=?, unit=?,"
            " sds_revision_date=?, sds_accessible_at=?,"
            " container_expiry_date=?, correction_note=? WHERE id=?",
            (
                *(values[name] for name in fields),
                (row["correction_note"] + " | " if row["correction_note"] else "")
                + note,
                row["id"],
            ),
        )
        conn.execute(
            "INSERT INTO audit_log (entity, entity_id, event, detail, event_date)"
            " VALUES ('chemical', ?, 'corrected', ?, ?)",
            (
                str(row["id"]),
                note,
                self.today_fn().isoformat(),
            ),
        )
        conn.commit()
        return self.redirect("/chemicals")
