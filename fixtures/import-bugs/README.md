# Import-bug fixtures

Files for six import/form failures that must not happen, because each
would silently corrupt or double-count safety records. Failure 4
(foreign Origin/Host POST, form token) is an HTTP behaviour — no file
can test it; it belongs in the HTTP tests. The other five each have a
file here.

Setup for every file: sites `Riverside Tower` and `North Depot` exist.
All dates are ISO, so the date-format choice cannot interfere. Roster
columns are the same as `../clean/roster.csv`. Employee ids are
distinct per file (E201–E235) so files can be tried independently.
`make_import_bugs.py` regenerates every file byte for byte and verifies
the encodings; run it after any checkout that might have converted line
endings, and compare sha256 below — the Windows-1256 file in particular
must be committed and checked out as-is, or it stops being the file
Excel on Windows produces.

## Failure 1 — Arabic CSV from Excel on Windows (Windows-1256)

### `roster-windows1256.csv` — 429 bytes, sha256 `60d931f1a536979e2a8bc151a04e2aec4613efd96833bd970d4deca35c3b40f7`

Exactly what Excel on Windows saves for "CSV (Comma delimited)":
Windows-1256 bytes, **no BOM**, CRLF line endings. Arabic names and job
titles: Mahmoud Abdel Rahman (carpenter), Sara Nasser (safety engineer),
Youssef Ibrahim (rebar fixer), Mona El-Shazly (site supervisor).
The bytes do not decode as strict UTF-8 (verified).

Expected:

- User chooses **Windows-1256** encoding → the 4 workers import with
  names and job titles exactly as above, character for character.
  `roster-windows1256.expected-utf8.csv` (505 bytes, sha256
  `ddb70cae48a67e6183ae618895e5d21875312d5af4fcbe6160b5f6698a8a0b93`)
  is that exact reading in UTF-8; decoding the cp1256 file must equal
  it exactly.
- User chooses **UTF-8** (the wrong choice) → the file is **rejected**
  with a message naming the encoding problem. It must not import with
  names deleted, blanked, or replaced by `�`, and must not say success.
  Zero workers imported, and the result says so.
- No encoding choice offered / silent guessing that loses a character
  is the failure itself.

## Failure 6 — semicolon-delimited file

### `roster-semicolon.csv` — 505 bytes, sha256 `4d36ee17e4d0934faae52770528a0fa445f8a85ae766421e07ff084b1cb6a76b`

The same 4 workers as the expected reading above, UTF-8, CRLF, fields
separated by `;` (what Excel writes in locales where comma is the
decimal separator).

Expected: either the program reads it correctly — delimiter detected
and shown to the user, 4 workers with exact Arabic names — or it
rejects it with a message that **names the delimiter as wrong**
(e.g. "expected comma-separated; this file looks semicolon-separated").
An incomprehensible error, a one-column import, or a success message
with mangled rows is the bug.

## Failure 5 — all-invalid file reported "applied"

### `roster-all-invalid.csv` — 548 bytes, sha256 `c0d36a849bf5b17cc3c5c8ea31d6da33c6f80353fff145c94fed057f7ab8051a`

UTF-8, CRLF. Every data row has exactly one error; there is no valid
row:

| line | error |
| --- | --- |
| 2 | `full_name` is empty |
| 3 | unknown site `South Yard` |
| 4 | `hire_date` 2024-02-31 is not a calendar date |
| 5 | `sex` value `X` is not `M`, `F`, or blank |
| 6 | `employee_id` is empty |
| 7 | `employment_type` `volunteer` is not `employee` or `subcontractor` |

Expected: all six errors reported at once with line numbers, **0
workers imported**, and the result states plainly that nothing was
imported. The words "applied" / "success" (or any equivalent) anywhere
in the result is the bug.

## Failure 3 — empty cell filled by a program value

### `roster-empty-cells.csv` — 626 bytes, sha256 `c9197754dea3499718f3459f13ea815af4203e8d833aa9fe5953fc2b23162907`

UTF-8, CRLF. One empty required cell per row, plus one valid row:

| line | empty required cell |
| --- | --- |
| 2 | `full_name` |
| 3 | `site` |
| 4 | `employee_id` |
| 5 | `employment_type` — must not be filled with `employee` |
| 6 | `day_to_day_supervised` — must not be filled with `yes` or `no` |
| 7 | `full_name` is spaces only — empty, not a name |
| 8 | valid row (E216 Tarek Mansour); `sex` blank is allowed and must stay blank, not be filled |

Expected: errors for lines 2–7 all at once, each naming the line and
the empty field; no value invented for any empty cell. Line 8 imports
only if the user explicitly confirms importing valid rows after seeing
the errors (the standing import rule); otherwise nothing imports and
the result says so.

## Failure 2 — same file applied twice

The roster format carries no batch/document number, so identity is the
file content hash plus `employee_id` uniqueness; both are exercised.

### `roster-duplicate-first.csv` / `roster-duplicate-second.csv` — 345 bytes each, sha256 `020c927fdca7e5551a3966e46ff1351317f24ce8511238ce444f2046ebb972c2` (byte-identical)

3 workers (E221 Hassan Ali, E222 Reem Sameh, E223 Peter Novak).
Expected: first import adds 3 workers. Importing the second file —
same bytes, different filename — is **rejected as already applied**
(message says so), worker count stays 3, no record changes.

### `roster-duplicate-changed.csv` — 354 bytes, sha256 `acc6383f5ca8bd65f84ae77da03bb649345bac8a6f8f615ca8035a5c6f7add26`

Same `employee_id`s E221–E223, different content (E221's name is now
Hassan Ali Mohamed), so the content hash differs. This is not failure 2 (the *same file* applied twice): it is an
updated roster.
Expected after the first file: applied as an announced roster update
by `employee_id` — "0 added, 1 updated, 2 unchanged" with its batch
number — count stays 3, E221's stored name becomes Hassan Ali Mohamed,
and reversing that batch from the screen restores Hassan Ali. Nothing
doubles and nothing is overwritten silently; rejecting every known
`employee_id` would make roster updates impossible.

### `hours-duplicate-first.csv` / `hours-duplicate-second.csv` — 195 bytes each, sha256 `a459387576ac9ff16c265f12be054854422b6a78743f4a61409d08073a0ebdd1` (byte-identical)

January 2026 hours for E221–E223, 160 each, total **480**.
Expected after importing the duplicate roster once: first hours import
totals 480. Importing the second, identical file is rejected as
already applied; the total stays **480, never 960** — doubled hours
would halve every incidence rate, which is the same double-charging
bug in safety numbers.
