# Siteward — Tool inspection board

## Tool inspection board

This page explains the board that tracks each tool on a site
and when its next inspection falls due.

- **Tool inspection board** (`/tool-board`): hand tools,
  power-operated hand tools, abrasive wheel tools, pneumatic
  tools and other tools per site, each with its name, serial or
  asset mark, location, and the inspection interval in days
  **you enter**, its basis and who decided it; kind and interval
  are never preselected.
  [29 CFR 1926.300](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.300)
  requires all hand and power tools to be maintained in a safe
  condition (1926.300(a)) and power-operated tools designed to
  accommodate guards to be equipped with them when in use
  (1926.300(b)(1));
  [1926.301](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.301)
  forbids issuing or permitting unsafe hand tools (1926.301(a)).
  None of these sets a re-inspection interval in days, so the
  entered interval is your site program's own and is never
  presented as an OSHA interval. Record each inspection pass or
  fail as found, with the guard state chosen (guard present,
  guard missing, or no guard applies); a pass with a missing
  guard is refused by name, and a fail names the defect and the
  tool is do-not-use until a later pass. The board counts live,
  current, due today, overdue (with days), failed do-not-use
  and never inspected, with the current share undefined when
  there are no live tools; next due is the latest inspection
  (or the in-service date) plus the entered interval. The same
  tool ID twice, the same serial on a second live tool, the
  same inspection ID twice, and the same inspector inspecting
  the same tool twice on one date are refused by name, as are
  inspections before the in-service date or after today.
  Correct, withdraw and restore tools and inspections from the
  screen with a reason, corrections keeping old -> new. The
  board exports as CSV (`/tool-board.csv`), one row per tool.
