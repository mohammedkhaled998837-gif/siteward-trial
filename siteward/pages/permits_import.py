"""Permit import: CSV upload, reference spellings, crane expiry."""

from collections.abc import Callable, Iterable, Mapping
from datetime import date
from typing import TYPE_CHECKING, Protocol, cast

from .. import importing, store
from .common import (
    Connection,
    Fields,
    Files,
    PageMixin,
    Response,
    esc,
    worker_company_ended,
)

# Typed views of helpers not annotated in their own modules yet;
# each signature is the one the helper implements.
identity_key = cast(Callable[[object], str], importing.identity_key)


class _ParsePermits(Protocol):
    def __call__(
        self,
        text: str,
        *,
        existing_ids: set[str],
        crane_expiry: Mapping[str, str],
        site_names: Iterable[str],
        company_refs: Mapping[str, str],
        worker_ids: Iterable[str],
        closed_sites: Mapping[str, str],
        ended_companies: Mapping[str, str],
        worker_company_ended: Mapping[str, tuple[str, str]],
        today: date,
        future_horizon_days: int | None,
    ) -> tuple[list[dict[str, str]], list[str], str]: ...


parse_permits = cast(_ParsePermits, importing.parse_permits)


class PermitsImportMixin(PageMixin):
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
        dict[str, tuple[str, str]],
    ]:
        """Existing site/company/worker spellings a permit may name.

        A permit naming a site, company or worker that does not
        exist is refused by name, never stored as a
        ghost; identity variants resolve to the stored spelling.
        Companies may be named by name or numeric id, as on the
        Companies screen, and are stored by name.
        """
        site_rows = conn.execute("SELECT name, closed_date FROM sites").fetchall()
        site_names = [r[0] for r in site_rows]
        closed_sites = {r[0]: r[1] for r in site_rows if r[1]}
        company_refs: dict[str, str] = {}
        ended_companies: dict[str, str] = {}
        for r in conn.execute("SELECT id, name, ended_date FROM companies"):
            company_refs[r["name"]] = r["name"]
            company_refs[str(r["id"])] = r["name"]
            if r["ended_date"]:
                ended_companies[r["name"]] = r["ended_date"]
        worker_ids = [r[0] for r in conn.execute("SELECT employee_id FROM workers")]
        return (
            site_names,
            company_refs,
            worker_ids,
            closed_sites,
            ended_companies,
            worker_company_ended(conn),
        )

    def _crane_expiry(self, conn: Connection) -> dict[str, str]:
        """worker_id -> operator certificate expiry (1926.1427).

        Only the operator certificate itself counts: topic naming
        the crane operator and the cited 1926.1427 standard, with a
        calendar/card expiry. Another crane topic (awareness, signal
        person) or an owner review date neither covers an expired
        certificate nor refuses a lift under a current one. Among
        active certificate records the latest expiry is the current
        credential; superseded and withdrawn rows never count.
        """
        expiry: dict[str, str] = {}
        for r in conn.execute(
            "SELECT worker_id, topic, standard, expiry_kind, "
            "expiry_or_review_date FROM training_records "
            "WHERE withdrawn=0 AND superseded_by='' AND "
            "expiry_or_review_date<>''"
        ):
            topic = identity_key(r["topic"])
            standard = identity_key(r["standard"])
            if "crane" not in topic or "operator" not in topic:
                continue
            if "1926.1427" not in standard:
                continue
            if r["expiry_kind"] not in ("osha_calendar", "card_expiry"):
                continue
            worker = r["worker_id"]
            if r["expiry_or_review_date"] > expiry.get(worker, ""):
                expiry[worker] = r["expiry_or_review_date"]
        return expiry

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
                ended_companies,
                ended_workers,
            ) = self._permit_refs(conn)
            rows, errors, delimiter = parse_permits(
                text,
                existing_ids=existing,
                crane_expiry=self._crane_expiry(conn),
                site_names=site_names,
                company_refs=company_refs,
                worker_ids=worker_ids,
                closed_sites=closed_sites,
                ended_companies=ended_companies,
                worker_company_ended=ended_workers,
                today=self.today_fn(),
                future_horizon_days=store.future_horizon_days(conn),
            )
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
        )
        return self.html(
            "Permits import",
            f"<h1>Permits import</h1><div class='ok'>"
            f"{len(rows)} imported (delimiter "
            f"'{esc(delimiter)}').</div>"
            "<p><a href='/permits'>Permits</a></p>",
        )
