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
  an open finding due today is named on the Today morning list
  as due today, and one past its due date is named there with
  the days overdue, each with its walk, site, owner and due
  date until it is closed with evidence. The same walk or finding ID twice, the identical
  live walk (same site, date, walked by, area and notes) under a
  new ID, or reached by restoring a withdrawn walk or correcting
  another walk into it, and the same
  finding (location and description, however respelled) live twice
  on one walk, are refused by name, as is a due date before the walk;
  restoring a withdrawn finding due (or closed) before the walk
  date as corrected is refused the same way, naming the finding
  and both dates, and the finding stays withdrawn. A finding is
  closed from the screen with who closed it, when and the
  evidence it is done, and reopened with a reason (reopening dated
  after the walk's site closed is refused naming the site and its
  closure date, so no finding stands open at a closed site;
  reopening on the closure day itself stands); a closer-name
  typo on a closed finding is corrected from the same correct
  form with the closed date and evidence standing; correcting or
  withdrawing/restoring a walk or finding needs a reason, old ->
  new kept, and each withdrawal and restore stays named with its
  reason, actor and date in the history on the walk page and in
  the CSV, so a restored walk or finding does not read as never
  withdrawn; resubmitting a walk or finding correction with the
  recorded values is refused by name and writes no history line;
  a withdrawn walk refuses new findings until restored, and a
  withdrawn finding cannot be restored onto its withdrawn walk:
  restore the walk first, then the finding on the live walk.
  Restoring a walk dated outside its site's life (for example
  after the site closed) is refused naming the site and the
  closure date, and the walk stays withdrawn. A finding's closure
  date binds to the site's life the same way: closing a finding
  dated after the site closed, or restoring a withdrawn closed
  finding whose closure falls after closure, or restoring a
  withdrawn walk whose standing finding was closed after
  closure, is refused naming the finding, its closure date, the
  site and the closure date, and closing the site before a
  standing finding closure is refused naming it; the due date
  stays planned.
  Walks export as CSV (`/safety-walk.csv`), one row per finding
  carrying site, walk date, owner, due date, status and the same
  history the screen names, with the walk's own correction
  history in its own column, so a reopened finding keeps its
  was-closed date, evidence and reopen reason in the export.
  The **Safety walk board** (`/walk-board?asof=YYYY-MM-DD`) reads
  the same walks and findings per site as of the day you choose:
  standing walks, live findings open / closed / overdue past the
  due date set on the walk, the closed share (undefined with no
  live findings), the latest walk, the oldest overdue due date
  with its days, and the owners named on overdue findings (an
  owner name respelled with different case or spacing is the same
  owner, never two lines splitting its count);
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
  A walker, site or area typed respelled (case or spacing) is
  the same walker, site or area on this board, counted once
  under the first recorded spelling.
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
  A wording typed respelled (case or spacing) is the same
  priority on this board, counted once under the first
  recorded spelling.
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
  cells escaped. A closer typed respelled (case or spacing)
  is the same closer and counts once under the first
  recorded spelling.
