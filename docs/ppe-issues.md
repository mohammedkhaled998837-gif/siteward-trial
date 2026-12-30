# Siteward — PPE issues

## PPE issues

This page explains how Siteward records protective equipment
issued to each worker and when it is due for replacement.

- **PPE issues** (`/ppe`): one record per item issued to a
  worker — item, specification/size as issued, issued date,
  who issued it, and the replacement interval in days the
  manager enters for that item. 29 CFR 1926.95(a) requires
  protective equipment be provided, used, and maintained in a
  sanitary and reliable condition wherever hazards make it
  necessary, and 1926.95(c) requires PPE be of safe design and
  selected to properly fit each affected employee
  ([29 CFR 1926.95](https://www.ecfr.gov/current/title-29/section-1926.95));
  safety-toe footwear must meet
  [29 CFR 1926.96](https://www.ecfr.gov/current/title-29/section-1926.96).
  No paragraph sets a replacement interval, so none is
  preselected and a blank interval is refused by name. The
  replacement due date is the issued date plus the entered
  interval; a live issue past it is counted and named in the
  overdue replacements list, and one due today is marked due
  today, not overdue. The same issue ID twice, and a second
  live issue of the same item to the same worker, are refused
  by name. Replacing an item records the new issue and marks
  the old one replaced in the same step, so the live count
  never doubles; replacing an already replaced, returned or
  withdrawn issue is refused. Return, interval correction
  (old -> new kept on the record), withdraw and restore all
  need a reason from the screen; restoring while a live issue
  of the same item was recorded in the meantime is refused so
  the item is not counted twice. Export (`/ppe.csv`) writes
  one row per issue with replacement due date, status and
  overdue days.

  The **PPE board** (`/ppe-board`) reads the same register per
  site at a date the manager enters: live issues overdue, due
  today, and in date by the interval entered for each issue, the
  not-overdue share (undefined where a site has no live issue
  or no date has been entered yet),
  the oldest overdue due date, and the workers with overdue
  items by name; workers with no site recorded are named on
  their own row, withdrawn/replaced/returned issues are counted
  apart, and issues issued after the entered date enter no
  count. Board CSV (`/ppe-board.csv?asof=YYYY-MM-DD`) writes one
  row per site plus the no-site row, with the as-of date in
  every row. The **PPE item board**
  (`/ppe-item-board?asof=YYYY-MM-DD`) reads the same register
  per item as recorded at the date you enter: live issues
  overdue, due today, and in date by the interval entered for
  each issue, the not-overdue share (undefined where an item
  has no live issue by then), workers, sites, issuers and
  specifications touched, the latest live issue, and the
  oldest overdue due date; withdrawn, replaced, returned and
  after-date issues are counted apart, no item quota or share
  target is assumed, and the board CSV
  (`/ppe-item-board.csv?asof=YYYY-MM-DD`) writes one row per
  item with the date in every row.
