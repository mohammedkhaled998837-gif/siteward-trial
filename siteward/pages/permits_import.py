"""Permit import: CSV upload, reference spellings, crane expiry."""

from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import date
from typing import TYPE_CHECKING, Protocol, cast

from .. import importing, store
from .common import (
    Connection,
    Fields,
    Files,
    Response,
    esc,
    worker_company_ended,
)
from .permits_finish_flow import PermitsFinishFlowMixin

# Typed views of helpers not annotated in their own modules yet;
# each signature is the one the helper implements.
identity_key = cast(Callable[[object], str], importing.identity_key)


class _ParsePermits(Protocol):
    def __call__(
        self,
        text: str,
        *,
        existing_ids: set[str],
        crane_expiry: Mapping[str, Sequence[tuple[str, str]]],
        site_names: Iterable[str],
        company_refs: Mapping[str, str],
        worker_ids: Iterable[str],
        closed_sites: Mapping[str, str],
        opened_sites: Mapping[str, str],
        ended_companies: Mapping[str, str],
        worker_company_ended: Mapping[str, tuple[str, str]],
        hire_dates: Mapping[str, str],
        today: date,
        future_horizon_days: int | None,
    ) -> tuple[list[dict[str, str]], list[str], str]: ...


parse_permits = cast(_ParsePermits, importing.parse_permits)


class PermitsImportMixin(PermitsFinishFlowMixin):
    if TYPE_CHECKING:
        # Provided by the corrections mixin in the combined app
        # class; declared here so this module checks on its own.
        def _upload_text(self, f: Fields, files: Files) -> tuple[str, list[str]]: ...

    def _permit_refs(
        self, conn: Connection
    ) -> tuple[
        list[str],
        dict[str, str],
        list[str],
        dict[str, str],
        dict[str, str],
        dict[str, str],
        dict[str, tuple[str, str]],
        dict[str, str],
    ]:
        """Existing site/company/worker spellings a permit may name.

        A permit naming a site, company or worker that does not
        exist is refused by name, never stored as a
        ghost; identity variants resolve to the stored spelling.
        Companies may be named by name or numeric id, as on the
        Companies screen, and are stored by name.
        """
        site_rows = conn.execute(
            "SELECT name, closed_date, opened_date FROM sites"
        ).fetchall()
        site_names = [r[0] for r in site_rows]
        closed_sites = {r[0]: r[1] for r in site_rows if r[1]}
        opened_sites = {r[0]: r[2] for r in site_rows if r[2]}
        company_refs: dict[str, str] = {}
        ended_companies: dict[str, str] = {}
        for r in conn.execute("SELECT id, name, ended_date FROM companies"):
            company_refs[r["name"]] = r["name"]
            company_refs[str(r["id"])] = r["name"]
            if r["ended_date"]:
                ended_companies[r["name"]] = r["ended_date"]
        worker_rows = conn.execute(
            "SELECT employee_id, hire_date FROM workers"
        ).fetchall()
        worker_ids = [r[0] for r in worker_rows]
        hire_dates = {r[0]: r[1] for r in worker_rows if r[1]}
        return (
            site_names,
            company_refs,
            worker_ids,
            closed_sites,
            opened_sites,
            ended_companies,
            worker_company_ended(conn),
            hire_dates,
        )

    def _crane_expiry(self, conn: Connection) -> dict[str, list[tuple[str, str]]]:
        """worker_id -> operator certificate intervals (1926.1427).

        Only the operator certificate itself counts: topic naming
        the crane operator and the cited 1926.1427 standard, with a
        calendar/card expiry. Another crane topic (awareness, signal
        person) or an owner review date neither covers an expired
        certificate nor refuses a lift under a current one. Each
        standing certificate covers from its training date to its
        expiry, a superseded earlier certificate included: it
        covered its own period, and the gap between its expiry and
        a renewal's training date is covered by neither. Withdrawn
        rows never count.
        """
        intervals: dict[str, list[tuple[str, str]]] = {}
        for r in conn.execute(
            "SELECT worker_id, topic, standard, training_date, "
            "expiry_kind, expiry_or_review_date FROM training_records "
            "WHERE withdrawn=0 AND expiry_or_review_date<>''"
        ):
            topic = identity_key(r["topic"])
            standard = identity_key(r["standard"])
            if "crane" not in topic or "operator" not in topic:
                continue
            if "1926.1427" not in standard:
                continue
            if r["expiry_kind"] not in ("osha_calendar", "card_expiry"):
                continue
            intervals.setdefault(str(r["worker_id"]), []).append(
                (str(r["training_date"] or ""), str(r["expiry_or_review_date"]))
            )
        return intervals

    def _duplicate_permit_error(
        self,
        conn: Connection,
        candidate: dict[str, str],
        earlier: Iterable[dict[str, str]] | None = None,
    ) -> str | None:
        """Refuse the identical standing permit under a new id.

        The same type, site, location, company, issuer, times,
        workers and controls resubmitted is the same permit entered
        twice; it would double the open count. A closed or
        cancelled permit does not block recording it again.
        """
        if candidate["state"] not in ("issued", "open", "suspended"):
            return None
        keys = (
            "type",
            "site",
            "location",
            "company_id",
            "issued_by",
            "starts_at",
            "ends_at",
            "workers",
            "controls",
        )
        standing = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM permits WHERE state IN "
                "('issued','open','suspended') ORDER BY id"
            )
        ]
        standing.extend(
            r for r in (earlier or ()) if r["state"] in ("issued", "open", "suspended")
        )
        for other in standing:
            if identity_key(other["permit_id"]) == identity_key(candidate["permit_id"]):
                continue
            if all(
                identity_key(other[key]) == identity_key(candidate[key]) for key in keys
            ):
                return (
                    f"This permit is already recorded as "
                    f"{other['permit_id']} with the same type, site, "
                    f"location, company, issuer, times, workers and "
                    f"controls; the same permit is never recorded "
                    f"twice. Nothing was saved."
                )
        return None

    def permits_import(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method != "POST":
            return self.redirect("/permits")
        text, errors = self._upload_text(f, files)
        rows: list[dict[str, str]] = []
        delimiter: str
        if not errors:
            existing = {r[0] for r in conn.execute("SELECT permit_id FROM permits")}
            (
                site_names,
                company_refs,
                worker_ids,
                closed_sites,
                opened_sites,
                ended_companies,
                ended_workers,
                hire_dates,
            ) = self._permit_refs(conn)
            rows, errors, delimiter = parse_permits(
                text,
                existing_ids=existing,
                crane_expiry=self._crane_expiry(conn),
                site_names=site_names,
                company_refs=company_refs,
                worker_ids=worker_ids,
                closed_sites=closed_sites,
                opened_sites=opened_sites,
                ended_companies=ended_companies,
                worker_company_ended=ended_workers,
                hire_dates=hire_dates,
                today=self.today_fn(),
                future_horizon_days=store.future_horizon_days(conn),
            )
        if not errors:
            for index, r in enumerate(rows):
                duplicate = self._duplicate_permit_error(conn, r, rows[:index])
                if duplicate:
                    errors.append(duplicate)
        if errors:
            return self.html(
                "Permits import",
                "<h1>Permits "
                "import</h1><p><b>0 imported.</b></p>"
                + self.errors_block(errors)
                + "<p><a href='/permits'>Permits</a></p>",
            )
        for r in rows:
            conn.execute(
                "INSERT INTO permits(permit_id,type,site,location,"
                "company_id,issued_by,starts_at,ends_at,state,"
                "workers,controls,closed_at,close_note) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    r["permit_id"],
                    r["type"],
                    r["site"],
                    r["location"],
                    r["company_id"],
                    r["issued_by"],
                    r["starts_at"],
                    r["ends_at"],
                    r["state"],
                    r["workers"],
                    r["controls"],
                    r["closed_at"],
                    r["close_note"],
                ),
            )
        store.audit(
            conn,
            "permit",
            "",
            "imported",
            f"{len(rows)} permits imported (delimiter '{delimiter}').",
            on=self.today_fn(),
        )
        return self.html(
            "Permits import",
            f"<h1>Permits import</h1><div class='ok'>"
            f"{len(rows)} imported (delimiter "
            f"'{esc(delimiter)}').</div>"
            "<p><a href='/permits'>Permits</a></p>",
        )
