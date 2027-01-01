# Siteward — Run it

## Run it

Python 3.10 or newer. One runtime dependency, `structlog` (pinned in
`requirements.lock`), for structured JSON logs; install with
`pip install .` or `pip install -r requirements.lock`.

```sh
python3 -m siteward
# Siteward at http://127.0.0.1:8761/ (database: siteward.db)
```

On Windows, from a fresh checkout:

```bat
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.lock
.venv\Scripts\python -m siteward
```

Environment overrides: `SITEWARD_PORT` (default `8761`),
`SITEWARD_HOST` (default `127.0.0.1`), `SITEWARD_DB` (default
`siteward.db`, a SQLite file; photos and evidence documents are stored in
it). An override that is not usable as typed — a port that is not plain
digits 0–65535, an empty host, database or error-log value, or a control
character in any of them — refuses startup by name, creating nothing,
instead of starting somewhere else or dying with a traceback; a port
already in use is refused by name the same way. The screen is local: any request whose Host header is not a local
host (127.0.0.1, localhost, or ::1, in any case) is refused with a
named 403 before anything is read or saved, so a DNS-rebinding page
cannot read worker names or reports; POSTs from a foreign Origin are
rejected, and every form carries a CSRF token validated server-side.
A field submitted more than once with different values is refused
naming the field, with nothing saved, whichever encoding carried
it — neither value is silently kept over the other.
Every form carries a one-time submit token: resubmitting the same
page (refresh, back button, double click) is refused by name as
already submitted and records nothing a second time; a freshly
loaded page records normally. A list that shows only the latest
entries (import batches, issued reports, corrections, hours) says
how many of how many it is showing.
Unexpected errors are appended to a local error log (`siteward.db.error.log`
beside the database, or `SITEWARD_ERROR_LOG`)
with the method, path and traceback; query strings and form fields
are not logged, and recorded worker/injured-person names are
redacted from the log. The screen itself only says nothing was
saved. Error reporting to Sentry is off unless the owner
installs the `sentry` extra and sets `SENTRY_DSN`; then only
that same sanitized text is sent, with no local variables, no
form data and no names. The operator also gets structured JSON logs on stderr: one
`request_completed` line per request (method, path with record ids
redacted, status, duration) and an `unexpected_error` line when a
request fails; query strings, form fields and recorded names are
never in them.

**Backup:** everything — records, photos, evidence — is in the one
SQLite database file (`siteward.db` unless `SITEWARD_DB` says
otherwise). The program never uses WAL, so there is no `-wal` file
to copy with it. Copy that file to back up. To restore: stop the
program first (on Windows the running program holds the file
locked, so copying over it fails or half-applies), copy the backup
back, and if a `siteward.db-wal` or `siteward.db-shm` file is
sitting beside it from some other tool, move those aside too — a
stale `-wal` left beside a restored database can silently take it
over, so the program refuses by name, changing nothing, while one
is there. Only then start the program again. Keep copies somewhere
other than this computer,
and take one before month-end issuing. Restoring replaces the current
records with the copy's, so keep the replaced file until you have
checked the restored one on screen. If the database file is
corrupt or not a Siteward database at all, the program refuses
it by name at startup (and on screen if the file is swapped
while it runs), changes nothing in the file, and leaves it
unlocked so it can be set aside and a backup restored.

The example files in `fixtures/` walk the safety manager's day with
their own sites and numbers: run them against a separate database (`SITEWARD_DB=example.db
python3 -m siteward`), never the database
from the quick start above — importing the example roster and hours
into your real records would mix the example figures into your
rates, and the settings the walkthrough chooses are its own.

Tests:

```sh
python3 -m unittest discover -s tests
```

`.env.example` lists every `SITEWARD_*` variable the program reads,
with the defaults shown. `GET /healthz` answers `ok` (and nothing
else) when the program can open its database, for a container or
supervisor health check; it shows no record data and still refuses
a non-local Host. `GET /metrics` answers in Prometheus text format
with this process's own counters — requests by method and status,
unexpected errors, request duration, uptime — and no record data;
the same local-Host refusal applies. The `Dockerfile` builds the same program as a
non-root user with the database on a `/data` volume and a
health check against `/healthz`:

```sh
docker build -t siteward .
docker run --rm -p 127.0.0.1:8761:8761 -v siteward-data:/data siteward
```

`docker-compose.yml` runs the same container with the same
loopback-only published port (`127.0.0.1:8761:8761`) and the same
named volume: `docker compose up --build`.

Dependencies are locked where a reader expects them:
`requirements.lock` pins the one runtime dependency (`structlog`,
for the structured logs), `uv.lock` is the same
resolution generated by uv from `pyproject.toml` (CI runs
`uv lock --check` so it cannot drift from the declared pins), and
`requirements-dev.lock` pins every
development tool (lint, format, type check, duplication, coverage,
audit) to an exact version; CI installs from that lockfile and
audits it.
