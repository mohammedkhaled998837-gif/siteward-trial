"""SQLite storage. One database file; photos/documents kept as blobs."""

import os
import sqlite3

from .store_migrations import (  # noqa: F401
    SCHEMA_VERSION,
    apply_migrations,
    check_schema_version,
)
from .store_schema_core import CORE_SCHEMA
from .store_schema_field import FIELD_SCHEMA
from .store_schema_operations import OPERATIONS_SCHEMA

SCHEMA = CORE_SCHEMA + OPERATIONS_SCHEMA + FIELD_SCHEMA


def connect(path: str) -> sqlite3.Connection:
    # The program never uses WAL, so a -wal file beside the
    # database is stale or foreign — left by a restore that
    # replaced only the main file, or by another tool. Opening
    # would silently checkpoint it into whatever database file
    # is there now, resurrecting records a restore meant to
    # replace. Refuse by name, touching nothing, until the
    # operator sets the -wal (and -shm) aside or restores them
    # together with the database they belong to.
    wal = path + "-wal"
    if path != ":memory:" and os.path.exists(wal) and os.path.getsize(wal):
        raise ValueError(
            f"a stale WAL file ({wal}) sits beside the database; "
            "Siteward never writes one, so it belongs to another "
            "copy or tool and opening would silently merge it into "
            "this database. Nothing was changed. Stop the program, "
            "move the -wal and -shm files aside (or restore them "
            "together with the database they came from), then start "
            "again."
        )
    conn = sqlite3.connect(path)
    try:
        conn.row_factory = sqlite3.Row
        # Refuse a newer database before applying any schema to it;
        # the except below closes the connection before the error
        # propagates, so the file is not left locked.
        current = check_schema_version(conn)
        # The program keeps one database file: never WAL. A database
        # switched to WAL elsewhere is checkpointed back to the
        # rollback journal here, so no -wal file stays beside it to
        # take over a copied-back restore later.
        conn.execute("PRAGMA journal_mode = DELETE")
        conn.execute("PRAGMA foreign_keys = ON")
        # A second window pressing a form while the first press is
        # still recording waits for that press to finish instead
        # of failing with "database is locked" after the default
        # five seconds; dispatch then refuses it by name.
        conn.execute("PRAGMA busy_timeout = 15000")
        conn.executescript(SCHEMA)
        apply_migrations(conn, current)
        # After migrations: an older applied_files table gains
        # reversed_date in step 2, and only then can this index
        # reference it.
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS applied_files_live "
            "ON applied_files(kind, content_hash) "
            "WHERE reversed_date=''"
        )
        conn.commit()
    except BaseException:
        conn.close()
        raise
    return conn


from .store_settings import *  # noqa
from .store_imports import *  # noqa
from .store_cases import *  # noqa
from .store_reports import *  # noqa
