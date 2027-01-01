"""Emergency drill withdraw/restore and muster roll, split
from drills_actions.py by job; DrillsActionsMixin inherits
this, so the combined class is unchanged.
"""

from typing import TYPE_CHECKING, cast

from ..importing_common import identity_key
from .common import Connection, Fields, Response, Row
from .drills_correct import DrillsCorrectMixin


class DrillsMusterMixin(DrillsCorrectMixin):
    if TYPE_CHECKING:
        # Provided by DrillsActionsMixin in the combined class.
        def _drill_refusal(self, d: Row, errors: list[str]) -> Response: ...

        def _identical_live_drill(
            self,
            conn: Connection,
            *,
            exclude_pk: object,
            drill_id: str,
            site_id: object,
            drill_date: str,
            kind: str,
            conducted_by: str,
            scenario: str,
            assembly_point: str,
            evacuation_seconds: int,
            expected_headcount: int,
            accounted_headcount: int,
            cadence_days: int,
            notes: str,
        ) -> Row | None: ...

        @staticmethod
        def _identical_drill_error(other: Row) -> str: ...

    def _drill_withdraw(
        self, conn: Connection, d: Row, f: Fields, form: str
    ) -> Response:
        reason, actor, event_date, errors = self._withdraw_fields(f)
        if form == "withdraw" and d["withdrawn"]:
            errors.append(f"Drill {d['drill_id']} is already withdrawn.")
        elif form == "withdraw":
            # A finding already converted to a live corrective
            # action keeps its source drill live: withdrawing the
            # drill would leave the action open with a withdrawn
            # source, like a converted hazard report.
            for finding in conn.execute(
                "SELECT f.finding, f.action_id FROM drill_findings f "
                "JOIN actions a ON a.id=f.action_id "
                "WHERE f.drill_id=? AND a.status!='withdrawn' "
                "ORDER BY f.id",
                (d["id"],),
            ).fetchall():
                errors.append(
                    f"Drill {d['drill_id']} finding "
                    f"'{finding['finding']}' is converted to "
                    f"corrective action #{finding['action_id']}; "
                    "withdraw that action on its screen instead, so "
                    "the drill and the work stay linked. Nothing "
                    "was saved."
                )
        if form == "restore" and not d["withdrawn"]:
            errors.append(f"Drill {d['drill_id']} is not withdrawn.")
        if form == "restore" and d["withdrawn"] and not errors:
            other = self._identical_live_drill(
                conn,
                exclude_pk=d["id"],
                drill_id=str(d["drill_id"]),
                site_id=d["site_id"],
                drill_date=str(d["drill_date"]),
                kind=str(d["kind"]),
                conducted_by=str(d["conducted_by"]),
                scenario=str(d["scenario"]),
                assembly_point=str(d["assembly_point"]),
                evacuation_seconds=int(d["evacuation_seconds"]),
                expected_headcount=int(d["expected_headcount"]),
                accounted_headcount=int(d["accounted_headcount"]),
                cadence_days=int(d["cadence_days"]),
                notes=str(d["notes"] or ""),
            )
            if other is not None:
                errors.append(self._identical_drill_error(other))
            # Restoring brings the drill back live at its site, so
            # the same site-life rule as creating it applies: a
            # drill dated after the site closed (withdrawn before
            # closure, so closure was not blocked) stays withdrawn.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (d["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, str(d["drill_date"]), "drill")
            if problem:
                errors.append(problem)
        if errors:
            return self._drill_refusal(d, errors)
        note = (
            f"{'Withdrawn' if form == 'withdraw' else 'Restored'} "
            f"{event_date} by {actor}: {reason}"
        )
        history = (d["correction_note"] + " " + note).strip()
        if form == "withdraw":
            conn.execute(
                "UPDATE emergency_drills SET withdrawn=1, withdraw_reason=?, "
                "correction_note=? WHERE id=?",
                (f"{reason} ({actor}, {event_date})", history, d["id"]),
            )
        else:
            conn.execute(
                "UPDATE emergency_drills SET withdrawn=0, "
                "withdraw_reason='', correction_note=? WHERE id=?",
                (history, d["id"]),
            )
        return self.redirect(f"/drills/{d['id']}")

    # -- named muster headcount ------------------------------------------
    def _muster_rows(self, conn: Connection, drill_pk: object) -> list[Row]:
        rows = conn.execute(
            "SELECT * FROM drill_muster WHERE drill_id=? "
            "ORDER BY muster_point, person_name, id",
            (drill_pk,),
        ).fetchall()
        return list(rows)

    def _live_muster_clash(
        self,
        conn: Connection,
        drill_pk: object,
        person_name: str,
        exclude_id: object = None,
    ) -> Row | None:
        # One person, one live entry, however the name is written:
        # case and spacing variants are the same person, never a
        # second head on the count. Correcting an entry's own name
        # excludes itself.
        wanted = identity_key(person_name)
        for row in conn.execute(
            "SELECT id, person_name, muster_point FROM drill_muster "
            "WHERE drill_id=? AND withdrawn=0",
            (drill_pk,),
        ):
            if row["id"] == exclude_id:
                continue
            if identity_key(str(row["person_name"])) == wanted:
                return cast("Row", row)
        return None

    def _muster_entry(self, conn: Connection, d: Row, f: Fields) -> Row | None:
        entry_id = f.get("entry_id", "").strip()
        if not entry_id.isdigit() or len(entry_id.lstrip("0")) > 18:
            return None
        row = conn.execute(
            "SELECT * FROM drill_muster WHERE id=? AND drill_id=?",
            (int(entry_id), d["id"]),
        ).fetchone()
        return cast("Row | None", row)

    @staticmethod
    def _counted_at_error(counted_at: str) -> str | None:
        if counted_at and not (
            len(counted_at) == 5
            and counted_at[2] == ":"
            and counted_at[:2].isdigit()
            and counted_at[3:].isdigit()
            and int(counted_at[:2]) < 24
            and int(counted_at[3:]) < 60
        ):
            return (
                f"counted_at '{counted_at}' is not a HH:MM time; enter "
                "the time the headcount was taken, as counted."
            )
        return None

    def _muster_add(self, conn: Connection, d: Row, f: Fields) -> Response:
        values = {
            k: f.get(k, "").strip()
            for k in (
                "person_name",
                "muster_point",
                "status",
                "counted_by",
                "counted_at",
            )
        }
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k, v in values.items()
            if not v and k != "status"
        ]
        if values["status"] not in ("accounted", "missing"):
            errors.append(
                f"status '{values['status']}' is not chosen; choose "
                "accounted or missing — nobody is assumed accounted."
            )
        counted_at = values["counted_at"]
        problem = self._counted_at_error(counted_at)
        if problem:
            errors.append(problem)
        if values["person_name"]:
            existing = self._live_muster_clash(conn, d["id"], values["person_name"])
            if existing is not None:
                errors.append(
                    f"'{existing['person_name']}' is already on this "
                    f"drill's muster at {existing['muster_point']}; the "
                    "same person is not counted twice — correct that "
                    "entry instead."
                )
        if errors:
            return self._drill_refusal(d, errors)
        conn.execute(
            "INSERT INTO drill_muster(drill_id, person_name, muster_point, "
            "status, counted_by, counted_at) VALUES(?,?,?,?,?,?)",
            (
                d["id"],
                values["person_name"],
                values["muster_point"],
                values["status"],
                values["counted_by"],
                counted_at,
            ),
        )
        return self.redirect(f"/drills/{d['id']}")

    def _muster_transition(
        self, conn: Connection, d: Row, f: Fields, form: str
    ) -> Response:
        entry = self._muster_entry(conn, d, f)
        reason, actor, event_date, errors = self._withdraw_fields(f)
        status = f.get("status", "").strip()
        # Absent fields (the older status-only form) keep the
        # recorded words; a field sent blank is refused by name
        # below, never filled in. A mistyped name, point, counter
        # or counting time is correctable here, like the status.
        corrected: dict[str, str] = {}
        if entry is not None:
            corrected = {
                k: f.get(k, str(entry[k])).strip()
                for k in ("person_name", "muster_point", "counted_by", "counted_at")
            }
        if entry is None:
            errors.insert(0, "That muster entry is not recorded for this drill.")
        if form == "muster_correct" and status not in ("accounted", "missing"):
            errors.append(
                f"status '{status}' is not chosen; choose accounted or missing."
            )
        if form == "muster_correct" and entry is not None:
            errors += [
                f"{k} is empty; enter it — it is never filled in for you."
                for k, v in corrected.items()
                if not v
            ]
            problem = self._counted_at_error(corrected["counted_at"])
            if problem:
                errors.append(problem)
            if corrected["person_name"] and not entry["withdrawn"]:
                clash = self._live_muster_clash(
                    conn, d["id"], corrected["person_name"], exclude_id=entry["id"]
                )
                if clash is not None:
                    errors.append(
                        f"'{clash['person_name']}' is already counted at "
                        f"{clash['muster_point']} on this muster; "
                        "correcting to that name would count the same "
                        "person twice. Nothing was saved."
                    )
        if entry is not None:
            if form == "muster_correct" and entry["withdrawn"]:
                errors.append(
                    f"'{entry['person_name']}' is withdrawn from this "
                    "muster; restore the entry before correcting it."
                )
            if (
                form == "muster_correct"
                and not entry["withdrawn"]
                and status == entry["status"]
                and all(corrected[k] == str(entry[k]) for k in corrected)
            ):
                errors.append(
                    f"'{entry['person_name']}' already stands as "
                    f"{status} on this muster with these values; a "
                    "correction that changes nothing is not recorded."
                )
            if form == "muster_withdraw" and entry["withdrawn"]:
                errors.append(f"'{entry['person_name']}' is already withdrawn.")
            if form == "muster_restore" and not entry["withdrawn"]:
                errors.append(f"'{entry['person_name']}' is not withdrawn.")
            if form == "muster_restore":
                clash = self._live_muster_clash(conn, d["id"], entry["person_name"])
                if clash is not None:
                    errors.append(
                        f"'{entry['person_name']}' is already counted at "
                        f"{clash['muster_point']}; restoring would count "
                        "the same person twice."
                    )
        if errors or entry is None:
            return self._drill_refusal(d, errors)
        if form == "muster_correct":
            changes = [
                f"{entry[k]} -> {corrected[k]}"
                for k in ("person_name", "muster_point", "counted_by", "counted_at")
                if corrected[k] != str(entry[k])
            ]
            if status != entry["status"]:
                changes.insert(0, f"{entry['status']} -> {status}")
            note = (
                f"Corrected {event_date} by {actor}: {reason} ({', '.join(changes)})."
            )
            conn.execute(
                "UPDATE drill_muster SET person_name=?, muster_point=?, "
                "status=?, counted_by=?, counted_at=?, history=? WHERE id=?",
                (
                    corrected["person_name"],
                    corrected["muster_point"],
                    status,
                    corrected["counted_by"],
                    corrected["counted_at"],
                    (entry["history"] + " " + note).strip(),
                    entry["id"],
                ),
            )
        elif form == "muster_withdraw":
            note = f"Withdrawn {event_date} by {actor}: {reason}."
            conn.execute(
                "UPDATE drill_muster SET withdrawn=1, withdraw_reason=?, "
                "history=? WHERE id=?",
                (
                    f"{reason} ({actor}, {event_date})",
                    (entry["history"] + " " + note).strip(),
                    entry["id"],
                ),
            )
        else:
            note = f"Restored {event_date} by {actor}: {reason}."
            conn.execute(
                "UPDATE drill_muster SET withdrawn=0, withdraw_reason='', "
                "history=? WHERE id=?",
                ((entry["history"] + " " + note).strip(), entry["id"]),
            )
        return self.redirect(f"/drills/{d['id']}")
