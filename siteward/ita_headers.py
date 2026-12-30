"""Official OSHA ITA CSV template headers, recorded from OSHA's own files.

Retrieved 2026-12-29 from osha.gov:

- 300A summary template (header row only):
  https://www.osha.gov/injuryreporting/osha_ita_summary_data_csv_template-revised.csv
  Sample with the identical header row:
  https://www.osha.gov/injuryreporting/osha_ita_summary_data_csv_sample_data-revised.csv
- 300/301 case detail template (header row only):
  https://www.osha.gov/sites/default/files/ita_template_form_300-301_csv_data.csv
  Sample with the identical header row:
  https://www.osha.gov/sites/default/files/ita_sample_form_300-301_csv_data.csv
- Field rules: ITA CSV Upload Requirements, LAST UPDATE: DECEMBER 2026:
  https://www.osha.gov/sites/default/files/osha_ita_csv_specifications.pdf

KNOWN DISCREPANCY (the reason this module exists): the December 2026
specification names 300A column 2 ``ein_number``. OSHA's official template and sample
files name it ``ein``. Every other 300A column (28 total) and every
300/301 column (24 total) matches the specification lists
exactly, in name and order. An exporter must write the template header
(``ein``), not the specification's spelling; compare_header() below
reports ``ein_number`` as a difference so this cannot slip through.

Re-retrieve the four files above and re-check these tuples before each
year-end release; OSHA can revise the templates without revising the
specification, or the other way round.
"""

from collections import Counter
from collections.abc import Sequence

RETRIEVED = "2026-12-29"

TEMPLATE_300A_URL = (
    "https://www.osha.gov/injuryreporting/"
    "osha_ita_summary_data_csv_template-revised.csv"
)
SAMPLE_300A_URL = (
    "https://www.osha.gov/injuryreporting/"
    "osha_ita_summary_data_csv_sample_data-revised.csv"
)
TEMPLATE_300_301_URL = (
    "https://www.osha.gov/sites/default/files/ita_template_form_300-301_csv_data.csv"
)
SAMPLE_300_301_URL = (
    "https://www.osha.gov/sites/default/files/ita_sample_form_300-301_csv_data.csv"
)
SPECIFICATION_URL = (
    "https://www.osha.gov/sites/default/files/osha_ita_csv_specifications.pdf"
)

# Exact header row of OSHA's official 300A template file (28 columns).
OFFICIAL_300A_HEADER = (
    "establishment_name",
    "ein",  # specification says "ein_number" -- see module docstring
    "company_name",
    "street_address",
    "city",
    "state",
    "zip",
    "naics_code",
    "industry_description",
    "size",
    "establishment_type",
    "year_filing_for",
    "annual_average_employees",
    "total_hours_worked",
    "no_injuries_illnesses",
    "total_deaths",
    "total_dafw_cases",
    "total_djtr_cases",
    "total_other_cases",
    "total_dafw_days",
    "total_djtr_days",
    "total_injuries",
    "total_skin_disorders",
    "total_respiratory_conditions",
    "total_poisonings",
    "total_hearing_loss",
    "total_other_illnesses",
    "change_reason",
)

# Exact header row of OSHA's official 300/301 template file (24 columns).
OFFICIAL_300_301_HEADER = (
    "establishment_name",
    "year_of_filing",
    "case_number",
    "job_title",
    "date_of_incident",
    "incident_location",
    "incident_description",
    "incident_outcome",
    "dafw_num_away",
    "djtr_num_tr",
    "type_of_incident",
    "date_of_birth",
    "date_of_hire",
    "sex",
    "treatment_facility_type",
    "treatment_in_patient",
    "time_started_work",
    "time_of_incident",
    "time_unknown",
    "nar_before_incident",
    "nar_what_happened",
    "nar_injury_illness",
    "nar_object_substance",
    "date_of_death",
)

# Column lists transcribed from the December 2026 specification
# (see docs/sources.md, ITA CSV format). Kept here so the
# template-vs-specification diff is a test, not a memory.
SPEC_300A_HEADER = (
    "establishment_name",
    "ein_number",  # template file says "ein" -- see module docstring
    "company_name",
    "street_address",
    "city",
    "state",
    "zip",
    "naics_code",
    "industry_description",
    "size",
    "establishment_type",
    "year_filing_for",
    "annual_average_employees",
    "total_hours_worked",
    "no_injuries_illnesses",
    "total_deaths",
    "total_dafw_cases",
    "total_djtr_cases",
    "total_other_cases",
    "total_dafw_days",
    "total_djtr_days",
    "total_injuries",
    "total_skin_disorders",
    "total_respiratory_conditions",
    "total_poisonings",
    "total_hearing_loss",
    "total_other_illnesses",
    "change_reason",
)

SPEC_300_301_HEADER = OFFICIAL_300_301_HEADER

# Every known template-vs-specification difference, named. If a future
# re-retrieval finds another, add it here and to the tests; never
# silently pick one spelling.
KNOWN_DISCREPANCIES = (
    {
        "file": "300A summary",
        "position": 2,
        "template_name": "ein",
        "specification_name": "ein_number",
        "resolution": "write the template name 'ein' in generated files",
    },
)


def compare_header(generated: Sequence[str], official: Sequence[str]) -> list[str]:
    """Report every difference between a generated header row and the
    official one, by 1-based column position and by column name.

    Returns a list of human-readable difference strings; an empty list
    means the generated header matches the official header exactly
    (same names, same order, same count). Positional mismatches are
    reported first, then names missing from the generated header, then
    extra names it carries (a rename therefore appears as a positional
    mismatch plus one missing and one extra name; a pure reorder
    appears as positional mismatches only).
    """
    generated = list(generated)
    official = list(official)
    differences: list[str] = []

    if len(generated) != len(official):
        differences.append(
            f"column count: generated has {len(generated)}, "
            f"official has {len(official)}"
        )
    for index in range(max(len(generated), len(official))):
        position = index + 1
        if index >= len(generated):
            differences.append(
                f"column {position}: missing, official name is '{official[index]}'"
            )
        elif index >= len(official):
            differences.append(
                f"column {position}: extra column '{generated[index]}', "
                f"official header ends at {len(official)}"
            )
        elif generated[index] != official[index]:
            differences.append(
                f"column {position}: generated '{generated[index]}', "
                f"official '{official[index]}'"
            )

    missing = Counter(official) - Counter(generated)
    for name in official:
        if missing[name] > 0:
            differences.append(
                f"missing column '{name}' (official position "
                f"{official.index(name) + 1})"
            )
            missing[name] -= 1
    extra = Counter(generated) - Counter(official)
    for name in generated:
        if extra[name] > 0:
            differences.append(
                f"extra column '{name}' (generated position "
                f"{generated.index(name) + 1})"
            )
            extra[name] -= 1

    return differences


def check_300a_header(generated: Sequence[str]) -> list[str]:
    """Differences between a generated 300A header and OSHA's template."""
    return compare_header(generated, OFFICIAL_300A_HEADER)


def check_300_301_header(generated: Sequence[str]) -> list[str]:
    """Differences between a generated 300/301 header and OSHA's template."""
    return compare_header(generated, OFFICIAL_300_301_HEADER)
