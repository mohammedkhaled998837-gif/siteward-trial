"""Checks shared by several pages, written once.

The worker-reference count is the same guard wherever a worker
row would be deleted, and the duplicate-action confirmation is
the same wherever a record converts into an action.
"""

from collections.abc import Callable
from typing import Any

from ..importing_common import identity_key
from .common import Connection, Fields, Row


def worker_reference_counts(
    conn: Connection, worker: Row, key: str
) -> tuple[int, int, dict[str, int], int]:
    """Training, permits, text registers and lone shifts naming a worker.

    PPE issues, toolbox attendance and equipment assignments name
    the employee ID as text too, and lone-worker shifts reference
    the worker row itself: deleting past any of them orphaned the
    register (or crashed on the foreign key) for a re-imported
    same ID to inherit.
    """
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
    return training, permits, register_counts, lone_shifts


def duplicate_action_check(
    find_duplicate_action: Callable[..., Any],
    conn: Connection,
    title: str,
    owner: str,
    site_id: Any,
    due: str,
    f: Fields,
    what: str,
) -> tuple[Any, list[str]]:
    """The identical-open-action guard for conversions.

    Converting into an identical open action (same title, site,
    owner and due date) would count the same work twice, exactly
    as creating it by hand would; the same separate-work tick
    and reason are required here. ``what`` names the thing being
    converted ("a report", "an exceedance", ...) for the reason
    refusal.
    """
    errors: list[str] = []
    duplicate_action = find_duplicate_action(conn, title, owner, site_id, due)
    if duplicate_action is not None:
        confirm = f.get("confirm_duplicate_action", "")
        if confirm not in ("", "1"):
            errors.append(
                "The separate-work confirmation box was sent as "
                f"'{confirm}'; only a ticked box confirms the "
                "action is genuinely separate work. Nothing was "
                "saved."
            )
        elif confirm != "1":
            errors.append(
                "An identical open action already exists "
                f"(action #{duplicate_action['id']}: same "
                "title, site, owner and due date). Nothing "
                "was saved. If this is genuinely separate "
                "work, tick the confirmation and write why."
            )
        elif not f.get("duplicate_action_reason", "").strip():
            errors.append(
                f"A reason is required to convert {what} "
                "into a second identical action: write why it "
                "is separate work."
            )
    return duplicate_action, errors


def action_conversion_check(
    lifecycle_error: Callable[..., str | None],
    find_duplicate_action: Callable[..., Any],
    conn: Connection,
    site_id: Any,
    title: str,
    owner: str,
    due: str,
    f: Fields,
    what: str,
    *,
    due_valid: bool,
    site_life: bool | None = None,
) -> tuple[Any, list[str]]:
    """Site-life plus duplicate guard for converting to an action.

    Same site-life rule as creating the action by hand: an action
    due after the site closed would stand open at a closed site,
    never faced at closure. Due on the closure day itself stands.
    """
    errors: list[str] = []
    if due_valid if site_life is None else site_life:
        site = conn.execute("SELECT * FROM sites WHERE id=?", (site_id,)).fetchone()
        problem = lifecycle_error(site, due, "corrective action")
        if problem:
            errors.append(problem)
    duplicate_action = None
    if title and owner and due_valid:
        duplicate_action, dup_errors = duplicate_action_check(
            find_duplicate_action, conn, title, owner, site_id, due, f, what
        )
        errors += dup_errors
    return duplicate_action, errors
