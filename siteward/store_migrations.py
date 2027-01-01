"""Stepwise migrations for existing database files.

``PRAGMA user_version`` records how far a database file has been
migrated; each step is idempotent (a column is added only when
missing), so a file created before versioning, or part-way through
a step, upgrades cleanly and re-opening an up-to-date file changes
nothing.  A file from a newer release is refused by name before any
schema is applied to it, so an older program never silently misreads
or rewrites a newer database.
"""

import itertools
import sqlite3

# Each step: (version, description, columns, backfill).  A column is
# (table, column, declaration); the declaration is only used when the
# column is missing from an existing table.
MIGRATIONS = (
    (
        1,
        "Worker supervision/company and import-preview columns.",
        (
            ("workers", "day_to_day_supervised", "TEXT DEFAULT ''"),
            ("workers", "company_id", "INTEGER REFERENCES companies(id)"),
            ("pending_imports", "content_hash", "TEXT DEFAULT ''"),
            ("pending_imports", "delimiter", "TEXT DEFAULT ','"),
        ),
        None,
    ),
    (
        2,
        "Import reversal and withdrawn-record columns.",
        (
            ("applied_files", "reversal", "TEXT DEFAULT ''"),
            ("applied_files", "reversed_date", "TEXT DEFAULT ''"),
            ("inspections", "withdrawn", "INTEGER NOT NULL DEFAULT 0"),
            ("observations", "withdrawn", "INTEGER NOT NULL DEFAULT 0"),
            ("incidents", "withdrawn", "INTEGER NOT NULL DEFAULT 0"),
            ("incidents", "withdraw_reason", "TEXT DEFAULT ''"),
        ),
        None,
    ),
    (
        3,
        "Site lifecycle, inspection review round and observation origin columns.",
        (
            ("sites", "opened_date", "TEXT DEFAULT ''"),
            ("sites", "expected_duration", "TEXT DEFAULT ''"),
            ("sites", "log_arrangement", "TEXT DEFAULT ''"),
            ("sites", "shared_log_with", "TEXT DEFAULT ''"),
            ("sites", "closed_date", "TEXT DEFAULT ''"),
            ("sites", "closure_reason", "TEXT DEFAULT ''"),
            ("inspections", "round_id", "INTEGER NOT NULL DEFAULT 0"),
            ("inspections", "version", "INTEGER NOT NULL DEFAULT 1"),
            ("inspections", "review_status", "TEXT NOT NULL DEFAULT ''"),
            ("inspections", "submitted_by", "TEXT DEFAULT ''"),
            ("inspections", "submitted_date", "TEXT DEFAULT ''"),
            ("inspections", "return_reason", "TEXT DEFAULT ''"),
            ("inspections", "returned_by", "TEXT DEFAULT ''"),
            ("inspections", "returned_date", "TEXT DEFAULT ''"),
            ("inspections", "rework_started", "INTEGER NOT NULL DEFAULT 0"),
            ("inspections", "snapshot", "TEXT DEFAULT ''"),
            ("observations", "origin_observation_id", "INTEGER"),
        ),
        "inspection_rounds",
    ),
    (
        4,
        (
            "Issued-report hash/scope, training supersession, "
            "incident completion and annual-summary snapshot columns."
        ),
        (
            ("issued_reports", "payload_hash", "TEXT DEFAULT ''"),
            ("issued_reports", "scope", "TEXT DEFAULT ''"),
            ("training_records", "superseded_by", "TEXT DEFAULT ''"),
            ("incidents", "completed_by", "TEXT DEFAULT ''"),
            ("incidents", "completed_title", "TEXT DEFAULT ''"),
            ("incidents", "completed_phone", "TEXT DEFAULT ''"),
            ("incidents", "completed_date", "TEXT DEFAULT ''"),
            ("incidents", "amputation", "INTEGER NOT NULL DEFAULT 0"),
            ("incidents", "loss_of_eye", "INTEGER NOT NULL DEFAULT 0"),
            ("annual_summaries", "certified_snapshot", "TEXT DEFAULT ''"),
            ("annual_summaries", "change_reason", "TEXT DEFAULT ''"),
        ),
        "training_superseded_by",
    ),
    (
        5,
        "Near miss / hazard report link on corrective actions.",
        (("actions", "hazard_report_id", "INTEGER"),),
        None,
    ),
    (
        6,
        "Safety committee decision link on corrective actions.",
        (("actions", "committee_decision_id", "INTEGER"),),
        None,
    ),
    (
        7,
        "Emergency drill finding link on corrective actions.",
        (("actions", "drill_finding_id", "INTEGER"),),
        None,
    ),
    (
        8,
        "Exposure sample link on corrective actions.",
        (("actions", "exposure_sample_id", "INTEGER"),),
        None,
    ),
    (
        9,
        "Chemical container expiry date copied from the container.",
        (("chemicals", "container_expiry_date", "TEXT DEFAULT ''"),),
        None,
    ),
    (
        10,
        "Lone shift contact correction note.",
        (("lone_worker_shifts", "correction_note", "TEXT DEFAULT ''"),),
        None,
    ),
    (
        11,
        "Equipment inspection correction note.",
        (("equipment_inspections", "correction_note", "TEXT DEFAULT ''"),),
        None,
    ),
    (
        12,
        "Excavation inspection correction note.",
        (("excavation_inspections", "correction_note", "TEXT DEFAULT ''"),),
        None,
    ),
    (
        13,
        "First-aid check correction note.",
        (("first_aid_checks", "correction_note", "TEXT DEFAULT ''"),),
        None,
    ),
    (
        14,
        "Permit issuer correction note.",
        (("permits", "correction_note", "TEXT DEFAULT ''"),),
        None,
    ),
    (
        15,
        "Training trainer correction note.",
        (("training_records", "correction_note", "TEXT DEFAULT ''"),),
        None,
    ),
    (
        16,
        "Equipment item correction note.",
        (("equipment_items", "correction_note", "TEXT DEFAULT ''"),),
        None,
    ),
    (
        17,
        "Chemical correction note.",
        (("chemicals", "correction_note", "TEXT DEFAULT ''"),),
        None,
    ),
    (
        18,
        "Lockout/tagout standing transfer moment.",
        (("loto_entries", "transferred_at", "TEXT DEFAULT ''"),),
        None,
    ),
)

SCHEMA_VERSION = MIGRATIONS[-1][0]


def check_schema_version(conn: sqlite3.Connection) -> int:
    """Return the file's schema version, refusing a newer one by name.

    The caller owns the connection and must close it when this raises,
    so the refused file is not left locked.
    """
    current = int(conn.execute("PRAGMA user_version").fetchone()[0])
    if current > SCHEMA_VERSION:
        raise ValueError(
            f"this database is schema version {current}, newer than "
            f"this program's schema version {SCHEMA_VERSION}; it was "
            "not opened and nothing was changed. Use the newer "
            "program, or restore a backup made by this version"
        )
    return current


def _backfill_inspection_rounds(
    conn: sqlite3.Connection, added: set[tuple[str, str]]
) -> None:
    # Inspections recorded before review rounds existed are each
    # their own round.
    conn.execute("UPDATE inspections SET round_id=id WHERE round_id=0")


def _backfill_training_superseded_by(
    conn: sqlite3.Connection, added: set[tuple[str, str]]
) -> None:
    if ("training_records", "superseded_by") not in added:
        return
    # One-time backfill for databases recorded before retraining
    # superseded the old record: chain each worker+topic+standard
    # group by training date, latest stays active. Withdrawn
    # records neither supersede nor are superseded here.
    groups: dict[tuple[object, str, str], list[sqlite3.Row]] = {}
    for row in conn.execute(
        "SELECT record_id, worker_id, topic, standard, "
        "training_date FROM training_records "
        "WHERE withdrawn=0 ORDER BY training_date, id"
    ):
        key = (
            row["worker_id"],
            (row["topic"] or "").strip().lower(),
            (row["standard"] or "").strip().lower(),
        )
        groups.setdefault(key, []).append(row)
    for rows in groups.values():
        for old, new in itertools.pairwise(rows):
            if old["training_date"] < new["training_date"]:
                conn.execute(
                    "UPDATE training_records SET superseded_by=? WHERE record_id=?",
                    (new["record_id"], old["record_id"]),
                )


_BACKFILLS = {
    "inspection_rounds": _backfill_inspection_rounds,
    "training_superseded_by": _backfill_training_superseded_by,
}


def apply_migrations(conn: sqlite3.Connection, current: int) -> int:
    """Bring ``conn`` to SCHEMA_VERSION, one numbered step at a time.

    Each step runs in its own transaction and only then records its
    version, so an interrupted upgrade resumes at the last completed
    step.  Tables must already exist (the caller creates any missing
    ones first); a step only adds columns an older file lacks.
    """
    for version, _description, columns, backfill in MIGRATIONS:
        if current >= version:
            continue
        if conn.in_transaction:
            conn.commit()
        try:
            conn.execute("BEGIN IMMEDIATE")
            added = set()
            for table, column, decl in columns:
                existing = {
                    row[1] for row in conn.execute(f"PRAGMA table_info({table})")
                }
                if existing and column not in existing:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {decl}")
                    added.add((table, column))
            if backfill is not None:
                _BACKFILLS[backfill](conn, added)
            conn.execute(f"PRAGMA user_version = {version}")
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        current = version
    return current
