# Security

Siteward is a local program: it binds to 127.0.0.1 by default,
rejects POSTs from a foreign Origin or Host, and validates a CSRF
token on every form server-side. Records, photos and evidence live
in one local SQLite file; back that file up somewhere other than
this computer.

Unexpected errors are appended to a local error log beside the
database. Query strings and form fields are not logged, and
recorded worker/injured-person names are redacted from the log.

## Reporting a vulnerability

Please report security problems privately to the maintainer through
the repository's private vulnerability reporting channel if one is
enabled, or by direct contact with the maintainer. Do not open a
public issue with details that would let someone else exploit a
running copy before a fix is available. Include the version or
commit, what you did, and what happened; do not include real
injured-person records.
