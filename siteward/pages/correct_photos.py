"""Photo deletion correction page."""

from .. import store
from .common import Connection, Fields, Files, PageMixin, Response, esc


class CorrectPhotosMixin(PageMixin):
    def photo_delete(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        photo_id: str,
    ) -> Response:
        photo = conn.execute("SELECT * FROM photos WHERE id=?", (photo_id,)).fetchone()
        if photo is None:
            return self.html(
                "Not found",
                f"<h1>Photo {esc(photo_id)} not found</h1>",
                "404 Not Found",
            )
        if method != "POST":
            return self.redirect("/inspections")
        if photo["observation_id"]:
            insp = conn.execute(
                "SELECT i.* FROM inspections i JOIN observations o "
                "ON o.inspection_id=i.id WHERE o.id=?",
                (photo["observation_id"],),
            ).fetchone()
            if insp is not None and self.round_read_only(insp):
                return self.round_refusal(insp)
        if photo["action_id"]:
            action = conn.execute(
                "SELECT * FROM actions WHERE id=?", (photo["action_id"],)
            ).fetchone()
            # Closure evidence stays with the verified closure.
            # A withdrawn action that was closed keeps its
            # closed_date and returns to closed on restore, so it
            # holds its evidence the same way. Reopening with a
            # reason is the recorded way to correct a wrong
            # attachment; the delete then works while it is open.
            if action is not None and (
                action["status"] == "closed"
                or (action["status"] == "withdrawn" and action["closed_date"])
            ):
                state = (
                    "closed"
                    if action["status"] == "closed"
                    else "withdrawn after being closed"
                )
                verified = (
                    f", verified by {action['verified_by']}"
                    if action["verified_by"]
                    else ""
                )
                way = (
                    "Reopen the action with a reason first"
                    if action["status"] == "closed"
                    else "Restore the action and reopen it with a reason first"
                )
                return self.html(
                    "Action",
                    self.errors_block(
                        [
                            (
                                f"'{photo['filename']}' is the closure evidence "
                                f"of action #{photo['action_id']}, {state} "
                                f"{action['closed_date']}{verified}; deleting "
                                "it would leave the verified closure with no "
                                "evidence. Nothing was deleted. "
                                f"{way} if the attachment is wrong, then "
                                "delete it while the action is open."
                            )
                        ]
                    ),
                )
        conn.execute("DELETE FROM photos WHERE id=?", (photo_id,))
        store.audit(
            conn, "photo", photo_id, "deleted", photo["filename"], on=self.today_fn()
        )
        if photo["action_id"]:
            return self.redirect(f"/actions/{photo['action_id']}")
        obs = conn.execute(
            "SELECT inspection_id FROM observations WHERE id=?",
            (photo["observation_id"],),
        ).fetchone()
        if obs and obs["inspection_id"]:
            return self.redirect(f"/inspections/{obs['inspection_id']}")
        return self.redirect("/inspections")
