"""Ended-engagement guard for incident saving.

A case dated after the worker's company ended its engagement would
put a case on a company no longer engaged; historical cases from
before the end still record.
"""

from .. import store
from .common import Connection, Row


def ended_company_case_error(
    conn: Connection,
    worker: Row | None,
    name: str,
    incident_date: str,
    date_valid: bool,
) -> str | None:
    """The refusal naming the ended company, or None to record."""
    case_worker = worker
    if case_worker is None and name:
        named = [
            w
            for w in conn.execute("SELECT * FROM workers")
            if store.name_key(w["full_name"]) == store.name_key(name)
        ]
        if len(named) == 1:
            case_worker = named[0]
    if case_worker is None or not case_worker["company_id"] or not date_valid:
        return None
    company = conn.execute(
        "SELECT name, ended_date FROM companies WHERE id=?",
        (case_worker["company_id"],),
    ).fetchone()
    if (
        company is None
        or not company["ended_date"]
        or incident_date <= company["ended_date"]
    ):
        return None
    return (
        f"{case_worker['full_name']} belongs to company "
        f"'{company['name']}', which ended "
        f"{company['ended_date']}; a case dated "
        f"{incident_date} is refused — reopen its "
        "engagement on the Companies screen first if "
        "that ending was wrong. Nothing was saved."
    )
