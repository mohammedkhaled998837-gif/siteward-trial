"""Pin the test clock to one fixed day.

Default constructions (no explicit today_fn) resolve through
siteward.clock.today, so patching it here gives every test that
does not pin its own day the same today: 2027-04-15, the day the
shared scenario bases already pin and the latest actual-event
date the unpinned tests record. An explicit today_fn in a test
is never overridden. Production code is untouched: outside the
test package, clock.today is the real date.
"""

from datetime import date

from siteward import clock


def _pinned_today() -> date:
    return date(2027, 4, 15)


clock.today = _pinned_today
