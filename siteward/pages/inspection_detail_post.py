"""Inspection detail POST handling: adding an observation and
finishing the round, with the same guards the page applies.
Split from inspection_detail.py by job; InspectionDetailMixin
inherits this.  Returns the response to send, or None plus the
error block to show above the page when nothing was saved.
"""

from datetime import date
from typing import TYPE_CHECKING

from .. import store
from .common import (
    Connection,
    Fields,
    Files,
    PageMixin,
    Response,
    Row,
    _whole_photo,
)
from .correct_inspections import (
    identical_live_observation,
    identical_observation_error,
)


class InspectionDetailPostMixin(PageMixin):
    if TYPE_CHECKING:
        # Provided by InspectionsMixin in the combined app.
        @staticmethod
        def _too_long(label: str, value: str, limit: int) -> str | None: ...

        @staticmethod
        def _control_char(
            label: str, value: str, long_text: bool = False
        ) -> str | None: ...

    def _inspection_detail_post(
        self,
        conn: Connection,
        method: str,
        f: Fields,
        files: Files,
        inspection_id: str,
        insp: Row,
    ) -> tuple[Response | None, str]:
        error = ""
        if method == "POST" and f.get("form") not in ("observation", "finish"):
            # Every POST to this page names its form; an unknown or
            # missing value must not fall through to a silent page
            # render that looks like a submission.
            typed = f.get("form")
            named = (
                f"form '{typed}' is not a form on this page"
                if typed
                else "no form was named"
            )
            return self.html(
                "Inspection",
                self.errors_block(
                    [
                        (
                            f"{named}; this page adds an observation "
                            "(observation) or finishes the round (finish), "
                            "and nothing was saved."
                        )
                    ]
                ),
                "400 Bad Request",
            ), error
        if method == "POST" and f.get("form") == "observation":
            photo = files.get("photo")
            if self.round_read_only(insp):
                return self.round_refusal(insp), error
            obs_errors = []
            if not f.get("description", "").strip():
                obs_errors.append("Observation description is required.")
            for label, value, limit, long_text in (
                (
                    "Observation description",
                    f.get("description", ""),
                    10000,
                    True,
                ),
                ("Observer", f.get("observer", ""), 300, False),
                ("Where", f.get("location", ""), 300, False),
                ("Severity", f.get("severity", ""), 300, False),
            ):
                # The length cap measures the stripped value as
                # before; the control-character guard reads the
                # value as typed, because strip removes VT/FF/NEL
                # and would silently trim a pasted binary column
                # shift into clean text instead of naming it.
                problem = self._too_long(label, value.strip(), limit)
                if problem:
                    obs_errors.append(problem)
                problem = self._control_char(label, value, long_text)
                if problem:
                    obs_errors.append(problem)
            if not f.get("observed_date"):
                obs_errors.append(
                    "Observation date is required — it starts as the "
                    "inspection date, but a cleared date is not filled "
                    "back in. Nothing was saved."
                )
            elif not self.valid_date(f["observed_date"]):
                obs_errors.append(
                    f"observed_date '{f['observed_date']}' is not a "
                    "valid date. Nothing was saved."
                )
            else:
                # A finding dated far in the future is refused
                # only past a horizon the user chose in Settings.
                horizon = store.future_horizon_days(conn)
                if (
                    horizon is not None
                    and (date.fromisoformat(f["observed_date"]) - self.today_fn()).days
                    > horizon
                ):
                    obs_errors.append(
                        f"observed_date {f['observed_date']} is more "
                        f"than {horizon} days in the future, the "
                        "future-date horizon you chose in Settings, "
                        "so this cannot already have been observed. "
                        "Correct the date; nothing was saved."
                    )
                problem = self.lifecycle_error(
                    conn.execute(
                        "SELECT * FROM sites WHERE id=?", (insp["site_id"],)
                    ).fetchone(),
                    f["observed_date"],
                    "observation",
                )
                if problem:
                    obs_errors.append(problem)
            if f.get("description", "").strip() and f.get("observed_date"):
                clash = identical_live_observation(
                    conn,
                    inspection_id,
                    {
                        "description": f["description"].strip(),
                        "observer": f.get("observer", "").strip(),
                        "location": f.get("location", "").strip(),
                        "severity": f.get("severity", "").strip(),
                        "observed_date": f["observed_date"],
                    },
                )
                if clash is not None:
                    obs_errors.append(identical_observation_error(clash))
            if photo and not _whole_photo(photo[2]):
                obs_errors.append(
                    f"'{photo[0]}' is not a JPEG or PNG photo. The "
                    "observation was not saved; attach the original "
                    "photo file and try again."
                )
            if obs_errors:
                error = self.errors_block(obs_errors)
            else:
                cur = conn.execute(
                    "INSERT INTO observations(inspection_id,site_id,"
                    "observed_date,observer,location,severity,description) "
                    "VALUES(?,?,?,?,?,?,?)",
                    (
                        inspection_id,
                        insp["site_id"],
                        f["observed_date"],
                        f.get("observer", "").strip(),
                        f.get("location", "").strip(),
                        f.get("severity", "").strip(),
                        f["description"].strip(),
                    ),
                )
                if insp["review_status"] == "returned":
                    conn.execute(
                        "UPDATE inspections SET rework_started=1 WHERE id=?",
                        (inspection_id,),
                    )
                if "photo" in files:
                    filename, ctype, data = files["photo"]
                    conn.execute(
                        "INSERT INTO photos(observation_id,kind,filename,"
                        "content_type,data) VALUES(?,?,?,?,?)",
                        (cur.lastrowid, "photo", filename, ctype, data),
                    )
                return self.redirect(f"/inspections/{inspection_id}"), error
        if method == "POST" and f.get("form") == "finish":
            if self.round_read_only(insp):
                return self.round_refusal(insp), error
            # Finishing is the final step that makes the round done,
            # so it re-applies the guards creating/editing a done
            # round applies: a far-future planned date cannot become
            # a done record by pressing Finish, and the site-life
            # check runs again in case the site changed meanwhile.
            finish_errors = []
            if insp["status"] == "done":
                # The page hides Finish once the round is done, but
                # the door itself must refuse a second finish (double
                # submit, stale page): the recorded finish stands and
                # is never recorded twice in the audit history.
                finish_errors.append(
                    f"This round is already done (inspection_date "
                    f"{insp['inspection_date']}, inspector "
                    f"{insp['inspector']}); finishing it again records "
                    "nothing twice. Nothing was saved."
                )
            horizon = store.future_horizon_days(conn)
            if (
                horizon is not None
                and (date.fromisoformat(insp["inspection_date"]) - self.today_fn()).days
                > horizon
            ):
                finish_errors.append(
                    f"inspection_date {insp['inspection_date']} is "
                    f"more than {horizon} days in the future, the "
                    "future-date horizon you chose in Settings, so "
                    "this round cannot already be done. Correct "
                    "the date or leave it planned. Nothing was saved."
                )
            problem = self.lifecycle_error(
                conn.execute(
                    "SELECT * FROM sites WHERE id=?", (insp["site_id"],)
                ).fetchone(),
                insp["inspection_date"],
                "inspection",
            )
            if problem:
                finish_errors.append(problem + " Nothing was saved.")
            if finish_errors:
                return self.html(
                    "Inspection",
                    self.errors_block(finish_errors),
                    "400 Bad Request",
                ), error
            conn.execute(
                "UPDATE inspections SET status='done' WHERE id=?", (inspection_id,)
            )
            store.audit(
                conn,
                "inspection",
                inspection_id,
                "finished",
                f"status {insp['status']} -> done",
                on=self.today_fn(),
            )
            return self.redirect(f"/inspections/{inspection_id}"), error
        return None, error
