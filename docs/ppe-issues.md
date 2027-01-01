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
  today, not overdue. An issue due today is named on the Today
  page with its wearer until a replacement issue is recorded,
  and an overdue issue also stays named there with its wearer
  and days overdue until a replacement issue is recorded. The same issue ID twice, and a second
  live issue of the same item to the same worker, are refused
  by name; spacing or case in the item name does not make it a
  different item, at recording, item or worker correction or
  restore.
  Issuing PPE dated before the worker's recorded hire date,
  correcting an issue to a worker hired after the issued date,
  or restoring a withdrawn issue after the hire date was
  corrected past its issued date, is refused naming the worker
  and both dates; an issue on the hire date itself stands, and
  a blank hire date blocks nothing.
  Issuing or replacing PPE for a worker whose company's
  engagement ended before the issued date, correcting an
  issue to such a worker when the issue date is after the end,
  or restoring a withdrawn issue dated after the end, is
  refused naming the worker, company and ended date; an issue
  on the ended date itself stands, and restoring one issued
  before the end stands. Replacing an item records the new issue and marks
  the old one replaced in the same step, so the live count
  never doubles; replacing an already replaced, returned or
  withdrawn issue is refused. Withdrawing a replacement issue
  (for example one entered twice and never handed out) puts
  the issue it replaced back live with its original due date,
  the withdrawal named in that issue's correction note, so
  the wearer never drops off the overdue list with no way
  back; returning a replacement is a real handing-back and
  restores nothing. Return, item, specification, issued-date,
  interval and issuer correction (old -> new kept on the record;
  a mistyped item or specification/size is correctable on the
  issue screen, refused by name if the worker already holds a
  live issue of the corrected item; a mistyped issued
  date is correctable on the issue screen and the replacement
  due date moves with it, still refused after today, before
  the worker's hire date, or after their company ended;
  correcting a replacement issue's issued date moves the
  replaced date on the issue it replaced with it, and a date
  before that original issue was issued is refused naming it;
  correcting only the issuer's spelling leaves the replacement
  due date and status standing), withdraw and restore all
  need a reason from the screen; an issue recorded to the
  wrong worker is corrected to the worker it was handed to
  with reason, actor and date, the old worker kept in the
  correction note and the due date unchanged, and correcting
  it to a worker who already holds a live issue of the same
  item is refused by name; restoring while a live issue
  of the same item was recorded in the meantime is refused so
  the item is not counted twice. A withdrawal and its restore
  stay named with their reasons in the correction note, on the
  issue page and in the CSV, so a restored issue never reads
  as never withdrawn. A mistyped return date or reason is
  correctable on the returned issue's screen, rechecked under the
  return rules (not after today, not before the issued date), the
  issue staying returned, the original recorder staying named in
  the reason, and old -> new kept in the correction note.
  Export (`/ppe.csv`) writes
  one row per issue with replacement due date, status,
  overdue days and the correction note, so a corrected issuer,
  interval or worker is named old -> new with its reason in
  the file, not only on the screen.

  The **PPE board** (`/ppe-board`) reads the same register per
  site at a date the manager enters: live issues overdue, due
  today, and in date by the interval entered for each issue, the
  not-overdue share (undefined where a site has no live issue
  or no date has been entered yet),
  the oldest overdue due date, and the workers with overdue
  items by name (one worker respelled with different case or
  spacing counts once under the first recorded spelling); workers with no site recorded are named on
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
  item with the date in every row. An item, worker, site,
  issuer, or specification respelled only in case or spacing
  is the same one and counted once, under its first recorded
  spelling.
