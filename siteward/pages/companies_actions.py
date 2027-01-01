"""companies action pages."""

from collections.abc import Callable
from datetime import date
from typing import TYPE_CHECKING, cast

from .. import store
from ..importing import canonical_id as _canonical_id
from ..importing import identity_key as _identity_key
from .common import Connection, Fields, Files, Response, esc, field_changes
from .companies_actions_checks import CompaniesActionsChecksMixin

canonical_id = cast(Callable[[str | None], str], _canonical_id)
identity_key = cast(Callable[[str | None], str], _identity_key)


class CompaniesActionsMixin(CompaniesActionsChecksMixin):
    if TYPE_CHECKING:

        def _companies_body(self, conn: Connection, q: Fields) -> str: ...

    def company_correct(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        company_id: str,
        verb: str,
    ) -> Response:
        company = conn.execute(
            "SELECT * FROM companies WHERE id=?", (company_id,)
        ).fetchone()
        if company is None:
            return self.html(
                "Company not found",
                f"<h1>Company {esc(company_id)} not found</h1>"
                "<p>No company with that number exists, so nothing "
                "was changed. <a href='/companies'>Back to "
                "companies</a>.</p>",
                "404 Not Found",
            )
        if method != "POST":
            return self.redirect("/companies")
        if verb == "assign":
            worker = conn.execute(
                "SELECT * FROM workers WHERE employee_id=?",
                (f.get("employee_id", "").strip(),),
            ).fetchone()
            errors: list[str] = []
            if worker is None:
                ghost = f.get("employee_id", "").strip()
                errors.append(
                    f"Worker '{ghost}' does not exist; choose a "
                    "worker to assign. Nothing was saved."
                    if ghost
                    else "Choose a worker to assign."
                )
            else:
                want = "employee" if company["kind"] == "own" else "subcontractor"
                if (worker["employment_type"] or "").lower() != want:
                    errors.append(
                        f"{worker['full_name']} is a "
                        f"'{worker['employment_type']}' worker and "
                        f"'{company['name']}' is a {company['kind']} "
                        "company; correct the employment type or "
                        "choose a matching company."
                    )
                if company["ended_date"] and worker["company_id"] != company["id"]:
                    errors.append(
                        f"'{company['name']}' ended "
                        f"{company['ended_date']}; reopen its "
                        "engagement before assigning another worker."
                    )
            if errors:
                return self.html(
                    "Companies",
                    self.errors_block(errors) + self._companies_body(conn, q),
                )
            old = conn.execute(
                "SELECT name FROM companies WHERE id=?", (worker["company_id"],)
            ).fetchone()
            conn.execute(
                "UPDATE workers SET company_id=? WHERE employee_id=?",
                (company["id"], worker["employee_id"]),
            )
            store.audit(
                conn,
                "worker",
                worker["employee_id"],
                "edited",
                f"company {old['name'] if old else '(no company assigned)'}"
                f" -> {company['name']}",
                on=self.today_fn(),
            )
        elif verb == "edit":
            errors, name, kind = self._company_errors(conn, f, exclude_id=company_id)
            if kind in ("own", "subcontractor"):
                want = "employee" if kind == "own" else "subcontractor"
                mismatched = conn.execute(
                    "SELECT COUNT(*) FROM workers WHERE company_id=? "
                    "AND lower(employment_type)<>?",
                    (company_id, want),
                ).fetchone()[0]
                if mismatched:
                    errors.append(
                        f"{mismatched} assigned worker(s) are not "
                        f"'{want}' workers, so '{company['name']}' "
                        f"cannot become a {kind} company until they "
                        "are reassigned. Nothing was saved."
                    )
            if errors:
                return self.html(
                    "Companies",
                    self.errors_block(errors) + self._companies_body(conn, q),
                )
            new_values: dict[str, str] = {
                "name": name,
                "kind": kind,
                "contact": f.get("contact", "").strip(),
                "scope": f.get("scope", "").strip(),
            }
            if all(new_values[field] == (company[field] or "") for field in new_values):
                return self.html(
                    "Companies",
                    self.errors_block(
                        [
                            (
                                f"'{company['name']}' already stands with "
                                "these values; nothing was changed."
                            )
                        ]
                    )
                    + self._companies_body(conn, q),
                )
            conn.execute(
                "UPDATE companies SET name=?, kind=?, contact=?, scope=? WHERE id=?",
                (*new_values.values(), company_id),
            )
            if name != company["name"]:
                conn.execute(
                    "UPDATE permits SET company_id=? WHERE company_id=?",
                    (name, company["name"]),
                )
                # Orientation sessions name the company as text too;
                # they follow the rename (identity variants
                # included) instead of naming a company that no
                # longer exists, which would chase a pending
                # acknowledgement under the old name and read as
                # a second subcontractor on the board and CSV.
                for session in conn.execute(
                    "SELECT id, company_name FROM sub_orientation_sessions"
                ).fetchall():
                    if identity_key(session["company_name"]) == identity_key(
                        company["name"]
                    ):
                        conn.execute(
                            "UPDATE sub_orientation_sessions "
                            "SET company_name=? WHERE id=?",
                            (name, session["id"]),
                        )
            store.audit(
                conn,
                "company",
                company_id,
                "edited",
                "; ".join(field_changes(company, new_values)) or "no field changed",
                on=self.today_fn(),
            )
        elif verb == "end":
            errors = []
            if company["ended_date"]:
                errors.append(
                    f"'{company['name']}' already ended "
                    f"{company['ended_date']} ({company['ended_reason']}); "
                    "reopen it first if that was wrong."
                )
            if not self.valid_date(f.get("ended_date", "")):
                errors.append(
                    "Engagement ended date is required and must be a valid date."
                )
            elif (horizon := store.future_horizon_days(conn)) is not None and (
                date.fromisoformat(f["ended_date"]) - self.today_fn()
            ).days > horizon:
                # Recording ends the engagement at once; only a
                # horizon the user chose in Settings refuses a
                # far end date.
                errors.append(
                    f"Engagement ended date {f['ended_date']} is "
                    f"more than {horizon} days ahead of today "
                    f"({self.today_fn().isoformat()}), the "
                    "future-date horizon you chose in Settings; "
                    "recording an end ends the engagement. "
                    "Nothing was saved."
                )
            if self.valid_date(f.get("ended_date", "")):
                # Ending before records the company already has
                # would rewrite history by itself; name them.
                ended = f["ended_date"]
                later: list[str] = []
                for label, query, args in (
                    (
                        "worker hire(s)",
                        (
                            "SELECT COUNT(*), MAX(hire_date) FROM workers "
                            "WHERE company_id=? AND hire_date>?"
                        ),
                        (company_id, ended),
                    ),
                    (
                        # The period end binds, not the start:
                        # ending inside a standing period leaves
                        # hours dated after the engagement ended,
                        # the straddle the hours import refuses
                        # whole. Ending on the period end stands.
                        "hours entr(ies)",
                        (
                            "SELECT COUNT(*), MAX(h.period_end) "
                            "FROM hours_entries h JOIN workers w "
                            "ON w.employee_id=h.employee_id "
                            "WHERE w.company_id=? AND h.period_end>?"
                        ),
                        (company_id, ended),
                    ),
                    (
                        "training record(s)",
                        (
                            "SELECT COUNT(*), MAX(t.training_date) "
                            "FROM training_records t JOIN workers w "
                            "ON w.employee_id=t.worker_id "
                            "WHERE w.company_id=? "
                            "AND t.training_date>? AND t.withdrawn=0"
                        ),
                        (company_id, ended),
                    ),
                    (
                        # A standing PPE issue dated after the end
                        # would stand on a company no longer engaged
                        # on its issue date, the record every PPE
                        # door refuses; a withdrawn issue does not
                        # block, restoring it is refused instead.
                        "PPE issue(s)",
                        (
                            "SELECT COUNT(*), MAX(p.issued_date) "
                            "FROM ppe_issues p JOIN workers w "
                            "ON w.employee_id=p.employee_id "
                            "WHERE w.company_id=? "
                            "AND p.issued_date>? AND p.withdrawn=0"
                        ),
                        (company_id, ended),
                    ),
                    (
                        # Custody and lone work dated after the
                        # end are refused at their own doors; ending
                        # before them would reach the same state
                        # backwards. A withdrawn lone shift does not
                        # block, as with a withdrawn PPE issue.
                        "equipment assignment(s)",
                        (
                            "SELECT COUNT(*), MAX(a.assigned_date) "
                            "FROM equipment_assignments a JOIN workers w "
                            "ON w.employee_id=a.employee_id "
                            "WHERE w.company_id=? "
                            "AND a.assigned_date>?"
                        ),
                        (company_id, ended),
                    ),
                    (
                        "lone shift(s)",
                        (
                            "SELECT COUNT(*), MAX(l.work_date) "
                            "FROM lone_worker_shifts l JOIN workers w "
                            "ON w.id=l.worker_id "
                            "WHERE w.company_id=? "
                            "AND l.work_date>? AND l.withdrawn=0"
                        ),
                        (company_id, ended),
                    ),
                    (
                        # The toolbox expected roster excludes a
                        # worker whose company ended before the
                        # talk, so a standing attendance row dated
                        # after the end could never have been
                        # recorded; ending before it would strand
                        # it. A withdrawn talk does not block.
                        "toolbox attendance record(s)",
                        (
                            "SELECT COUNT(*), MAX(t.talk_date) "
                            "FROM toolbox_attendance a "
                            "JOIN toolbox_talks t ON t.id=a.talk_id "
                            "JOIN workers w "
                            "ON w.employee_id=a.employee_id "
                            "WHERE w.company_id=? "
                            "AND t.talk_date>? AND t.withdrawn=0"
                        ),
                        (company_id, ended),
                    ),
                    (
                        "injury case(s)",
                        (
                            "SELECT COUNT(*), MAX(i.incident_date) "
                            "FROM incidents i JOIN workers w "
                            "ON w.employee_id=i.worker_employee_id "
                            "WHERE w.company_id=? "
                            "AND i.incident_date>?"
                        ),
                        (company_id, ended),
                    ),
                    (
                        # A cancelled permit authorizes nothing and
                        # is never reopened, so it does not block
                        # the end, matching site closure; a standing
                        # or closed permit starting after the end
                        # still does.
                        "permit(s)",
                        (
                            "SELECT COUNT(*), MAX(substr(starts_at,1,10)) "
                            "FROM permits WHERE company_id=? "
                            "AND substr(starts_at,1,10)>? "
                            "AND state NOT IN "
                            "('cancelled', 'cancelled_retained')"
                        ),
                        (company["name"], ended),
                    ),
                ):
                    count, latest = conn.execute(query, args).fetchone()
                    if count:
                        later.append(f"{count} {label} (latest {latest})")
                # An orientation session names its subcontractor in
                # text, matched by identity like the permit rows
                # above; a standing session dated after the end
                # could never have been recorded, so ending before
                # it would strand it. A withdrawn session does not
                # block, restoring it is refused instead.
                sessions = [
                    str(row["session_date"])
                    for row in conn.execute(
                        "SELECT company_name, session_date FROM "
                        "sub_orientation_sessions WHERE withdrawn=0 "
                        "AND session_date>?",
                        (ended,),
                    )
                    if identity_key(str(row["company_name"]))
                    == identity_key(str(company["name"]))
                ]
                if sessions:
                    later.append(
                        f"{len(sessions)} orientation session(s) "
                        f"(latest {max(sessions)})"
                    )
                # A standing acknowledgement is given by that
                # crew too: recording one dated after the end is
                # refused, so ending before it would strand it
                # even when the session itself predates the end.
                # A withdrawn attendee or session does not block,
                # restoring either is refused instead.
                acks = [
                    str(row["ack_date"])
                    for row in conn.execute(
                        "SELECT s.company_name, a.ack_date "
                        "FROM sub_orientation_attendees a "
                        "JOIN sub_orientation_sessions s "
                        "ON s.id=a.session_id "
                        "WHERE s.withdrawn=0 AND a.withdrawn=0 "
                        "AND a.ack_date>?",
                        (ended,),
                    )
                    if identity_key(str(row["company_name"]))
                    == identity_key(str(company["name"]))
                ]
                if acks:
                    later.append(
                        f"{len(acks)} orientation acknowledgement(s) "
                        f"(latest {max(acks)})"
                    )
                # A permit issued under another company naming
                # this company's worker is refused at issue when
                # it starts after the engagement ended, so ending
                # before it would strand it the same way. Permits
                # of this company itself are counted above, and a
                # cancelled permit naming its worker blocks
                # nothing, as above.
                worker_keys = {
                    identity_key(str(row[0]))
                    for row in conn.execute(
                        "SELECT employee_id FROM workers WHERE company_id=?",
                        (company_id,),
                    )
                }
                naming = [
                    str(row["starts_at"])[:10]
                    for row in conn.execute(
                        "SELECT company_id, starts_at, workers FROM permits "
                        "WHERE substr(starts_at,1,10)>? "
                        "AND state NOT IN "
                        "('cancelled', 'cancelled_retained')",
                        (ended,),
                    )
                    if identity_key(str(row["company_id"]))
                    != identity_key(str(company["name"]))
                    and worker_keys
                    & {
                        identity_key(entry)
                        for entry in str(row["workers"] or "").split(";")
                        if entry.strip()
                    }
                ]
                if naming:
                    later.append(
                        f"{len(naming)} permit(s) naming its worker(s) "
                        f"(latest {max(naming)})"
                    )
                if later:
                    errors.append(
                        f"'{company['name']}' cannot end {ended}: "
                        "it already has " + ", ".join(later) + " dated after that. "
                        "End it on or after the latest record, or "
                        "correct those records first. Nothing was "
                        "saved."
                    )
            if not f.get("reason", "").strip():
                errors.append("A reason is required to end the engagement.")
            elif len(f["reason"].strip()) > 10000:
                errors.append(
                    "End reason is too long — "
                    f"{len(f['reason'].strip())} characters; the "
                    "limit is 10000. Nothing was saved."
                )
            control_error = self._reason_control_error(
                "End reason", f.get("reason", "")
            )
            if control_error:
                errors.append(control_error)
            if errors:
                return self.html(
                    "Companies",
                    self.errors_block(errors) + self._companies_body(conn, q),
                )
            conn.execute(
                "UPDATE companies SET ended_date=?, ended_reason=? WHERE id=?",
                (f["ended_date"], f["reason"].strip(), company_id),
            )
            store.audit(
                conn,
                "company",
                company_id,
                "engagement ended",
                f"{company['name']} ended {f['ended_date']}: {f['reason'].strip()}",
                on=self.today_fn(),
            )
        else:  # reopen
            errors = []
            if not company["ended_date"]:
                errors.append(f"'{company['name']}' is not ended.")
            if not f.get("reason", "").strip():
                errors.append("A reason is required to reopen the engagement.")
            elif len(f["reason"].strip()) > 10000:
                errors.append(
                    "Reopen reason is too long — "
                    f"{len(f['reason'].strip())} characters; the "
                    "limit is 10000. Nothing was saved."
                )
            control_error = self._reason_control_error(
                "Reopen reason", f.get("reason", "")
            )
            if control_error:
                errors.append(control_error)
            if errors:
                return self.html(
                    "Companies",
                    self.errors_block(errors) + self._companies_body(conn, q),
                )
            store.audit(
                conn,
                "company",
                company_id,
                "engagement reopened",
                f"{company['name']} reopened: "
                f"{f['reason'].strip()} (was ended "
                f"{company['ended_date']}: "
                f"{company['ended_reason']})",
                on=self.today_fn(),
            )
            conn.execute(
                "UPDATE companies SET ended_date='', ended_reason='' WHERE id=?",
                (company_id,),
            )
        return self.redirect("/companies")
