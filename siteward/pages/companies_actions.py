"""companies action pages."""

import unicodedata
from collections.abc import Callable
from datetime import date
from typing import TYPE_CHECKING, cast

from .. import store
from ..importing import canonical_id as _canonical_id
from ..importing import identity_key as _identity_key
from .common import Connection, Fields, Files, PageMixin, Response, esc, field_changes

canonical_id = cast(Callable[[str | None], str], _canonical_id)
identity_key = cast(Callable[[str | None], str], _identity_key)


class CompaniesActionsMixin(PageMixin):
    if TYPE_CHECKING:

        def _companies_body(self, conn: Connection, q: Fields) -> str: ...

    @staticmethod
    def _reason_control_error(label: str, raw: str) -> str | None:
        # Read as typed: strip would hide a trailing VT/FF/NEL.
        # A control character is not text; stored whole it would
        # freeze into the ended reason and audit history. Tab is
        # ordinary whitespace and a reason may span lines.
        control = next(
            (
                ch
                for ch in raw
                if ch not in "\t\r\n" and unicodedata.category(ch) == "Cc"
            ),
            None,
        )
        if control is None:
            return None
        return (
            f"{label} contains the control character "
            f"U+{ord(control):04X}, which is not text. "
            "Nothing was saved."
        )

    def _company_errors(
        self, conn: Connection, f: Fields, exclude_id: object = None
    ) -> tuple[list[str], str, str]:
        errors: list[str] = []
        # Stored spelling is canonical (NFC, zero-width removed); a
        # case/zero-width/NFD variant is the same company, never a
        # second one.
        name = canonical_id(f.get("name", "")).strip()
        kind = f.get("kind", "").strip()
        if not name:
            errors.append("Company name is required.")
        for label, value, raw, limit in (
            ("Company name", name, f.get("name", ""), 300),
            (
                "Contact",
                f.get("contact", "").strip(),
                f.get("contact", ""),
                300,
            ),
            (
                "Scope of work",
                f.get("scope", "").strip(),
                f.get("scope", ""),
                1000,
            ),
        ):
            if len(value) > limit:
                errors.append(
                    f"{label} is too long: {len(value)} characters, "
                    f"the limit is {limit}. Shorten it; nothing "
                    "was saved."
                )
            # A control character (NUL, BEL, ESC, DEL, ...) is not
            # text: canonicalisation removes invisible format
            # characters and collapses whitespace, but a control
            # character would be stored whole in the company name
            # printed on every by-company figure, and would split
            # this company from the same one typed cleanly. Read as
            # typed: strip would hide a trailing VT/FF/NEL and
            # silently record the clean spelling instead of naming
            # the character. Tab is ordinary whitespace; scope of
            # work may span lines.
            allowed = "\t\r\n" if label == "Scope of work" else "\t"
            control = next(
                (
                    ch
                    for ch in raw
                    if ch not in allowed and unicodedata.category(ch) == "Cc"
                ),
                None,
            )
            if control is not None:
                errors.append(
                    f"{label} contains the control character "
                    f"U+{ord(control):04X}, which is not text. "
                    "Nothing was saved."
                )
        # Kind is a closed choice read as typed: strip would hide a
        # whitespace control character (VT/FF/NEL) around own or
        # subcontractor and record a kind never typed cleanly, and
        # an unknown typed value must be named so the manager sees
        # where the fault is. Tab stays whitespace padding.
        raw_kind = f.get("kind", "")
        kind_control = next(
            (ch for ch in raw_kind if ch != "\t" and unicodedata.category(ch) == "Cc"),
            None,
        )
        if kind_control is not None:
            errors.append(
                "Company kind contains the control character "
                f"U+{ord(kind_control):04X}, which is not text. "
                "Nothing was saved."
            )
        elif not kind:
            errors.append(
                "Company kind is required: choose own or "
                "subcontractor — it is never guessed."
            )
        elif kind not in ("own", "subcontractor"):
            errors.append(
                f"Company kind '{kind}' is not one of own, "
                "subcontractor. Nothing was saved."
            )
        if name:
            key = identity_key(name)
            clash = next(
                (
                    c
                    for c in conn.execute("SELECT id, name FROM companies")
                    if identity_key(c["name"].strip()) == key
                    and str(c["id"]) != str(exclude_id)
                ),
                None,
            )
            if clash:
                errors.append(
                    f"A company named '{clash['name']}' already exists; "
                    "correct that record instead of creating a second "
                    "one. Nothing was saved."
                )
        return errors, name, kind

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
            conn.execute(
                "UPDATE companies SET name=?, kind=?, contact=?, scope=? WHERE id=?",
                (*new_values.values(), company_id),
            )
            if name != company["name"]:
                conn.execute(
                    "UPDATE permits SET company_id=? WHERE company_id=?",
                    (name, company["name"]),
                )
            store.audit(
                conn,
                "company",
                company_id,
                "edited",
                "; ".join(field_changes(company, new_values)) or "no field changed",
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
                        "hours entr(ies)",
                        (
                            "SELECT COUNT(*), MAX(h.period_end) "
                            "FROM hours_entries h JOIN workers w "
                            "ON w.employee_id=h.employee_id "
                            "WHERE w.company_id=? AND h.period_start>?"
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
                        "permit(s)",
                        (
                            "SELECT COUNT(*), MAX(substr(starts_at,1,10)) "
                            "FROM permits WHERE company_id=? "
                            "AND substr(starts_at,1,10)>?"
                        ),
                        (company["name"], ended),
                    ),
                ):
                    count, latest = conn.execute(query, args).fetchone()
                    if count:
                        later.append(f"{count} {label} (latest {latest})")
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
            )
            conn.execute(
                "UPDATE companies SET ended_date='', ended_reason='' WHERE id=?",
                (company_id,),
            )
        return self.redirect("/companies")
