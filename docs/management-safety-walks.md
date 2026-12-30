# Siteward — Management safety walks

## Management safety walks

This page explains how Siteward records management safety
walks and the findings and actions from each walk.

- **Safety walks** (`/safety-walk`): management walks a site and
  records what they found — walk date, who walked, area covered —
  with findings under it: location, what was found, the priority
  as your site words it, a named owner, the action agreed and the
  due date set on the walk. 29 CFR 1926.20(b)(2) requires programs
  to provide for frequent and regular inspections of the job
  sites, materials, and equipment to be made by competent persons
  designated by the employers
  (<https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.20>);
  that text sets no walk frequency, no severity scale and no
  closing deadline, so the walk date, priority wording and each
  due date are entered per walk, nothing assumed or preselected.
  The list counts live walks, open / closed / overdue findings
  and the closed share (undefined with no findings, never zero);
  an open finding past its due date is named with the days
  overdue. The same walk or finding ID twice, and the same
  finding (location and description) live twice on one walk, are
  refused by name, as is a due date before the walk. A finding is
  closed from the screen with who closed it, when and the
  evidence it is done, and reopened with a reason; correcting or
  withdrawing/restoring a walk or finding needs a reason, old ->
  new kept; a withdrawn walk refuses new findings until restored.
  Walks export as CSV (`/safety-walk.csv`), one row per finding
  carrying site, walk date, owner, due date and status.
  The **Safety walk board** (`/walk-board?asof=YYYY-MM-DD`) reads
  the same walks and findings per site as of the day you choose:
  standing walks, live findings open / closed / overdue past the
  due date set on the walk, the closed share (undefined with no
  live findings), the latest walk, the oldest overdue due date
  with its days, and the owners named on overdue findings;
  withdrawn walks and findings and walks after the chosen day are
  counted apart, and a site with no standing walk is named. It
  exports as CSV (`/walk-board.csv?asof=YYYY-MM-DD`), one row per
  site with the as-of day named.
  The **Walker board** (`/walker-board?asof=YYYY-MM-DD`) reads
  the same walks per walker as recorded at the date you enter:
  live walks, their live findings open / closed / overdue past
  the due date set on the walk, the closed share (undefined
  for a walker with no live finding), sites and areas touched,
  the latest live walk, and the oldest open finding; no walk
  frequency or walker quota is assumed, withdrawn walks and
  findings and walks after the date count apart, and board CSV
  (`/walker-board.csv`) writes one row per walker with the
  as-of date in every row and formula-leading cells escaped.
  The **Priority board**
  (`/priority-board?asof=YYYY-MM-DD`) reads the same findings
  grouped by the priority wording as recorded across every site
  at the date you enter: live findings on standing walks walked
  by then, open, closed, and overdue past the due date set on
  the walk, the closed share (undefined for a wording with no
  live finding), sites touched, and the oldest open finding
  named; no priority scale is assumed, withdrawn walks and
  findings and walks after the date count apart, and board CSV
  (`/priority-board.csv`) writes one row per wording with the
  as-of date in every row and formula-leading cells escaped.
  The **Finding closer board**
  (`/finding-closer-board?asof=YYYY-MM-DD`) reads the same
  findings per closer as recorded at the date you enter: live
  closures split on time and late against each due date set
  on the walk, the on-time share (undefined for a closer with
  no live closure), sites, owners and priorities covered,
  total late days, and the latest live closure named; no
  closer quota or on-time target is assumed, withdrawn walks
  and findings and closures after the date count apart, and
  board CSV (`/finding-closer-board.csv`) writes one row per
  closer with the as-of date in every row and formula-leading
  cells escaped.
