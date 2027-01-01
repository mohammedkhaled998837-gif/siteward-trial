# Siteward — First run: settings you choose

## First run: settings you choose

Nothing is hidden behind a default. On first run, choose in **Settings**:

- **Country / recordkeeping regime** — United States, OSHA 29 CFR 1904
  (<https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1904>).
- **Company legal name** — goes on the 300A and the ITA file.
- **Import date format** for slash dates: day-first `DD/MM/YYYY` or
  month-first `MM/DD/YYYY`. ISO `YYYY-MM-DD` is always accepted; slash
  dates are read only in the format you chose, never guessed.
- **How hours are supplied**: one row per worker per period, or one row
  per site per period.
- **TRIR numerator**: OSHA sources differ on whether deaths (column G)
  are in the headline rate — the forms-package worksheet counts
  H + I + J
  (<https://www.osha.gov/sites/default/files/OSHA-RK-Forms-Package.pdf>),
  an OSHA enforcement directive counts G + H + I + J. Until you choose,
  the report shows both, labelled, whenever there is a death; deaths are
  always shown separately.
- **Safety manager** and the date they took over. Who the safety
  manager is, is your company's process — Part 1904 does not govern
  it — but issued monthly/quarterly reports carry the name that
  issued them, so the manager is recorded by name. When the manager
  changes, record the handover in Settings (new name, effective
  date, reason, and whether open actions they own move — an open
  action is theirs however their name was typed on it, a case or
  accent variant included); issued
  reports, certifications, and closed actions keep their original
  names, and nothing is renamed backwards. The handover form is the
  only way the manager changes — renaming in the general Settings
  form is refused, because it would falsify the tenure history —
  and the effective date must be after the current tenure began.
  Exactly one tenure is current at any time. The **Manager board**
  (`/manager-board?asof=YYYY-MM-DD`) reads the same tenures at the
  date you enter — who was in post then and for how many days, the
  completed tenures with their lengths and handover reasons, the
  longest completed tenure, coverage of the span since the first
  manager started (undefined before that start), and any gap or
  overlap days between consecutive tenures named — with tenures
  starting after the date apart and the next handover named; no
  date, tenure length, or handover cadence is assumed, and the
  board CSV writes one row per tenure with the as-of date in every
  row and formula cells escaped. A case,
  invisible-format, extra-whitespace, or decomposed-accent spelling of the current manager's name is the
  same person, not a handover; names are stored in canonical form
  (limit 300 characters, reason 10000), and because recording a
  handover makes the new manager current, an effective date more
  than a year ahead is refused by name — record it nearer the date.
  Recording the first manager in Settings obeys the same two rules:
  the stored spelling is canonical and an effective-from date more
  than a year ahead is refused by name, saving nothing. A control
  character (NUL, BEL, ESC, DEL, …) in the company legal name, the
  safety manager name, or the handover new-manager name or reason
  is refused by name, naming the field and the character code,
  saving nothing — tab stays allowed, and a multi-line handover
  reason records whole. The check reads each value as typed, so a
  whitespace control character such as VT, FF or NEL at the start
  or end is refused the same way, never silently trimmed into
  clean text. The "Settings saved." confirmation appears only
  after a real save; opening the Settings page with any other
  saved value is refused by name, naming the typed value, and
  never claims a save that did not happen. A blank saved value
  typed in the address is refused naming the blank, never
  silently the plain page, and a control character in it is
  refused naming the field and its code. A record number typed in an
  address with more digits than any stored record can have is
  refused by name as too large, showing and saving nothing,
  instead of a server error. A parameter name in the
  Settings address that the page does not read is refused naming
  the parameter (a control character in the name naming its code,
  a blank name named blank), never silently the plain page or the
  banner. The clear boxes for the
  training alert horizon and the hot-work fire watch clear only
  when ticked; any other typed value for either box is refused by
  name, naming the box and the typed value, and nothing is saved.
  A typed form value on the Settings page other than the handover
  form is refused by name the same way, saving nothing and
  recording no handover, instead of silently saving as the general
  settings form. The handover choice of whether open actions move
  to the new manager is read as typed too: a control character
  around yes or no is refused naming the field and its code, and
  any other value that was not offered is refused naming the typed
  value, recording no handover and moving no action.

Then create each **site (establishment)** under Sites: name, street
address, city, state, ZIP, NAICS code, industry description, EIN, size
category, establishment type, whether the site is its own
establishment, its first month of operation, its expected duration,
and its 300 Log arrangement — asked explicitly, never pre-ticked,
because separate records are kept per establishment and that
determination is yours. A parameter name in the Sites address
that the page does not read is refused by name, showing no
sites, instead of silently showing every site as if it were
the filtered list asked for. A typed size or establishment-type value
that is not one of its ITA codes (size 1/21/22/3, type 1/2/3) is
refused by name at save, naming the field and the typed value,
and nothing is saved; leaving either unchosen stays unchosen. The
own-establishment, expected-duration, and 300 Log arrangement
choices are read as typed the same way: a control character around
a choice or a typed value that is not one of the offered choices is
refused by name, saving nothing. A separate log is kept for each establishment
expected to operate one year or longer; a short-term establishment's
records may be kept with another establishment's, which you name (1904.30,
<https://www.osha.gov/laws-regs/regulations/standardnumber/1904/1904.30>).
The **Site board** (`/site-board?asof=YYYY-MM-DD`) reads the same
sites at the date you enter — operating, closed with its reason,
or not yet opened — naming any identity field still blank (street
address, city, state, ZIP, NAICS code, EIN, size code,
establishment type) and counting the operating sites with
complete identity and their share (undefined when none is
operating), the own-establishment and own/shared-log counts, the
oldest operating site, the next opening, and the latest closure;
no date is assumed, and the board CSV writes one row per site
with the as-of date in every row and formula cells escaped.
One establishment is one site: a name that differs only in case,
invisible format characters, extra whitespace, or NFC/NFD
spelling is the same site — on
creation, on correction, in the roster and hours `site` columns,
and when naming the establishment a shared log is kept with — so
its log and rates are never split across two spellings, and the
stored spelling is canonical (NFC, no invisible format
characters, single spaces).
A site that opens mid-period appears in reports from its opening
with only its own hours in the denominator — never back-filled into
earlier months. No hours, inspection, observation, case, or new
action can be dated before the site's opening date or after its
closure; invalid opening/closure dates and a closure before opening
are refused by name. No source sets how far ahead a date may lie:
a future-date horizon exists only if you choose one in Settings (no
default), and an opening date past your chosen horizon is
refused by name as a likely wrong year; with none chosen, a
planned opening years ahead records as entered. A shared-log site must name an existing
establishment that keeps its own log, and the arrangement is
honoured at year-end: the shared site's cases appear on the named
establishment's 300 Log, 300A, privacy list, and ITA files, and the
shared site's own form pages say where its records are kept instead
of printing an empty log. While any short-term site keeps its
records with an establishment's log, that establishment cannot
itself become a shared-log site or be deleted — either would leave
the dependents' cases on no 300 Log at all — and the refusal names
the dependents so they can be pointed at the log keeper first.
Likewise the injury form asks for the site, the injury/illness type,
and both day counts (enter 0 if none); none starts pre-chosen or
pre-filled. A typed injury/illness type the form never offered is
refused naming the typed value (a control character by its code),
saving nothing. OSHA records are kept per
establishment (1904.30,
<https://www.osha.gov/laws-regs/regulations/standardnumber/1904/1904.30>).
Address, NAICS, and EIN are entered by you and used on the 300A and ITA
file; Siteward invents none of them. Site text is length-capped like
every other form — street address and industry description at most
1000 characters, city, state, ZIP, NAICS code and EIN at most 300 —
and an over-limit value is refused by name, saving nothing, instead
of being stored whole and printed on the 300A and ITA file. A
control character (NUL, BEL, ESC, DEL, …) in the site name or any
of those fields is likewise refused by name with its character
code, saving nothing; tab is whitespace and records. A whitespace
control character (VT, FF, NEL) at the start or end of a typed
value is refused the same way instead of being trimmed away in
silence.
