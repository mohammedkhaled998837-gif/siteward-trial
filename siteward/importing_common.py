"""Identity, date and CSV-reading helpers shared by the import parsers."""

import csv
import io
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from datetime import date, datetime
from functools import lru_cache

SLASH_FORMATS = {"DMY": "%d/%m/%Y", "MDY": "%m/%d/%Y"}

# A parsed import row: the source line number plus text fields.
ImportRow = dict[str, str | int]


def text_field(row: ImportRow, key: str) -> str:
    """A text field of a parsed row; only ``line`` is a number."""
    value = row.get(key, "")
    return value if isinstance(value, str) else ""


@lru_cache(maxsize=65536)
def canonical_id(value: str | None) -> str:
    """Stored spelling of an identity: NFC, invisible format
    characters (Unicode category Cf: zero-width space/joiner,
    word joiner, soft hyphen, bidi marks, BOM) removed, and every
    whitespace run -- space, tab, no-break space, doubles --
    collapsed to one space, ends trimmed.

    Case is kept as first entered; identity_key decides sameness.
    """
    cleaned = "".join(
        ch
        for ch in unicodedata.normalize("NFC", value or "")
        if unicodedata.category(ch) != "Cf"
    )
    return " ".join(cleaned.split())


@lru_cache(maxsize=65536)
def identity_key(value: str | None) -> str:
    """One identity, one key: NFC/NFD, case, invisible-format and
    whitespace variants of a name or ID are the same record, never
    two splitting its history."""
    return canonical_id(value).casefold()


def ended_by_key(
    worker_company_ended: Mapping[str, tuple[str, str]] | None,
) -> dict[str, tuple[str, str]]:
    """employee_id -> (company name, ended date) for workers whose
    company's engagement has ended, keyed by identity."""
    out: dict[str, tuple[str, str]] = {}
    for emp_id, pair in (worker_company_ended or {}).items():
        company, ended = pair
        if ended:
            out[identity_key(emp_id)] = (company, str(ended))
    return out


def _identity_map(ids: Iterable[str]) -> tuple[dict[str, str], set[str]]:
    """key -> stored spelling, plus keys already split in the data."""
    by_key: dict[str, str] = {}
    ambiguous: set[str] = set()
    for stored in ids:
        key = identity_key(stored)
        if key in by_key and by_key[key] != stored:
            ambiguous.add(key)
        else:
            by_key[key] = stored
    return by_key, ambiguous


def _site_identity_map(
    site_names: Iterable[str],
) -> tuple[dict[str, str], set[str]]:
    """Site identity, not spelling: case/format/whitespace/NFD variants in
    an import file are the stored establishment, never a second
    one splitting its log and rates. Keys already split in the
    stored data are ambiguous and refused, never guessed."""
    by_key: dict[str, str] = {}
    ambiguous: set[str] = set()
    for stored in site_names:
        key = identity_key(stored.strip())
        if key in by_key and by_key[key] != stored:
            ambiguous.add(key)
        else:
            by_key[key] = stored
    return by_key, ambiguous


def _resolve_site(
    raw_site: str | None,
    site_by_key: dict[str, str],
    site_ambiguous: set[str],
    line: int,
    missing_suffix: str,
) -> tuple[str, str | None]:
    """(stored site name, error or None) for an import row's site.

    Identity variants resolve to the stored establishment;
    ambiguous stored spellings and unknown sites are refused by
    name, never guessed.
    """
    if not raw_site:
        return "", None
    site_key = identity_key(raw_site.strip())
    if site_key in site_ambiguous:
        return "", (
            f"Line {line}: site '{raw_site}' matches more "
            "than one site already recorded under variant "
            "spellings — correct the duplicate sites on the "
            "Sites screen first; nothing was guessed."
        )
    if site_key in site_by_key:
        return site_by_key[site_key], None
    return "", (
        f"Line {line}: site '{raw_site}' is not a site you have created{missing_suffix}"
    )


@lru_cache(maxsize=65536)
def parse_date(value: str | None, slash_format: str | None) -> date | None:
    """Return a date, or None. ISO always; slash only as chosen."""
    value = (value or "").strip()
    if not value:
        return None
    # Fast path for the common ISO spelling; strptime below keeps
    # accepting the looser forms it always accepted.
    if len(value) == 10 and value[4] == "-" and value[7] == "-":
        try:
            return date.fromisoformat(value)
        except ValueError:
            return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        pass
    fmt = SLASH_FORMATS.get(slash_format or "")
    if fmt and "/" in value:
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            return None
    return None


class CsvReadError(csv.Error):
    """A csv.Error carrying the physical line it stopped at."""

    line_num: int


def csv_records(text: str, delimiter: str = ",") -> list[tuple[int, list[str]]]:
    """CSV records as (physical start line, cells), NUL included.

    Python 3.10's csv reader refuses a whole file containing a
    NUL byte with one generic error, so the character is checked
    here, before the reader: it travels through the reader as a
    sentinel character absent from the file and is restored in
    the cells, where ``nul_errors`` (or the parsers' own guards)
    can refuse it naming the line and field on every Python.
    """
    sentinel = next(
        chr(code) for code in range(0xE000, 0x110000) if chr(code) not in text
    )
    reader = csv.reader(
        io.StringIO(text.replace("\x00", sentinel)), delimiter=delimiter
    )
    records: list[tuple[int, list[str]]] = []
    previous_line = 0
    try:
        for cells in reader:
            records.append(
                (
                    previous_line + 1,
                    [cell.replace(sentinel, "\x00") for cell in cells],
                )
            )
            previous_line = reader.line_num
    except csv.Error as exc:
        error = CsvReadError(str(exc))
        error.line_num = reader.line_num
        raise error from exc
    return records


def nul_errors(
    records: list[tuple[int, list[str]]],
    columns: Sequence[str] | None = None,
    ending: str = "nothing was imported from this row",
) -> list[str]:
    """One error per cell holding a NUL, naming line and field."""
    header = records[0][1] if records else []
    errors: list[str] = []
    for line, cells in records:
        for i, cell in enumerate(cells):
            if "\x00" not in cell:
                continue
            if columns is not None and i < len(columns):
                field = columns[i]
            elif line != (records[0][0] if records else 0) and i < len(header):
                field = header[i].strip() or f"column {i + 1}"
            else:
                field = f"column {i + 1}"
            errors.append(
                f"Line {line}: {field} contains the control "
                f"character U+0000, which is not text — {ending}."
            )
    return errors


def _read(
    text: str,
) -> tuple[list[str] | None, list[tuple[int, dict[str, str]]], list[str], str, int]:
    """Return (headers, rows, errors, delimiter, header_line).

    The delimiter is detected from the header line (semicolon files from
    European Excel locales are read correctly) and reported to the user.
    A row of empty cells is a row with missing required fields, never
    silently skipped; only a truly blank line is skipped. Line numbers
    are physical file lines: blank lines before the header or between
    rows and quoted fields spanning several lines must not shift the
    line an error names.
    """
    text = text.lstrip("\ufeff")
    header_line_no = next(
        (i for i, ln in enumerate(text.splitlines(), start=1) if ln.strip()), 1
    )
    header_line = next((ln for ln in text.splitlines() if ln.strip()), "")
    delimiter = ";" if header_line.count(";") > header_line.count(",") else ","
    if "|" in header_line:
        return (
            None,
            [],
            [
                (
                    f"Line {header_line_no}: unsupported delimiter: the header "
                    "is separated by pipe (|), which Siteward does not read. "
                    "Save the file with a comma (,) or semicolon (;) delimiter "
                    "and import it again; 0 imported."
                )
            ],
            delimiter,
            header_line_no,
        )
    try:
        records = csv_records(text, delimiter)
    except csv.Error as exc:
        return (
            None,
            [],
            [
                (
                    f"Line {getattr(exc, 'line_num', header_line_no)}: "
                    "the file could not be read as "
                    f"CSV ({exc}). A single field may be at most "
                    f"{csv.field_size_limit()} characters; nothing was "
                    "imported from this file."
                )
            ],
            delimiter,
            header_line_no,
        )
    records = [
        (line, cells)
        for line, cells in records
        if cells and not (len(cells) == 1 and not cells[0].strip())
    ]
    if not records or not any(cell.strip() for cell in records[0][1]):
        return (
            None,
            [],
            ["Line 1: the file is empty — no header row."],
            delimiter,
            header_line_no,
        )
    header_line_no, header_cells = records[0]
    headers = [h.strip() for h in header_cells]

    def edge_control(cell: str) -> str | None:
        # A whitespace control character (VT, FF, NEL and kin) at
        # either end of a cell is removed by the strip below, so
        # the parsers' control-character guards would never see
        # it and the value would import as its clean spelling.
        # Refuse it by name here, where the raw cell still exists;
        # tab and CR/LF are ordinary whitespace and stay allowed.
        edges = cell[: len(cell) - len(cell.lstrip())] + cell[len(cell.rstrip()) :]
        for ch in edges:
            if ch not in "\t\r\n" and unicodedata.category(ch) == "Cc":
                return ch
        return None

    for i, cell in enumerate(header_cells):
        if "\x00" in cell:
            return (
                None,
                [],
                [
                    (
                        f"Line {header_line_no}: column {i + 1} header "
                        "contains the control character U+0000, which "
                        "is not text — remove it and import again; "
                        "0 imported."
                    )
                ],
                delimiter,
                header_line_no,
            )
        bad = edge_control(cell)
        if bad is not None:
            return (
                None,
                [],
                [
                    (
                        f"Line {header_line_no}: column {i + 1} header "
                        f"contains the control character "
                        f"U+{ord(bad):04X} at its edge, which is not "
                        "text — remove it and import again; 0 imported."
                    )
                ],
                delimiter,
                header_line_no,
            )
    rows: list[tuple[int, dict[str, str]]] = []
    errors: list[str] = []
    for index, cells in records[1:]:
        poisoned = False
        for i, cell in enumerate(cells):
            if "\x00" in cell:
                column = headers[i] if i < len(headers) else f"column {i + 1}"
                errors.append(
                    f"Line {index}: {column} contains the control "
                    "character U+0000, which is not text — nothing "
                    "was imported from this row."
                )
                poisoned = True
                continue
            bad = edge_control(cell)
            if bad is not None:
                column = headers[i] if i < len(headers) else f"column {i + 1}"
                errors.append(
                    f"Line {index}: {column} contains the control "
                    f"character U+{ord(bad):04X} at its edge, which "
                    "is not text — nothing was imported from this row."
                )
                poisoned = True
        if poisoned:
            continue
        row: dict[str, str] = {}
        for i, header in enumerate(headers):
            row[header] = cells[i].strip() if i < len(cells) else ""
        if len(cells) > len(headers):
            row["__extra__"] = str(len(cells) - len(headers))
        rows.append((index, row))
    return headers, rows, errors, delimiter, header_line_no


def _check_headers(
    headers: list[str],
    required: Sequence[str],
    errors: list[str],
    known: Sequence[str] | None = None,
    header_line: int = 1,
) -> bool:
    missing = [c for c in required if c not in headers]
    if missing:
        errors.append(
            f"Line {header_line}: missing column(s): "
            + ", ".join(missing)
            + ". Expected columns: "
            + ", ".join(required)
            + "."
        )
    known = known if known is not None else required
    unknown = [h for h in headers if h and h not in known]
    if unknown:
        errors.append(
            f"Line {header_line}: unknown column(s): "
            + ", ".join(unknown)
            + " — Siteward does not read them, so their values would be "
            "lost. Remove them or rename them to a known column: "
            + ", ".join(known)
            + "."
        )
    duplicates = sorted({h for h in headers if h and headers.count(h) > 1})
    if duplicates:
        # A repeated column has two values and no rule says which one
        # is the record's; keeping either would silently discard the
        # other, so the whole file imports nothing until the header
        # names each column once.
        errors.append(
            f"Line {header_line}: duplicated column(s): "
            + ", ".join(duplicates)
            + " — each column may appear once; 0 imported."
        )
    return not missing and not duplicates
