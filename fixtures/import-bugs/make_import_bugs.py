"""Regenerate the import-bug fixtures byte for byte and verify encodings.

Run: python3 make_import_bugs.py
Writes the fixture files next to this script, then checks: the
Windows-1256 file has no BOM, uses CRLF, fails strict UTF-8 decoding,
and decodes under cp1256 to exactly the expected UTF-8 reading; the
semicolon file parses to the same rows; the duplicate pair is
byte-identical. Prints sha256 of every fixture.
"""

import csv
import hashlib
import io
import pathlib

HERE = pathlib.Path(__file__).parent
HEADER = [
    "employee_id",
    "full_name",
    "job_title",
    "site",
    "hire_date",
    "date_of_birth",
    "sex",
    "employment_type",
    "day_to_day_supervised",
]

ARABIC_ROSTER = [
    HEADER,
    [
        "E201",
        "محمود عبد الرحمن",
        "نجار",
        "Riverside Tower",
        "2024-01-08",
        "1990-04-02",
        "M",
        "employee",
        "yes",
    ],
    [
        "E202",
        "سارة ناصر",
        "مهندسة سلامة",
        "North Depot",
        "2024-02-01",
        "1993-07-05",
        "F",
        "employee",
        "yes",
    ],
    [
        "E203",
        "يوسف إبراهيم",
        "حداد تسليح",
        "Riverside Tower",
        "2024-03-04",
        "1988-01-30",
        "M",
        "employee",
        "yes",
    ],
    [
        "E204",
        "منى الشاذلي",
        "مشرفة موقع",
        "North Depot",
        "2024-04-01",
        "1995-09-07",
        "F",
        "subcontractor",
        "yes",
    ],
]

ALL_INVALID = [
    HEADER,
    [
        "E231",
        "",
        "Carpenter",
        "Riverside Tower",
        "2024-01-08",
        "1990-04-02",
        "M",
        "employee",
        "yes",
    ],
    [
        "E232",
        "John Reed",
        "Laborer",
        "South Yard",
        "2024-03-04",
        "1992-06-04",
        "M",
        "employee",
        "yes",
    ],
    [
        "E233",
        "سارة عمر",
        "Engineer",
        "Riverside Tower",
        "2024-02-31",
        "1993-07-05",
        "F",
        "employee",
        "yes",
    ],
    [
        "E234",
        "Lena Fox",
        "Driver",
        "North Depot",
        "2024-04-01",
        "1995-09-07",
        "X",
        "employee",
        "yes",
    ],
    [
        "",
        "No Id",
        "Laborer",
        "Riverside Tower",
        "2024-05-06",
        "1996-10-08",
        "M",
        "employee",
        "yes",
    ],
    [
        "E235",
        "Volunteer Vic",
        "Laborer",
        "North Depot",
        "2024-06-03",
        "2000-12-10",
        "M",
        "volunteer",
        "yes",
    ],
]

EMPTY_CELLS = [
    HEADER,
    [
        "E211",
        "",
        "Carpenter",
        "Riverside Tower",
        "2024-01-08",
        "1990-04-02",
        "M",
        "employee",
        "yes",
    ],
    [
        "E212",
        "ليلى حسن",
        "Welder",
        "",
        "2024-02-01",
        "1991-05-03",
        "F",
        "employee",
        "yes",
    ],
    [
        "",
        "Omar Nasser",
        "Laborer",
        "North Depot",
        "2024-03-04",
        "1992-06-04",
        "M",
        "employee",
        "yes",
    ],
    [
        "E213",
        "كريم عادل",
        "Driver",
        "Riverside Tower",
        "2024-04-01",
        "1989-08-06",
        "M",
        "",
        "yes",
    ],
    [
        "E214",
        "هبة سامي",
        "Engineer",
        "North Depot",
        "2024-05-06",
        "1994-01-11",
        "F",
        "employee",
        "",
    ],
    [
        "E215",
        "   ",
        "Laborer",
        "Riverside Tower",
        "2024-06-03",
        "1996-10-08",
        "M",
        "employee",
        "yes",
    ],
    [
        "E216",
        "طارق منصور",
        "Steel fixer",
        "Riverside Tower",
        "2024-03-04",
        "1992-06-04",
        "",
        "employee",
        "yes",
    ],
]

DUPLICATE_ROSTER = [
    HEADER,
    [
        "E221",
        "حسن علي",
        "Carpenter",
        "Riverside Tower",
        "2024-01-08",
        "1990-04-02",
        "M",
        "employee",
        "yes",
    ],
    [
        "E222",
        "ريم سامح",
        "Engineer",
        "Riverside Tower",
        "2024-02-01",
        "1993-07-05",
        "F",
        "employee",
        "yes",
    ],
    [
        "E223",
        "Peter Novak",
        "Welder",
        "North Depot",
        "2024-03-04",
        "1988-01-30",
        "M",
        "employee",
        "yes",
    ],
]
# Same employee_ids, one name changed: identity must still reject it.
DUPLICATE_CHANGED = [row[:] for row in DUPLICATE_ROSTER]
DUPLICATE_CHANGED[1][1] = "حسن علي محمد"

DUPLICATE_HOURS = [
    ["employee_id", "site", "period_start", "period_end", "hours_worked"],
    ["E221", "Riverside Tower", "2026-01-01", "2026-01-31", "160"],
    ["E222", "Riverside Tower", "2026-01-01", "2026-01-31", "160"],
    ["E223", "North Depot", "2026-01-01", "2026-01-31", "160"],
]


def render(rows, delimiter=",", lineterminator="\r\n"):
    buf = io.StringIO(newline="")
    csv.writer(buf, delimiter=delimiter, lineterminator=lineterminator).writerows(rows)
    return buf.getvalue()


def write(name, data: bytes):
    (HERE / name).write_bytes(data)
    print(f"{name}  {len(data)} bytes  sha256={hashlib.sha256(data).hexdigest()}")


def main():
    arabic_text = render(ARABIC_ROSTER)  # CRLF, as Excel on Windows writes
    cp1256 = arabic_text.encode("cp1256")  # strict: raises if a char is lost
    write("roster-windows1256.csv", cp1256)
    write("roster-windows1256.expected-utf8.csv", arabic_text.encode("utf-8"))
    write("roster-semicolon.csv", render(ARABIC_ROSTER, delimiter=";").encode("utf-8"))
    write("roster-all-invalid.csv", render(ALL_INVALID).encode("utf-8"))
    write("roster-empty-cells.csv", render(EMPTY_CELLS).encode("utf-8"))
    dup = render(DUPLICATE_ROSTER).encode("utf-8")
    write("roster-duplicate-first.csv", dup)
    write("roster-duplicate-second.csv", dup)
    write("roster-duplicate-changed.csv", render(DUPLICATE_CHANGED).encode("utf-8"))
    hours = render(DUPLICATE_HOURS).encode("utf-8")
    write("hours-duplicate-first.csv", hours)
    write("hours-duplicate-second.csv", hours)

    # --- verification of the bytes just written ---
    raw = (HERE / "roster-windows1256.csv").read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), "must have no BOM"
    assert b"\r\n" in raw and raw.count(b"\n") == raw.count(b"\r\n"), "CRLF only"
    try:
        raw.decode("utf-8")  # strict
        raise AssertionError("cp1256 bytes must not decode as UTF-8")
    except UnicodeDecodeError:
        pass
    expected = (HERE / "roster-windows1256.expected-utf8.csv").read_bytes()
    assert raw.decode("cp1256") == expected.decode("utf-8"), (
        "names must survive exactly"
    )
    semi = (HERE / "roster-semicolon.csv").read_text("utf-8")
    assert list(csv.reader(io.StringIO(semi), delimiter=";")) == ARABIC_ROSTER
    for a, b in [
        ("roster-duplicate-first.csv", "roster-duplicate-second.csv"),
        ("hours-duplicate-first.csv", "hours-duplicate-second.csv"),
    ]:
        assert (HERE / a).read_bytes() == (HERE / b).read_bytes(), f"{a} != {b}"
    for name in [
        "roster-all-invalid.csv",
        "roster-empty-cells.csv",
        "roster-duplicate-changed.csv",
    ]:
        rows = list(csv.reader(io.StringIO((HERE / name).read_text("utf-8"))))
        assert all(len(r) == len(HEADER) for r in rows), name
    print("all encoding/identity checks passed")


if __name__ == "__main__":
    main()
