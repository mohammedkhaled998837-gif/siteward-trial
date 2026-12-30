"""Schema versioning: a database from a newer release is refused by
name with the connection closed (the file is not left locked), and a
database from before versioning migrates stepwise, idempotently, with
its data preserved."""

import os
import sqlite3
import tempfile
import unittest

from siteward import store


def user_version(path):
    conn = sqlite3.connect(path)
    try:
        return conn.execute("PRAGMA user_version").fetchone()[0]
    finally:
        conn.close()


def columns(path, table):
    conn = sqlite3.connect(path)
    try:
        return [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]
    finally:
        conn.close()


class SchemaVersion846(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="schema846-")
        self.db = os.path.join(self.dir, "siteward846.db")

    def test_fresh_database_records_current_version(self):
        conn = store.connect(self.db)
        conn.execute("INSERT INTO sites (name) VALUES ('Pier846')")
        conn.commit()
        conn.close()
        self.assertGreater(store.SCHEMA_VERSION, 0)
        self.assertEqual(user_version(self.db), store.SCHEMA_VERSION)
        # Re-opening is a no-op and keeps the data.
        conn = store.connect(self.db)
        try:
            self.assertEqual(
                conn.execute("SELECT name FROM sites").fetchone()[0], "Pier846"
            )
            self.assertEqual(
                conn.execute("PRAGMA user_version").fetchone()[0], store.SCHEMA_VERSION
            )
        finally:
            conn.close()

    def test_pre_versioning_database_migrates_preserving_data(self):
        raw = sqlite3.connect(self.db)
        raw.executescript("""
        CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE sites (id INTEGER PRIMARY KEY,
          name TEXT NOT NULL UNIQUE);
        CREATE TABLE workers (id INTEGER PRIMARY KEY,
          employee_id TEXT NOT NULL UNIQUE, full_name TEXT NOT NULL,
          site_id INTEGER REFERENCES sites(id));
        CREATE TABLE inspections (id INTEGER PRIMARY KEY,
          site_id INTEGER NOT NULL REFERENCES sites(id),
          inspection_date TEXT NOT NULL, inspector TEXT NOT NULL);
        CREATE TABLE observations (id INTEGER PRIMARY KEY,
          site_id INTEGER NOT NULL REFERENCES sites(id),
          observed_date TEXT NOT NULL, description TEXT NOT NULL);
        CREATE TABLE incidents (id INTEGER PRIMARY KEY,
          employee_name TEXT NOT NULL,
          site_id INTEGER NOT NULL REFERENCES sites(id),
          incident_date TEXT NOT NULL, description TEXT NOT NULL);
        CREATE TABLE pending_imports (id INTEGER PRIMARY KEY,
          kind TEXT NOT NULL, content TEXT NOT NULL,
          created_date TEXT NOT NULL);
        CREATE TABLE applied_files (id INTEGER PRIMARY KEY,
          kind TEXT NOT NULL, content_hash TEXT NOT NULL,
          applied_date TEXT NOT NULL, rows_imported INTEGER NOT NULL);
        CREATE TABLE issued_reports (id INTEGER PRIMARY KEY,
          kind TEXT NOT NULL, period_start TEXT NOT NULL,
          period_end TEXT NOT NULL, issued_by TEXT NOT NULL,
          issued_date TEXT NOT NULL, payload TEXT NOT NULL);
        CREATE TABLE training_records (id INTEGER PRIMARY KEY,
          record_id TEXT NOT NULL UNIQUE, worker_id TEXT NOT NULL,
          topic TEXT DEFAULT '', standard TEXT DEFAULT '',
          training_date TEXT NOT NULL,
          expiry_kind TEXT NOT NULL DEFAULT 'none',
          withdrawn INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE annual_summaries (id INTEGER PRIMARY KEY,
          site_id INTEGER NOT NULL REFERENCES sites(id),
          year INTEGER NOT NULL, UNIQUE(site_id, year));
        INSERT INTO settings VALUES ('company_name', 'Harbour846');
        INSERT INTO sites (id, name) VALUES (1, 'Pier846');
        INSERT INTO workers (id, employee_id, full_name, site_id)
          VALUES (1, 'E846', 'Worker846', 1);
        INSERT INTO inspections (id, site_id, inspection_date, inspector)
          VALUES (7, 1, '2046-01-05', 'Insp846');
        INSERT INTO training_records
          (record_id, worker_id, topic, standard, training_date)
          VALUES ('T846-OLD', 'E846', 'Crane846', '1926.1427',
                  '2045-01-05'),
                 ('T846-NEW', 'E846', 'Crane846', '1926.1427',
                  '2046-01-05');
        """)
        raw.commit()
        raw.close()
        self.assertEqual(user_version(self.db), 0)

        conn = store.connect(self.db)
        try:
            self.assertEqual(
                conn.execute(
                    "SELECT value FROM settings WHERE key='company_name'"
                ).fetchone()[0],
                "Harbour846",
            )
            self.assertEqual(
                conn.execute("SELECT full_name FROM workers").fetchone()[0], "Worker846"
            )
            # Backfills that used to run on every open still happen
            # for a pre-versioning file.
            self.assertEqual(
                conn.execute("SELECT round_id FROM inspections WHERE id=7").fetchone()[
                    0
                ],
                7,
            )
            self.assertEqual(
                conn.execute(
                    "SELECT superseded_by FROM training_records "
                    "WHERE record_id='T846-OLD'"
                ).fetchone()[0],
                "T846-NEW",
            )
        finally:
            conn.close()
        self.assertEqual(user_version(self.db), store.SCHEMA_VERSION)
        for table, col in (
            ("workers", "day_to_day_supervised"),
            ("workers", "company_id"),
            ("pending_imports", "content_hash"),
            ("pending_imports", "delimiter"),
            ("applied_files", "reversal"),
            ("applied_files", "reversed_date"),
            ("inspections", "withdrawn"),
            ("inspections", "snapshot"),
            ("observations", "origin_observation_id"),
            ("incidents", "withdraw_reason"),
            ("incidents", "completed_by"),
            ("incidents", "amputation"),
            ("sites", "opened_date"),
            ("sites", "closed_date"),
            ("issued_reports", "payload_hash"),
            ("issued_reports", "scope"),
            ("training_records", "superseded_by"),
            ("annual_summaries", "certified_snapshot"),
            ("annual_summaries", "change_reason"),
        ):
            self.assertIn(col, columns(self.db, table), f"{table}.{col}")
        # Second open: idempotent, nothing moves.
        conn = store.connect(self.db)
        conn.close()
        self.assertEqual(user_version(self.db), store.SCHEMA_VERSION)

    def test_newer_database_refused_by_name_and_file_not_locked(self):
        raw = sqlite3.connect(self.db)
        raw.execute("CREATE TABLE future_marker (note TEXT)")
        raw.execute("INSERT INTO future_marker VALUES ('keep846')")
        raw.execute("PRAGMA user_version = 999846")
        raw.commit()
        raw.close()

        with self.assertRaises(ValueError) as caught:
            store.connect(self.db)
        message = str(caught.exception)
        self.assertIn("999846", message)
        self.assertIn(str(store.SCHEMA_VERSION), message)
        self.assertIn("newer", message)
        # Nothing was applied to the newer file.
        self.assertEqual(user_version(self.db), 999846)
        self.assertEqual(columns(self.db, "sites"), [])
        conn = sqlite3.connect(self.db)
        try:
            self.assertEqual(
                conn.execute("SELECT note FROM future_marker").fetchone()[0], "keep846"
            )
        finally:
            conn.close()
        # The refused connection is closed: no descriptor in this
        # process still holds the file, and it renames and deletes.
        if os.path.isdir("/proc/self/fd"):
            held = []
            for fd in os.listdir("/proc/self/fd"):
                try:
                    target = os.readlink(os.path.join("/proc/self/fd", fd))
                except OSError:
                    continue
                if target == self.db:
                    held.append(fd)
            self.assertEqual(held, [])
        renamed = os.path.join(self.dir, "renamed846.db")
        os.rename(self.db, renamed)
        os.remove(renamed)
        self.assertFalse(os.path.exists(renamed))


if __name__ == "__main__":
    unittest.main()
