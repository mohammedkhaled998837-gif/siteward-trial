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
  tool ID twice, the same serial on a second live tool (a serial
  respelled only by case or whitespace is the same serial, on
  recording, correcting and restoring alike, while a withdrawn
  tool does not block re-recording), the
  same inspection ID twice (a tool or inspection ID respelled
  only by case or whitespace is the same ID, refused naming the
  recorded spelling), and the same inspector inspecting
  the same tool twice on one date are refused by name — a
  respelled inspector name is the same inspector — as are
  inspections before the in-service date or after today. A tool
  entering service or an inspection dated before its site opened
  or after it closed is refused naming the site and the date,
  and closing a site cannot strand a recorded inspection.
  Correct, withdraw and restore tools and inspections from the
  screen with a reason, corrections keeping old -> new; restoring
  a tool that entered service outside its site's life (for
  example after the site closed) is refused naming the site and
  the closure date, and the tool stays withdrawn; restoring a
  tool whose standing inspection is dated outside its site's
  life is refused the same way, so the inspection does not
  revive with the tool; restoring or
  correcting an inspection on a withdrawn tool is refused naming
  the tool, so no live inspection stands on a withdrawn tool
  (withdrawing an inspection there stays allowed); a
  correction submitted with the values the tool or inspection
  already stands at is refused by name and writes no history. The
  board exports as CSV (`/tool-board.csv`), one row per tool,
  with the correction history named in its `correction_note`
  column.
  A tool overdue for inspection or failed do-not-use also stays
  named on the Today morning list, with its site and due date
  or failed date and defect, until a passing inspection is
  recorded; a tool whose inspection falls due today is named
  there too, marked due today and not yet overdue; a
  never-inspected tool whose entered interval from its
  in-service date has run out is named there too, as never
  inspected and due or overdue, until a first inspection is
  recorded.
