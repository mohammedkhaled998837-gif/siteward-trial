"""Worker record deletion page."""

from collections.abc import Callable
from decimal import Decimal
from typing import TYPE_CHECKING, cast

from .. import store
from ..importing import identity_key as _identity_key
from .common import Connection, Fields, Files, PageMixin, Response, Row, esc

identity_key = cast(Callable[[str | None], str], _identity_key)


class CorrectWorkerDeleteMixin(PageMixin):
    if TYPE_CHECKING:

        def _worker_by_url_id(self, conn: Connection, raw_id: str) -> Row | None: ...

    def worker_delete(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        employee_id: str,
    ) -> Response:
        if method == "POST":
            # Same URL-id lookup as worker_edit: a slash id arrives
            # quoted (%2F) or unquoted, and an exact match wins, so
            # the ghost check must not reject the quoted form of a
            # worker who exists.
            worker = self._worker_by_url_id(conn, employee_id)
            if worker is None:
                return self.html(
                    "Not found",
                    f"<h1>Worker {esc(employee_id)} not found</h1>",
                    "404 Not Found",
                )
            employee_id = worker["employee_id"]
            # Injury cases, training records and permit worker lists
            # name the employee ID as text, so no foreign key stops
            # this delete orphaning them — a case would keep counting
            # in the injury-rate numerator while the worker's hours
            # left the denominator, and a re-imported same ID for a
            # different person would inherit the history. A case can
            # also be recorded by typing the full name with no worker
            # link; the duplicate-case guard already treats that as
            # the same person, so a live name-only case naming this
            # worker (case, zero-width and extra-space respellings
            # included) blocks the delete the same way. Refuse by
            # name; correcting the ID above moves linked cases,
            # training and permit lists with the worker. Withdrawn
            # cases no longer count in any rate, so they do not
            # block the delete, but the audit detail names them.
            key = identity_key(employee_id)
            name_key = " ".join(identity_key(worker["full_name"]).split())
            cases: list[Row] = []
            live_name_only = 0
            for r in conn.execute(
                "SELECT worker_employee_id, employee_name, "
                "recordable, withdrawn FROM incidents"
            ):
                linked = bool((r["worker_employee_id"] or "").strip())
                if linked and identity_key(r["worker_employee_id"]) == key:
                    cases.append(r)
                elif (
                    not linked
                    and " ".join(identity_key(r["employee_name"]).split()) == name_key
                ):
                    cases.append(r)
                    if not r["withdrawn"]:
                        live_name_only += 1
            live_cases = [r for r in cases if not r["withdrawn"]]
            recordable = sum(1 for r in live_cases if r["recordable"])
            withdrawn_cases = len(cases) - len(live_cases)
            training = sum(
                1
                for r in conn.execute("SELECT worker_id FROM training_records")
                if identity_key(r["worker_id"]) == key
            )
            permits = sum(
                1
                for r in conn.execute("SELECT workers FROM permits")
                if any(
                    identity_key(n.strip()) == key
                    for n in (r["workers"] or "").split(";")
                    if n.strip()
                )
            )
            # PPE issues, toolbox attendance and equipment
            # assignments name the employee ID as text too, and
            # lone-worker shifts reference the worker row itself:
            # deleting past any of them orphaned the register (or
            # crashed on the foreign key) for a re-imported same
            # ID to inherit.
            text_registers = {
                "PPE issue(s)": "ppe_issues",
                "toolbox attendance row(s)": "toolbox_attendance",
                "equipment assignment(s)": "equipment_assignments",
            }
            register_counts = {
                label: sum(
                    1
                    for r in conn.execute(f"SELECT employee_id FROM {table}")
                    if identity_key(r["employee_id"]) == key
                )
                for label, table in text_registers.items()
            }
            lone_shifts = conn.execute(
                "SELECT COUNT(*) AS n FROM lone_worker_shifts WHERE worker_id=?",
                (worker["id"],),
            ).fetchone()["n"]
            if (
                live_cases
                or training
                or permits
                or lone_shifts
                or any(register_counts.values())
            ):
                attached: list[str] = []
                if live_cases:
                    text = f"{len(live_cases)} injury case(s) ({recordable} recordable)"
                    if live_name_only:
                        text += (
                            f", {live_name_only} of them recorded "
                            f"under the name {worker['full_name']} "
                            "with no employee ID"
                        )
                    attached.append(text)
                if training:
                    attached.append(f"{training} training record(s)")
                if permits:
                    attached.append(f"{permits} permit(s) naming them")
                if lone_shifts:
                    attached.append(f"{lone_shifts} lone-worker shift(s)")
                for label, count in register_counts.items():
                    if count:
                        attached.append(f"{count} {label}")
                guidance = (
                    "Correct the employee ID on the edit screen "
                    "instead — injury cases, training and permit "
                    "lists move with it."
                )
                if live_name_only:
                    guidance = (
                        "Link the name-only case(s) to this worker "
                        "on the case edit screen, or withdraw them "
                        "with a reason, first; correcting the "
                        "employee ID on the edit screen moves linked "
                        "cases, training and permit lists with it."
                    )
                return self.html(
                    "Workers",
                    self.errors_block(
                        [
                            f"Worker {employee_id} ({worker['full_name']}) has "
                            + " and ".join(attached)
                            + " attached and cannot be deleted; nothing was "
                            "deleted. " + guidance
                        ]
                    ),
                )
            hours = conn.execute(
                "SELECT hours FROM hours_entries WHERE employee_id=?", (employee_id,)
            ).fetchall()
            total = sum((Decimal(h["hours"]) for h in hours), Decimal(0))
            conn.execute(
                "DELETE FROM hours_entries WHERE employee_id=?", (employee_id,)
            )
            conn.execute("DELETE FROM workers WHERE employee_id=?", (employee_id,))
            detail = (
                f"{worker['full_name']}; {len(hours)} hours "
                f"row(s), {total} hours removed"
            )
            if withdrawn_cases:
                detail += (
                    f"; {withdrawn_cases} withdrawn injury "
                    "case(s) keep the name recorded on the case"
                )
            store.audit(
                conn, "worker", employee_id, "deleted", detail, on=self.today_fn()
            )
        return self.redirect("/workers")
