"""The one place the program asks what day it is.

Every "today" the program judges an actual event against comes
through here, so tests can pin one fixed day (tests/__init__.py)
instead of each test file depending on the real calendar. There is
no setting or environment variable that changes today in
production: this always returns the real local date.
"""

from datetime import date


def today() -> date:
    """Return the real local calendar date."""
    return date.today()
