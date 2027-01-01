"""Safety manager handover form on the settings page."""

from datetime import date

from .. import importing, store
from .common import Connection, Fields, PageMixin, Response
from .control_chars import control_char_error as _control_char


class SettingsHandoverMixin(PageMixin):
    def _settings_handover(self, conn: Connection, f: Fields) -> Response:
        old_manager = store.current_manager(conn)
        # Stored spelling is canonical (NFC, zero-width removed);
        # a case/zero-width/NFD variant is the same person, never
        # a new tenure for the current manager (breaker402).
        new_manager = importing.canonical_id(f.get("new_manager_name", "")).strip()
        effective = f.get("effective_date", "").strip()
        reason = f.get("reason", "").strip()
        reassign = f.get("reassign_open_actions", "")
        errors = []
        if not old_manager:
            errors.append(
                "No current safety manager is recorded; "
                "enter the first manager in Settings "
                "before a handover."
            )
        if not new_manager:
            errors.append("New safety manager name is required.")
        elif len(new_manager) > 300:
            errors.append(
                f"New safety manager name is too long — "
                f"{len(new_manager)} characters; the limit is 300."
            )
        elif control := _control_char(
            # As typed, not canonicalised: VT/FF/NEL are Cc
            # whitespace and canonicalisation would collapse
            # them to a space before the guard saw them.
            "New safety manager name",
            f.get("new_manager_name", ""),
        ):
            errors.append(control)
        if (
            new_manager
            and old_manager
            and importing.identity_key(new_manager)
            == importing.identity_key(old_manager)
        ):
            errors.append("The new manager is the same name as the current manager.")
        if not effective:
            errors.append("Handover effective date is required.")
        elif not self.valid_date(effective):
            errors.append(f"Handover effective date '{effective}' is not a valid date.")
        elif (horizon := store.future_horizon_days(conn)) is not None and (
            date.fromisoformat(effective) - self.today_fn()
        ).days > horizon:
            # Recording switches the current manager at once;
            # only a horizon the user chose in Settings refuses
            # a far handover.
            errors.append(
                f"Handover effective date {effective} is more "
                f"than {horizon} days ahead, the future-date "
                "horizon you chose in Settings; recording a "
                "handover makes the new manager current."
            )
        else:
            tenure = conn.execute(
                "SELECT * FROM manager_tenure WHERE effective_to='' "
                "ORDER BY effective_from DESC, id DESC LIMIT 1"
            ).fetchone()
            start = (
                tenure["effective_from"]
                if tenure
                else store.get_setting(conn, "safety_manager_since")
            )
            if start and effective <= start:
                errors.append(
                    f"Handover effective date {effective} is not "
                    f"after the current tenure began {start}; a "
                    "tenure cannot end before it starts."
                )
        if not reason:
            errors.append("Handover reason is required.")
        elif len(reason) > 10000:
            errors.append(
                f"Handover reason is too long — {len(reason)} "
                "characters; the limit is 10000."
            )
        elif control := _control_char(
            # As typed: strip removes VT/FF/NEL, so a trailing
            # whitespace control character would vanish before
            # the guard saw it.
            "Handover reason",
            f.get("reason", ""),
            long_text=True,
        ):
            errors.append(control)
        # As typed: a control character around yes/no must be
        # named by its code, and any other unoffered value by
        # the typed value, never refused unnamed.
        if control := _control_char(
            "Whether open actions move to the new manager", reassign
        ):
            errors.append(control)
        elif not reassign:
            errors.append(
                "Choose whether open actions owned by "
                f"{old_manager or 'the outgoing manager'} "
                "move to the new manager."
            )
        elif reassign not in ("yes", "no"):
            errors.append(
                "Whether open actions move to the new manager "
                f"'{reassign}' is not one of yes, no — "
                "nothing was saved and no handover was recorded."
            )
        if errors:
            return self.html(
                "Settings",
                self.errors_block(errors) + "<p><a href='/settings'>Settings</a></p>",
            )
        conn.execute(
            "UPDATE manager_tenure SET effective_to=? WHERE effective_to=''",
            (effective,),
        )
        conn.execute(
            "INSERT INTO manager_tenure(name,effective_from,reason) VALUES(?,?,?)",
            (new_manager, effective, reason),
        )
        store.set_setting(conn, "safety_manager_name", new_manager)
        store.set_setting(conn, "safety_manager_since", effective)
        moved = 0
        if reassign == "yes":
            # The outgoing manager owns an action however their
            # name was typed on it: a case or accent variant is
            # the same person here, as it is for the handover
            # name itself above.
            open_actions = [
                action
                for action in conn.execute(
                    "SELECT id, owner FROM actions WHERE status='open'"
                ).fetchall()
                if importing.identity_key(action["owner"])
                == importing.identity_key(old_manager)
            ]
            for action in open_actions:
                conn.execute(
                    "UPDATE actions SET owner=? WHERE id=?",
                    (new_manager, action["id"]),
                )
                store.log_action(
                    conn,
                    action["id"],
                    "reassigned at handover",
                    f"owner {action['owner']} -> {new_manager}",
                    on=self.today_fn(),
                )
            moved = len(open_actions)
        store.audit(
            conn,
            "safety manager",
            "",
            "handover",
            f"{old_manager} -> {new_manager} effective {effective}; "
            f"reason: {reason}; open actions reassigned: {moved}. "
            "Issued reports and closed actions keep the name that "
            "issued/verified them.",
            on=self.today_fn(),
        )
        return self.redirect("/settings?saved=1")
