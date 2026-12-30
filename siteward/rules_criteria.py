"""Recording criteria, case types, and source links.

Rules: United States - OSHA 29 CFR Part 1904. The decision and
figure functions in rules.py read these tables; every constant
keeps the section it comes from beside it.
"""

ECFR_1904 = "https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1904"
SUBPART_C = ECFR_1904 + "/subpart-C"
SUBPART_D = ECFR_1904 + "/subpart-D"
OSHA_FORMS = "https://www.osha.gov/recordkeeping/forms"
OSHA_ITA = "https://www.osha.gov/injuryreporting"
FORMS_PACKAGE = "https://www.osha.gov/sites/default/files/OSHA-RK-Forms-Package.pdf"
ITA_CSV_SPEC = (
    "https://www.osha.gov/sites/default/files/osha_ita_csv_specifications.pdf"
)
BLS_RATE = "https://www.bls.gov/iif/overview/compute-nonfatal-incidence-rates.htm"
# 1904.31: record payroll employees and workers supervised day to day;
# coordinate with other employers so each case is recorded once.
OSHA_1904_31 = "https://www.osha.gov/laws-regs/regulations/standardnumber/1904/1904.31"

# 1904.7(b)(5)(ii): first aid is only the treatments on this list.
FIRST_AID_LIST = [
    "Nonprescription medication at nonprescription strength",
    "Tetanus immunizations",
    "Cleaning, flushing or soaking wounds on the surface of the skin",
    "Wound coverings, butterfly bandages and Steri-Strips (no sutures/staples)",
    "Hot or cold therapy",
    "Non-rigid means of support (elastic bandages, wraps, non-rigid back belts)",
    "Temporary immobilization devices used to transport an accident victim",
    "Drilling of a fingernail or toenail to relieve pressure, or draining blisters",
    "Eye patches",
    "Removing foreign bodies from the eye using only irrigation or a cotton swab",
    (
        "Removing splinters/foreign material from areas other than "
        "the eye by irrigation, "
        "tweezers, cotton swabs or other simple means"
    ),
    "Finger guards",
    "Massages (physical therapy / chiropractic treatment is medical treatment)",
    "Drinking fluids for relief of heat stress",
]

# 1904.5(b)(2) exceptions to work-relatedness.
WORK_RELATED_EXCEPTIONS = {
    "public": "The person present was a member of the general public, not an employee "
    "(1904.5(b)(2)(i))",
    "surfaced": "Symptoms surfaced at work but resulted solely from a non-work event "
    "or exposure (1904.5(b)(2)(ii))",
    "wellness": "Voluntary participation in a wellness program or fitness activity "
    "(1904.5(b)(2)(iii))",
    "eating": "Eating, drinking or preparing food for personal consumption "
    "(1904.5(b)(2)(iv))",
    "personal_task": "Personal task outside assigned working hours (1904.5(b)(2)(v))",
    "personal_grooming": "Personal grooming, self-medication for a non-work "
    "condition, or intentionally self-inflicted (1904.5(b)(2)(vi))",
    "motor_vehicle": "Motor vehicle accident in a company parking lot/access road "
    "while commuting (1904.5(b)(2)(vii))",
    "common_cold_flu": "Common cold or flu (1904.5(b)(2)(viii))",
    "mental_illness": "Mental illness without the required licensed-professional "
    "opinion (1904.5(b)(2)(ix))",
}

# Special recording criteria, 1904.8-1904.11.
SPECIAL_CRITERIA = {
    "needlestick": (
        (
            "Needlestick/sharps injury contaminated with another "
            "person's blood or other "
            "potentially infectious material"
        ),
        "1904.8",
    ),
    "medical_removal": ("Medical removal under an OSHA standard", "1904.9"),
    "hearing_loss": (
        (
            "Occupational hearing loss: standard threshold shift with "
            "total hearing level "
            "25 dB or more above audiometric zero in the same ear"
        ),
        "1904.10(a)",
    ),
    "tuberculosis": (
        "Tuberculosis infection after exposure to a known active case",
        "1904.11",
    ),
}

CASE_TYPES = {
    "injury": ("Injury", 1, "M1"),
    "skin": ("Skin disorder", 2, "M2"),
    "respiratory": ("Respiratory condition", 3, "M3"),
    "poisoning": ("Poisoning", 4, "M4"),
    "hearing_loss": ("Hearing loss", 5, "M5"),
    "other_illness": ("All other illnesses", 6, "M6"),
}

DAY_CAP = 180  # 1904.7(b)(3)(viii): counting may stop at 180 calendar days.
