# Changelog

## 1.16.2 (2026-12-29) - Windows saves wait out a refused open

A patch release: a save on Windows no longer fails because another program
keeps the database closed for a moment; the exported API is unchanged.

- Fixed (Windows): a save no longer fails because another program keeps the
  database closed to others for a moment. The store now tries a refused open
  again within the save's own time budget, for the database and its journal, so
  consumed schedule events are not left unresolved by it. A refusal that
  outlasts the budget still fails, and the file checks are unchanged (#286).
  A database that stays refused now fails after that wait instead of at once:
  with the default limits, after 5 s for an acknowledgement and for the save of
  consumed schedule events, of a notification batch or of a send outcome, and
  after 1 s otherwise.
- `scripts.live_check run` takes `--accounts 0,1` to pick logins by their
  position in the `--secrets` file, so the weekly profile runs on a file of more
  than two accounts without a copy of it. Report slots keep the file position
  (#280).
- Tests only: the schedule-event handoff test no longer fails after a short
  stall before dispatch (#281, #283), and tests that do not test the checkpoint
  time limit allow 30 s for the save, with the reason for a failed checkpoint in
  the log (#286).

## 1.16.1 (2026-12-27) - Attendance tooltips with an unexpected line

A patch release: attendance pages with an unexpected tooltip line read; the
exported API and record fields are unchanged.

Thank you, @michamalin-creator, for the report (librus-mcp#222).

- Fixed: one attendance entry whose tooltip has a line without a known form no
  longer fails every `attendance()` and `attendance_window()` read with
  `PARSE` (#277). A lesson topic may span lines: `topic` then holds them all,
  separated by newlines. Any other unlabelled line is kept in `metadata` as
  `("", line)`. A repeated text label, such as a second `Rodzaj`, keeps its
  first value in the typed field, and both lines are in `metadata`.
- Changed: a line after `Temat zajęć` whose label the library does not know is
  now part of `topic`, as `Komentarz` already works. It was a `metadata` pair
  of its own.
- Changed: in an attendance tooltip the 1024-character limit applies to each
  line of a value, not to the whole value, and the limit of 32 entries in
  `metadata` includes the e-Usprawiedliwienia notice.
- A second `Data`, `Godzina lekcyjna` or `Czy wycieczka` in one tooltip still
  fails the read: the date, period and excursion flag are never guessed.

## 1.16.0 (2026-12-23) - Modern mailbox lists by date

A minor release: the modern received, sent and archived received lists can be
read for a date range. The new parameters are optional, and calls without
dates send the same request as before. `grades()` is also stricter about text
that no known layout puts in a behaviour point entry (#270).

- Added: `modern_messages_page()` and `modern_messages()` accept `start=` and
  `end=` dates, so a caller can read only last week's messages (#152). Either
  may be given alone, both days are included, and totals are those of the
  filtered list. Pages, collections and cursors record the dates, and a cursor
  never continues a list with other dates. The range works on the received, sent
  and archived received lists. The archived sent list, and dates together with
  `correspondent` or `unread_only`, raise `UNSUPPORTED_CAPABILITY`: they were
  never observed. Calls without dates send the same request as before.
- Changed: text beside the link inside a behaviour point entry's grade box now
  fails the `grades()` read with `PARSE` instead of being skipped without a
  sign (#270). No known layout has such text; blank space and HTML comments there
  still read.
- The `Justification` docstring says that a one-day entry can have no lessons,
  so empty `lessons` does not mean a range (#273).
- Release live check: the `release` profile has a new step, `dated_page`, that
  reads the received list with a start and an end date. It fails when a listed
  message lies outside them or the page does not record the range. An empty
  result passes and is reported as empty (#275). The weekly profile is unchanged.

## 1.15.0 (2026-12-23) - Behaviour points without a tally

Thank you, @lukasz-wronski, for the report and the fix, with careful tests and
the structure of the page that showed this layout (#266).

A minor release: one more grade-table layout reads, and
`BehaviourPoints.tally` can now be `None`. Pages that already read give the
same result.

- Fixed: a behaviour (`Zachowanie`) cell that shows point entries without a
  tally no longer fails every `grades()` read with `PARSE` (#266, #269). The
  entries are read as behaviour points. A number without the points' range
  labels still fails.
- Changed: `BehaviourPoints.tally` is now `int | None` (was `int`). It is
  `None` when the page shows point entries but no tally. Callers that use
  `tally` must check for `None` before they calculate with it, compare it or
  format it, and must allow a null where they store or serialize it. Do not
  read `None` as `0`: the page shows no number. `entries` holds the points
  either way. A type checker may now report code that expects an `int`.
- Weekly live check: a `--record` run now fails when a login's `identity` step
  fails, instead of recording that login as unavailable coverage (#259).
- The uv floor (`required-version`) drops from 0.13.12 to 0.13.7, the version
  Dependabot ships, so its weekly Python updates run again (librus-mcp#202).
  CI stays on 0.13.12, and a test fails when a `setup-uv` step drifts from the
  others, falls below the floor or drops its checksum, or when the floor passes
  the uv Dependabot ships.

## 1.14.5 (2026-12-19) - Recipient types with an underscore

A patch release: the modern recipient type list reads again; the public API
and records are unchanged.

- Fixed: `modern_recipient_types()` no longer fails with `PARSE` when Librus
  lists a recipient type whose id contains an underscore, such as
  `specialistRegister_1` (#257). Such a type is listed with
  `lookup_supported=False`; an id with any other character still fails.

## 1.14.4 (2026-12-18) - Behaviour row over a predicted column

A patch release: one more grade-table layout reads; the public API and records
are unchanged.

- Fixed: a behaviour (`Zachowanie`) row whose current-period cell also spans
  that period's predicted mid-year column no longer fails every `grades()`
  read with `PARSE` (librus-mcp#197). A predicted behaviour grade in its own
  cell is still read. A cell that also covers the period's grade column, or a
  spanning cell of an ordinary subject, still fails.

## 1.14.3 (2026-12-15) - A school subject named Zachowanie

A patch release: one more grade-table layout reads; the public API and records
are unchanged.

- Fixed: a grades page with two `Zachowanie` rows in the ordinary table (an
  ordinary subject of that name as well as the behaviour row) reads them as
  one behaviour subject, counting each entry once, instead of failing
  `grades()` and `final_grades()` with `PARSE` (librus-mcp#187). Any
  other subject that appears twice still fails.
- The bounded send-receipt test no longer times out its own setup login on a
  loaded runner (#249).
- `contracts/grades.md` states how a predicted mid-year column finds its
  period, including a title that names none (librus-mcp#189).

## 1.14.2 (2026-12-14) - Predicted mid-year grades without a period title

A patch release: one more grade-table layout reads; the public API and records
are unchanged.

- Fixed: a predicted mid-year grade no longer fails every grade read when
  its column title does not name the period (`Przewidywana ocena
  śródroczna`, librus-mcp#189). A title that names the period on a second
  line is read from that line; one that names no period takes the period
  group it sits in, after that period's `Oceny bieżące` column.
- CI cancels a run only when a newer push to the same pull request arrives.
  Every other run (pushes to `main`, manual runs) gets a concurrency group
  of its own commit, so no commit on `main` loses its CI run to a later
  merge. Before, a push to `main` cancelled the run of the previous commit.
- CI pins uv 0.13.12 (was 0.13.5 in CI, unpinned locally), and
  `pyproject.toml` sets `required-version = ">=0.13.12"` so older uv versions
  are rejected while newer releases still sync cleanly; a test fails when a
  workflow's `setup-uv` step drifts from that floor or drops its checksum.

## 1.14.1 (2026-12-07) - Dependency security update

A patch release: raises the `lxml` floor for security fixes; the public API and
records are unchanged.

- Security: require `lxml>=6.2.1,<7` (was `>=6.1,<7`), picking up lxml 6.2.0
  and 6.2.1 fixes for GHSA-59qx-3jjv-x996 and GHSA-23p9-v872-36p9 (#238), and
  refresh `filelock` to `4.3.2` in the development lock (#237).
- Release qualification and the CI Windows job create their own ReFS Dev
  Drive for the sdist's tests and fail when it is not ReFS (#232). GitHub
  reverted its ReFS D: drive on 2026-12-02, so every Windows cell had run on
  NTFS again; the fallback evidence rule added for 1.14.0 is gone.

## 1.14.0 (2026-12-02) - ReFS state and download folders on Windows

A minor release: Windows accepts one more file system; the public API and
records are unchanged.

- Windows: state and download folders may be on ReFS, which Windows 11 uses
  for a Dev Drive, as well as NTFS (#229). The volume must report persistent
  ACLs, and every existing check applies unchanged: private protected ACLs,
  pinned ancestors, no reparse points, one link per database. ReFS has the
  ACLs, reparse points, hard-link counts, file IDs, byte-range locks and
  handle renames these checks rely on. A database's identity now comes from
  `os.fstat`, whose 128-bit file ID is unique on ReFS where the 64-bit index
  used before is not guaranteed to be. Release qualification runs the wheel's
  tests on NTFS and the sdist's on the runners' D: drive, which GitHub is
  moving to ReFS; a release needs at least one Windows cell that ran on ReFS.

## 1.13.2 (2026-12-01) - Release qualification on GitHub's ReFS runner drive

1.13.1 was tagged but never published: its Windows qualification failed once
GitHub began formatting the runners' D: drive with ReFS
(actions/runner-images#15315), where `RUNNER_TEMP` lives and where the
library, which stores state only on fixed NTFS volumes, correctly refused the
tests' state folders. The library is unchanged from 1.13.1; release
qualification now keeps its scratch folders on the Windows system drive.
1.13.2 carries all of 1.13.1 and 1.13.0 below.

## 1.13.1 (tagged 2026-12-01, never published) - e-Justifications listed by a bare date

1.13.0 was tagged but never published: its release live check failed on
e-Justifications, as 1.12.1 also does since 2026-12-01. 1.13.1 carries all of
1.13.0 below plus this fix.

- e-Justifications: an entry whose period is a bare `YYYY-MM-DD`, without
  `lekcje: N`, failed the whole read with `PARSE`. Both parent logins showed
  one on 2026-12-01. It is now a one-day entry with no lesson numbers
  (`start == end`, `lessons == ()`). cra1zer2/Synapse also reads lessons as
  optional.

## 1.13.0 (tagged 2026-12-01, never published) - Full grade comments from the grade's detail page

A minor release: one new public read; existing signatures and records are
unchanged.

- Grades: Librus shortens a long grade comment in the grades list to about 100
  characters ending in `…`, and `grades()` returned that text as the whole
  comment (#225). The new `AccountClient.grade_detail(grade_id)` reads the
  grade's own detail page (`/przegladaj_oceny/szczegoly/<id>`, new route
  `grade_detail`) and returns `GradeDetail` with its labelled fields and the
  full `comment`, line breaks kept. It is one request per call and only when
  called: `grades()` still never requests the page, so grade records and
  notification identities do not change
  ([ADR 0001](docs/adr/0001-grade-comments-on-demand.md)).
- Grades: `NumericGrade.comment_truncated` and
  `DescriptiveGrade.comment_truncated` (computed properties) tell which
  comments end in `…` or `...` and so are worth a detail read.
- Weekly live check: a new `grade_detail` step reads one grade's detail after
  `grades`, preferring a shortened comment, and fails when the full comment
  does not begin with the tooltip text before the ellipsis.

## 1.12.1 (2026-11-30) - School-year archive rows mixing marks and text

- School-year archive: a grade row may hold three marks for one year and a
  descriptive text cell for another. Such rows appeared once Synergia filled
  the archive with the previous year, and every archive read on that login
  failed with `UNSUPPORTED_CAPABILITY`. Each year now lists the row under
  `subjects` or `descriptive` by its own cells; any other geometry is still
  unsupported.
- Weekly live check: a view Synergia itself marks as unavailable for now
  (`temporarily_unavailable`, such as the school-year archive while it is
  filled with last year's data) is listed under Warnings and no longer fails
  the run. The notice stayed up for days and failed every run although
  nothing had drifted. The release profile still fails on it, since that view
  was not read.

## 1.12.0 (2026-11-24) - Attendance on schools' own types; colons in grade comments

Follow-ups to librus-mcp#136, found by comparing each check with public Librus
clients before the tester's next run:

- Attendance types: a record whose type is outside the fixed type policy was
  `unknown`, which made every frequency ratio `None`. Such a type is now
  resolved through the school's type list (`/gateway/api/2.0/Attendances/Types`,
  new route `attendance_types`): a school's own type counts as the standard
  type it names (absence, late, excused, exemption or present). The list is
  read only when a record needs it, one more request; a parsed list is reused
  for an hour per login, and an unusable one is read again on the next call.
  When it is unavailable, those records stay `unknown` as before.
- Subject frequency: a lesson or subject that Librus does not give (an HTTP
  failure, a denial or an unexpected body) failed the whole
  `subject_frequency()` read. Its records are now counted in the new
  `SubjectFrequencies.unresolved` measure, `None` when every record resolved.
  When nothing resolved, the read fails with the first lookup's error, since
  that is a failing route rather than a missing record. An exhausted budget,
  an expired session, throttling, maintenance and cancellation still fail.
- Grades: a line such as `Word: text` inside a grade's comment, skill or
  grading area started a field of its own, and the next plain line failed the
  whole grades read with `ParseError`. A line whose label is not a Librus label
  now continues the free text; a Librus label such as `Waga` still starts its
  own field.
- Diagnostics: a gateway validation failure named only its first three
  errors, so one field repeated on many records hid any other. Errors that
  differ only in a record index are now one entry with a count, such as
  `Attendances[*].Id string_pattern_mismatch x4`, up to five entries.

## 1.11.5 (2026-11-23) - Parent logins: attendance frequency and long grade tooltips

The two failures left on a tester's parent login (librus-mcp#136):

- Attendance frequency: some gateway attendance records carry an ID that is not
  a number, and `attendance_frequency()` and `subject_frequency()` failed with
  `ParseError`. The shape was not shown; another Librus client strips
  non-digits from this ID. The ID is now an opaque token of 1 to 64 printable ASCII
  characters. It only detects duplicate records; nothing else reads it.
- Grades: the 32-field bound on a grade tooltip counted lines, blank ones
  included, and a descriptive grade's tooltip with more than 32 lines failed
  the whole grades read with `LimitError`. Most likely its free text spans
  many lines. The bound now counts fields; non-blank lines have a bound of
  their own, 256, and the 8192-character bound still applies.

## 1.11.4 (2026-11-23) - Parent logins: messages, e-Justifications, grade tooltips; audit fixes

Four failures from a tester's parent login (librus-mcp#136, #201):

- Modern messages: opening `/eusprawiedliwienia` ends a Synergia session, and
  the messages sign-in then got Synergia's logged-out page instead of a
  redirect. Every message read failed with `UnsupportedCapabilityError` until
  the process restarted. That page now counts as an expired session: a read
  signs in again once and continues. A send still fails as `SessionExpiredError`
  without being dispatched and never signs in again by itself.
- e-Justifications: a parent login that still gets the logged-out page right
  after signing in raises `ViewDisabledError` instead of `ParseError`, and its
  session is cleared so the next read signs in again. The operation's cooldown
  still applies, so repeated calls do not sign in again each time.
- Grades: in a descriptive grade's tooltip, `Umiejętność` and `Obszar
  oceniania` may continue on unlabelled lines, as `Komentarz` does. A skill that
  wrapped onto a line of its own failed the whole grades read.
- Diagnostics: when a gateway JSON envelope fails validation,
  `failure_locator` and `describe_failure` name the field path and rule, such as
  `wire Attendances[3].Lesson missing`, with no values. Attendance frequency
  reads use it; the tester's attendance list fails on a field that the next run
  will name.

Three bugs from the weekly audit:

- Grades: when gateway grades are merged into the page's records, behaviour-point
  entries now count toward `GRADE_MAX_RECORDS`, as they do in the page parser
  (#195). The merged result could exceed the bound before.
- Completed lessons: a `Pozycje A..B z T` range must agree with the page count
  (#196). A last page that ends before the total, a first page that does not
  start at item 1, or an earlier page that already ends at the total raises
  `ParseError` instead of returning a partial list as complete.
- Attendance: `subject_frequency()` no longer raises `LimitError` above 256
  distinct lessons or subjects (#199). The lesson and subject collections
  resolve every row the 2048-row cap allows. Without a collection, lookups that
  would exceed the request budget fail before any is sent.

## 1.11.3 (2026-11-22) - Behaviour points never read as a final grade

- Grades: `final_grades()` no longer reads a summary value from a merged
  `Zachowanie` cell that also covers a current-grade (`Oceny bieżące`)
  column (#192). That cell holds the behaviour points, so a different span
  order could return the points tally as the predicted grade or the midterm.
  Such a row now raises `ParseError`, and so does a merged summary value in a
  table whose header does not name both periods' current-grade columns, where
  the rule cannot be checked. Values merged with other
  columns, as in the point table and the #189 row, read as before.
  `grades()` and `grades_window()` read only the subject from that row and
  are unchanged. No layout seen live is affected.

## 1.11.2 (2026-11-21) - A behaviour row wider than the grade table

- Grades: at one school the `Zachowanie` row ends with a cell that spans one
  column past the grade table's header (#189). `grades()`, `grades_window()`
  and `final_grades()` failed with `ParseError` for every such account. For
  exactly that layout (cell spans 1, 1, 2, 1, 2, 1, 3), the extra column is
  dropped: the annual grade keeps its value, and the annual average it merges
  with is unavailable, as for any merged cell. Any other row wider than the
  header still fails, since a different span order could put a value in the
  wrong field.
- New `diagnostics.failure_locator(error)`: one line saying where in the page a
  failure happened, such as `table.stretch.decorated[1] > tbody[1] >
  tr.bolded.line0[2] > td.center[7]; cells 7, columns 11, width 10, span 1`.
  It uses the masked path from `describe_failure` plus the sizes the parser
  compared, and no page text or values, so an application can put it in an
  error result. `describe_failure` and `inspect_page` now also show those sizes
  (`width: 10`).

## 1.11.1 (2026-11-21) - Windows stores shared by several processes

- Windows: a durable store shared by several processes could report
  `StorageError`, including on the save that records a dispatched send.
  Between the store's sidecar check and its open, another process's
  commit can delete SQLite's rollback journal or leave it pending deletion.
  A journal that is gone is now absent, as on POSIX; one that stays and
  cannot be opened still fails closed after bounded retries. On Windows CI,
  the two-process durable-send test failed in 36 of 180 repeated runs before
  and in none after.

## 1.11.0 (2026-11-21) - A view unavailable for now has its own error

- New `ErrorKind.TEMPORARILY_UNAVAILABLE` and `TemporarilyUnavailableError`:
  Synergia shows a fixed notice that this one view is unavailable for now,
  while other views still work. Retry later; nothing pauses the shared
  scheduler. The school-year archive's notice that it is being filled with
  the previous school year's data raises it. In 1.10.3 that notice raised
  `MaintenanceError`, which otherwise means HTTP 503 with the whole service
  paused, so consumers and both live checkers took the archive notice for an
  outage. Code that caught `MaintenanceError` for the archive should catch
  `TemporarilyUnavailableError` instead. A consumer that publishes
  `ErrorKind` in a schema, such as `SendResult.reason`, gains the value
  `temporarily_unavailable`.
- Live check: a temporarily unavailable view no longer ends the login's run;
  the step is still reported as a problem because the view was not read.

## 1.10.3 (2026-11-20) - Pages read on Windows; grade details without periods

Thank you, @mpietson, for krzysztofbury/librus-mcp#121, with the libxml2 error
counts that located the failure, and @wiktorw, for #184 and its offline
reproduction.

- Windows: every page read failed with `PARSE`. lxml's Windows wheels bundle
  libxml2 2.11.9, which reports repairs that libxml2 2.14 (in the Linux and
  macOS wheels) makes silently, such as a repeated attribute, a stray quote in
  a start tag, an unknown tag such as `nobr` or `&nbsp` without its `;`. They
  are now accepted, and a text reference without its `;` is decoded as 2.14
  decodes it, so timetable teacher and room text no longer keeps a literal
  `&nbsp`. On four live logins, every `librus-mcp check-tools` result was the
  same with both libxml2 versions. Only libxml2 older than 2.14 accepts these
  repairs, so Linux and macOS behave as before. With 2.11, a duplicate ID, a
  failed allocation, a message body that ends inside a start tag (`... <x`)
  and a text with both a bare reference and an escaped one such as
  `&amp;para` still fail as `PARSE` (krzysztofbury/librus-mcp#121).
- Grades: a filled detail row whose table holds one `Brak ocen` row and no
  period headings failed the whole read with `UnsupportedCapabilityError`. It
  is now a subject with no grades in either period, when its semester cells
  show no grades either; anything after that row still fails (#184).
- School-year archive: the notice that the archive is temporarily unavailable
  while Synergia fills it with the previous school year's data (observed
  2026-11-20 on every login) now raises `MaintenanceError` instead of
  `ParseError`. Nothing pauses the shared scheduler.
- CI and release qualification run the full suite on Windows x64 and ARM64,
  not only the disk tests. The loopback test servers also listen on ::1, which
  Windows tries first for `localhost`. The maintainer capture scripts refuse
  Windows, where their owner-only file modes protect nothing.

## 1.10.2 (2026-11-17) - Stricter dates and lesson cells; cache fixes

- Dates followed by a weekday label, such as `2026-11-15 (ndz.)` in grade and
  point-grade tooltips, now fail as `PARSE` when the label names another day
  of the week (`2026-11-15 (pon.)`), as homework dates already did. Both
  Sunday labels, `ndz.` and `nd.`, are still accepted, and dates without a
  label are unchanged (#178).
- Completed lessons: a subject/teacher cell with more than one comma (such as
  `Biology, advanced, Teacher`) now fails the read as a parse error. It used to
  keep the whole cell as the subject and drop the teacher (#177).
- Attendance frequency: a lesson or subject collection that fails to parse, is
  denied or is too large is no longer cached as an empty map for an hour, which
  made every later `subject_frequency` call look up each lesson on its own. The
  next call reads the collection again; parsed collections keep their one-hour
  lifetime (#176).
- The per-account result cache and the attendance metadata cache drop the
  entry refreshed longest ago when full. They used to drop the entry stored
  first, even if it had just been read again (#175).

## 1.10.1 (2026-11-15) - Descriptive grades shown as grade boxes

Thank you, @sanyok-ua, for the sanitized pages on #76 that showed this layout (#173).

- Grades: a new-schema descriptive table whose semester cells hold grade boxes
  (such as `O` or `C+`) and whose hidden detail rows the page already filled
  made every grades read fail with `UnsupportedCapabilityError`. The boxes are
  now `DescriptiveGrade`s in `descriptive` (kind `CURRENT`, no `href`), with
  `Obszar oceniania`, `Umiejętność`, `Data`, `Nauczyciel`, `Dodał` and
  `Komentarz` in `metadata`, and no view makes a gateway request for such a
  table. The detail rows must list the same grades, value and date, in the
  same order. A detail grade with `Treść oceny` text, which the boxes do not
  carry, a missing, extra or empty detail row, other columns, a semester cell
  with other content, or a table mixing layouts still fails closed. So does a
  table with empty script hooks whose detail rows hold a table, which used to
  go on to the gateway read and could have counted grades twice.
- `Obszar oceniania` and `Umiejętność` are known tooltip labels
  (`config.TOOLTIP_LABELS`), so failure diagnostics show them by name.
- The layout follows two sanitized pages the reporter checked with
  `inspect_page`, with original fixtures. None of the owner's four logins shows
  it; their live grade reads gave the same counts with and without the change.

## 1.10.0 (2026-11-13) - Behaviour points and e-Justifications

Thank you, @sanyok-ua, for reporting #76 and asking for behaviour points as a
value. Existing signatures are unchanged; the additions are listed below.

- Grades: `GradeRecords.behaviour_points` and `GradeWindow.behaviour_points`
  hold the `Zachowanie` row's points (#138), apart from grades, as
  `BehaviourPoints(semester, tally, entries)` with `BehaviourPointEntry(points,
  detail_id, category, day, metadata)`. The tally is the integer the cell
  shows; it is not interpreted as starting points or a running total, and
  entries are never summed. A window keeps an item with an entry inside it,
  with only those entries. Pages without points give `()`; grades, averages and
  notification identities do not change.
- Grades: a point entry's tooltip is now read. A label other than `Zakres od`,
  `Zakres do`, `Data wystawienia`, `Dodał` and `Komentarz`
  (`config.BEHAVIOUR_POINT_LABELS`), a missing first line or a missing date
  raises `ParseError`; before, the tooltip was not read and such a page
  parsed. So does a point table showing different points for the same period.
  A tally alone in a cell spanning both periods still parses and gives no
  item, since its period would be a guess.
- Point entries count toward `GRADE_MAX_RECORDS` with the grades; an item the
  point table repeats counts once.
- `inspect_page grades` reports `behaviour_points` and
  `behaviour_point_entries` counts.
- The layout follows two schools' pages seen offline on 2026-10-18 with
  original synthetic fixtures; no live login with points was available.

- New read `AccountClient.justifications()` returns the e-Justifications list
  (`/eusprawiedliwienia`) as typed `Justifications`: the page's default window
  (`window_start`, `window_end`) and each `Justification` with its period or
  day and lessons, absence count, content, notified teachers, sent time,
  `JustificationStatus` and the decider's name. One GET, no filter POST; older
  entries may be missing. Structure observed on two parent logins on
  2026-11-13 (issue #137).
- `justifications()` sends its request only for a login whose identity
  reports `Me.Account.GroupId` 5 (both parent logins observed). Any other or
  missing group raises `UnsupportedCapabilityError` with no request: opening
  the list on a student login (`GroupId` 8) ends its session (owner live
  check, 2026-11-13). A parent login that gets the logged-out page signs in
  again once, as for any read. `GroupId` is parsed internally as an optional
  integer; `Identity` is unchanged.
- New route `justifications` in `config.ENDPOINTS` and the OpenAPI contract;
  `inspect_page justifications`; the list's header labels are named in failure
  diagnostics.
- Weekly live check: new step `justifications` (slot 0 `any`, slot 1
  `unavailable`).

Other changes:

- Gateway grades: the pagination check reads the member recorded on
  2026-11-13 (`pagination` = `{limit, page, total}` integers) and nothing else,
  instead of guessing key names. A total above the items received or a page
  other than 1 still fails as `UNSUPPORTED_CAPABILITY`; non-integer or
  inconsistent values fail as `PARSE`. A PartialGrades response without the
  member is rejected; Subjects (no member) parses. Users now validates the
  member when present. Requests are unchanged (#136).

## 1.9.0 (2026-11-08) - Grade IDs and correction links

Thank you, @nawa, for raising krzysztofbury/librus-mcp#88 with a clear
description of the markup and the use case. Existing signatures are
unchanged; the additions are listed below.

- Grades: `NumericGrade.grade_id` and `DescriptiveGrade.grade_id` give each
  ordinary grade its stable Librus ID from its detail link. They are computed
  properties, like `formative_id`, so stored notification identities do not
  change. The new `config.GRADE_DETAIL_PATH_PREFIX` is recognised, never
  requested.
- Grades: `GradeRecords.corrections` and `GradeWindow.corrections` link a
  corrected grade to its corrections. Each `GradeCorrection(subject,
  semester, grade_ids)` lists, original first, the grades the all view shows
  in one correction bracket (seen live on 2026-11-08 on a student and a parent
  login, structure only). The week view showed no brackets, so its
  `corrections` came back empty: there it means "not shown", not "not
  corrected". Chains of more than two grades are accepted.
- `inspect_page grades` reports the number of `corrections`.
- Grades: a bracket in a layout not seen live (unbalanced, nested, around a
  single grade, with attributes, outside the grade cell, or around a point,
  formative or unlinked entry) now raises `ParseError`. Before, the brackets
  were ignored and such a page parsed.
- Grades: failure diagnostics show correction brackets as `'['` and `']'`
  instead of masked text.
- Docs: 1.8.4 described a week-view grade with two `Poprawa oceny` lines as
  correcting two grades. A structure-only comparison with the all view shows
  both lines name the same original, the first ending in a comma, so the
  repeated line is not a record of several corrected grades. Parsing is
  unchanged; `contracts/grades.md` and the config comment are corrected.

## 1.8.4 (2026-11-08) - Multi-line formative tooltips, grade checks in every view, calendar consent

Signatures are unchanged.

- Grades: the week and last-login views run the same new-schema descriptive
  table checks as the all view (#123). They used to return summaries or
  nothing for a table the all view rejects: blank or classed semester cells,
  a filled table with gateway detail rows, mixed layouts or rows of more than
  one student. Notification polls read the last-login view, so such a page
  now fails the poll instead of passing silently. Only the all view with
  empty `gradesCell` hooks reads the gateway, as before.
- Grades: a formative entry in the grade grid whose tooltip carries a
  multi-line assessment text after `Ocena` no longer fails every grade read of
  the login with `ParseError`. Found on two of the owner's logins by the live
  check for this release (2026-11-08); 1.8.3 fails the same way. Unlabelled
  lines continue `Ocena`, or a teacher-written field, with newlines. Tooltips
  that already parsed keep the same metadata, so notification identities do
  not change; the same lines in an ordinary grade's tooltip still fail.
- Grades: a grade that corrects two earlier grades no longer fails the week
  view with `ParseError`. Its tooltip lists one `Poprawa oceny` line per
  corrected grade (seen live on 2026-11-08 in the week view of two owner
  logins); the values are kept in order in one metadata pair, joined by a
  newline. Other repeated labels still fail.
- Notifications (krzysztofbury/librus-mcp#91): polling `AGENDA` without
  `allow_consume_events=True` when no stored raw batch can be replayed, and
  `consume_schedule_events()` with
  `allow_consume_events=False`, raise `ConsentRequiredError` instead of a
  plain invalid input, so a caller can ask the user. Nothing is requested
  either way. `except InvalidInputError` still catches it; code comparing
  `kind` with `INVALID_INPUT` sees the new kind. Repeated categories and a
  non-boolean flag stay `InvalidInputError`.
- Docs: `API.md`, the `grades()` docstring and `contracts/grades.md` describe
  both new-schema table layouts, which views read the gateway, and behaviour
  grade symbols (#124).
- The weekly live check also reads the week and last-login grade views.

## 1.8.3 (2026-11-06) - Reported grade, attendance and announcement layouts

Thank you, @wiktorw and @Witoso, for the reports and the careful synthetic
reproductions. Signatures are unchanged.

- Announcements: "Aktualnie brak ogłoszeń" is an empty page; it used to fail
  as `ParseError` and stop notification polls (#120, reported by @Witoso).
- Grades: a behaviour-row entry with a grade symbol such as `wz`, linking to
  a behaviour detail, is a `NumericGrade`. Its tooltip's unlabelled first
  line, such as `wzorowe`, is the `category`, as a point entry's first line
  names its category; the day is `Data wystawienia` and `Dodał` stays in
  `metadata`. The whole grades read used to fail (#114, reported by @wiktorw).
- Grades: a new-schema descriptive table whose semester cells already hold
  plain text, such as `5` or `Brak ocen`, is read as undated semester
  summaries and makes no gateway request. The all view used to fail with
  `UnsupportedCapabilityError` (#115, reported by @wiktorw). Blank cells,
  cells with attributes or markup, mixed layouts and filled tables with
  gateway detail rows still fail.
- Grades: the new-schema table's header row is no longer read as a subject
  named "Przedmiot" with "Okres 1" and "Okres 2" summaries.
- Attendance: an absence excused through the e-Usprawiedliwienia module
  carries a fixed notice line in its tooltip, which failed every attendance
  read with `ParseError` (observed live on 2026-11-06 on two logins). The
  notice is now the metadata pair `("Usprawiedliwienie", "dodane za pomocą
  modułu e-Usprawiedliwienia")`; other unlabelled lines still fail.
- `inspect_page grades` also runs the new-schema table check that `grades()`
  runs in the all view, so a saved page reproduces such a failure offline.

The #114 and #115 layouts come from the reporters' synthetic examples, not an
observed page: the owner's logins have neither. Live checks show they cause no
regression, not that the fix matches every school's page.

## 1.8.2 (2026-11-01) - Modern session kept across cancels, honest User-Agent

- A cancelled modern mailbox read or a reached limit no longer drops the modern
  session, so the next call needs no new launch. Other failures still drop it,
  an unrecognized body and a cookie limit, which empties the jar, included.
- The `User-Agent` carries the package version; it said 0.4 since that release.
- `config.ATTENDANCE_RESULT_CACHE_SIZE` is renamed `ACCOUNT_RESULT_CACHE_SIZE`:
  it caps every cached read of an account.

## 1.8.1 (2026-10-29) - Session recovery, lucky number, consent error and diagnostics

Signatures are unchanged; one error kind is added.

- Session recovery: for a session it no longer knows, Synergia answers every
  page read with status 200 and a "Brak dostępu" page instead of a login
  redirect (observed 2026-10-29). Up to 1.8.0 every read then failed as
  `ParseError`, and kept failing until the client was recreated: the
  profile's `parse_profile` failure a tester reported. Such a page now counts
  as expiry: a read without an account effect signs in again and is repeated
  once, view-selection POSTs included, since the page shows the request was
  not applied. Opening a received message (mark-read) is not repeated; it
  fails as `SessionExpiredError` and the next call signs in. A session that
  has just signed in and gets the page, or a repeat that gets it again, fails
  as `ParseError` and cools down for 60 seconds, so a page that stays does
  not sign in on every call. Verified live by invalidating the session
  cookies: student information, notification counts, grades, timetable,
  attendance, homework and legacy messages each recovered with one login.
- Student information: the lucky number is read from the page header
  (`span.luckyNumber`). Up to 1.8.0 the parser looked for an element ID the
  page does not use, so `lucky_number` was always `UNAVAILABLE`. An empty
  marker or "?" (reported where no number is drawn; neither observed) stays
  `UNAVAILABLE` instead of failing the read.
- `describe_failure` summarizes a whole page held by the failing frame, after
  the elements nearest the failure: body text length, Synergia menu and
  header presence, title, headings, notices, forms and input types, and the
  first tables row by row, instead of the start of the page head. Profile
  labels, the login owner's row labels and known page notices are shown by
  name, so a login or error page is told apart from a changed layout.
- `ErrorKind.CONSENT_REQUIRED` and `ConsentRequiredError`, a subclass of
  `InvalidInputError`: opening a received message without
  `allow_mark_read=True` raises it instead of a plain invalid input, so a
  caller can ask the user rather than treat the message as unreadable.
  `except InvalidInputError` still catches it; code comparing `kind` with
  `INVALID_INPUT` sees the new kind.
- `DiagnosticEvent.http_status`: the HTTP status of the operation's last
  checked read response, also logged by `logging_sink`. A read that fails as
  `PARSE` at the response check now says whether it was a 2xx other than 200
  or a 200 of another media type.
- `inspect_page profile FILE` checks a saved information page. A page source
  saved as a macOS TextEdit document is named as such.

## 1.8.0 (2026-10-28) - Failure diagnostics and gateway descriptive grades

Errors still carry only their kind; new helpers say where a failure happened
without page data. Schools on the new descriptive grading schema get their
gateway grades.

### Failure diagnostics

- `diagnostics.failure_frames(error)` returns the failure's code locations
  (`module:function:line`, the original site last) from its traceback, through
  the parser thread, re-raises and a context suppressed with `from None`.
- `diagnostics.describe_failure(error)` returns the page structure around the
  failure: element path, tags, safe class tokens, known tooltip labels and
  lengths, with every text and attribute value masked unless it equals a parser
  constant. It names, for example, the unlabelled tooltip line that broke a
  read.
- `python -m librus_python_api.inspect_page {grades,final-grades} FILE` parses a
  saved page or copied table offline and prints counts or the failure report.
- `DiagnosticEvent.frames` carries the code locations to diagnostic sinks, and
  `logging_sink` logs them.
- `config.TOOLTIP_LABELS` lists the tooltip labels diagnostics may show by name.

### Gateway descriptive grades

Reads the grades of schools on the new descriptive grading schema, whose
grades page renders a subject table with empty semester cells and loads the
grades from gateway JSON routes. Routes and field names come from public client
code and the official page script. A first authorized live read on 2026-10-28
parsed four populated records on one school's login and showed the page
layout below (issue #73).

- Grades: in the `ALL` view, a page with the new-schema table adds its gateway
  grades to `GradeRecords.descriptive` as `DescriptiveGrade` records, which
  grade windows filter by date. The read makes three more requests, or five
  when there are grades, under the same session and budget. Public types and
  signatures are unchanged and `DescriptiveGrade` has no new field.
- Grades: `WEEK` and `LAST_LOGIN` make no gateway request and do not include
  these grades, so notifications do not report them yet.
- Grades: a gateway error, unknown subject, grade without a value, malformed
  or oversized response, unknown table layout or a pagination member showing
  more items fails the whole all-view read on such a page, instead of
  returning it without these grades. Pages without the table are unchanged.
  A refused gateway route (403) is `UnsupportedCapabilityError`, so it does
  not put the week and last-login views into the access-denied cooldown.
- Upstream contract: five source-informed gateway operations; the two that
  take an account identifier accept `[A-Za-z0-9_-]{1,128}`, every other
  `{id}` route stays numeric.
- Live check: the weekly grade checks and `scripts/live_capture.py` declare
  the five gateway routes.
- The page may hold an unclosed, row-less table of the same class before the
  real one, and the real table has a period header row, hidden details rows
  and a footer; only a table with subject rows of its own is read.

## 1.7.1 (2026-10-27) - Observed point-grade page and multi-line comments

Fixes for layouts 1.7.0 rejected with `ParseError`, established from an
affected school's real point-grade page and a live grade read. Public types
and signatures are unchanged.

- Grades: a teacher's multi-line `Komentarz` continues on unlabelled tooltip
  lines and is kept with its line breaks. Every grade read of an account with
  such a comment failed in all releases up to 1.7.0; any other unlabelled
  tooltip line still fails.
- Point grades: a formative entry among the point entries is accepted as the
  formative mirror it is; the empty footer row wider than the table is
  skipped; titles that break their own label (`Ocena śródroczna <br> z
  pierwszego okresu`) name the period columns, so point midterm grades are
  read. These rules apply to point tables only.
- Formative assessments: assessment text may contain line breaks. 1.7.0 and
  earlier failed such a table with `UnsupportedCapabilityError`.

## 1.7.0 (2026-10-27) - Point grades

Reads the "Oceny punktowe" table that point-grade schools show on the grades
page. Its presence made `grades()`, `grades_window()` and `final_grades()` fail
with `ParseError` for those accounts. The layout was established offline from
a relayed screenshot and a public issue report; live qualification on a
point-grade account is pending.

- Grades: point entries are returned in `numeric` with their raw score, scale
  category and tooltip fields. The new computed `NumericGrade.point_grade_id`
  property identifies them. It is not a field, so notification identities are
  unchanged. A current point entry without its point-grade detail link fails
  instead of passing as a grade symbol.
- Grades: the new `GradeRecords.point_results` holds the "Wyn." period
  results on the score scale. They are never merged into `averages`, which
  stay the ordinary grade-scale means.
- Grades: a period grade that both tables show is one record.
- Final grades: a point table with titled summary columns (midterm, predicted
  or annual) adds its subjects; a missing column is unavailable. For a subject
  in both tables, each value is merged on its own: an assigned value fills an
  unassigned one, equal values are one value and two different assigned values
  fail.
- More than one point table, duplicate point subjects, misaligned rows and an
  ordinary grade table without an annual column fail instead of returning
  partial output.

## 1.6.4 (2026-10-26) - Message body rendering security fix

Fixes a denial of service in message body rendering. Public types, signatures
and parser behaviour are unchanged.

- Security (GHSA-c9qq-qqr2-hf23, CWE-1333): `modern_message_content` decided
  whether a body is an XML `Message` wrapper with a regular expression that
  backtracked exponentially over a run of XML comments or processing
  instructions with no wrapper after it. A body of a few hundred bytes, which any
  Librus user can send, blocked the calling thread for minutes; that includes
  every client that renders received messages, such as librus-mcp. A single
  linear scan now makes the same decision: it accepts exactly the inputs the
  expression accepted, so routing between the XML and HTML readers is
  unchanged. All releases up to 1.6.3 are affected.
- Development lock: virtualenv 21.14.13 fixes CVE-2026-115586, pre-commit 4.7.0
  and ruff 0.17.1. None is a runtime dependency.
- CI and release workflows use setup-uv 10.3.2 and pypi-publish 1.14.3. The
  publish action up to 1.14.2 trusted the revoked emSign root CA in the
  Sigstore chain used for Trusted Publishing (GHSA-5xjx-3w67-w9x9).
- SECURITY.md adds GitHub private vulnerability reporting beside email and lists
  the repository protections; Dependabot runs on a fixed weekly schedule.

## 1.6.3 (2026-10-22) - Dependency security update

Raises dependency floors and tooling pins past published advisories. Public
types, signatures and parser behaviour are unchanged.

- Runtime: require `aiohttp>=3.14.4`. Earlier 3.14 releases are affected by
  GHSA-494j-54xm-rwp3 (a Secure cookie in the shared cookie jar could be sent
  over plain HTTP) and GHSA-gx76-c99x-2c96 (a subdomain could strip the
  host-only flag from a parent-domain cookie), both relevant to the client
  cookie jar, plus server-side advisories that this client does not reach. The
  lock already used 3.14.5; the floor stops a resolver from choosing an affected
  release.
- Development lock: certifi 2026.10.19 drops the compromised emSign ECC Root CA
  G3 (GHSA-6q48-6c7w-9gw2), and virtualenv 21.14.12 fixes activation-script and
  path quoting advisories. Neither is a runtime dependency.
- CI and release workflows pin uv 0.13.5 with per-platform checksums. uv 0.12.7
  trusted the same compromised root (GHSA-hq85-5cpj-mr62) and could write
  outside the install prefix on Windows (GHSA-2cv4-cqwr-gwf7). The lockfile
  format revision moves from 3 to 5 with no resolution change.

## 1.6.2 (2026-10-19) - School layout variants and behaviour points

Fixes for completed-lesson and grade pages that 1.6.1 rejected with
`ParseError`. The layouts were observed offline in owner-provided pages and one
issue report; the guarded live gate for them is pending. Public types and
signatures are unchanged.

- Completed lessons: accept the item range after the page count
  (`Strona 1 z 3 Pozycje 1..20 z 47`) and require it to match the parsed rows;
  ignore the `decorated filters` date-filter table; locate the optional
  `e-Tablica` column by its header label (nonempty cells raise
  `UnsupportedCapabilityError`); skip a blank full-width closing row.
- Completed lessons: strip whitespace and line breaks around the subject/teacher
  comma, so `<b>Subject</b>, <br>Teacher` no longer yields the whole cell as the
  subject with no teacher.
- Grades: recognize behaviour points in the `Zachowanie` row (a starting-points
  or running-total tooltip, and point entries linking to behaviour details).
  They are validated and not returned as grades, so the whole grade read no
  longer fails on them (#76). Other content beside the points tooltip still
  fails.
- Internal: share aiohttp session setup and message send dispatch in the
  transport, remove an unused recipient constant, orphaned 0.4.x qualification
  scripts and dead test-support code, and correct stale status sentences in the
  contracts. Behaviour is unchanged.
- Development dependencies and pinned GitHub Actions are updated; runtime
  dependency ranges are unchanged.

## 1.6.1 (2026-10-12) - Sunday grade dates and calendar closures

- Accept both observed Sunday tooltip labels, `nd.` and `ndz.`, while retaining
  the original grade metadata and strict rejection of unknown date suffixes.
- Preserve calendar closure events whose handler targets the separate closure
  details page. Such events retain their text and date with `reference=None`;
  they are never misrouted to ordinary agenda details or fetched automatically.
- Add regressions based on guarded structure-only observations with independently
  authored text and IDs. Unknown closure handlers still fail closed.

## 1.6.0 (2026-10-09) - Class free days and capability outcomes

Compatible minor release with a new typed module-unavailable outcome. Consumers
matching error kinds exhaustively should handle `module_unavailable`.

- Add the bounded, account-isolated `class_free_days()` gateway read, frozen
  `ClassFreeDays`/`ClassFreeDay` results and a guarded weekly check.
- Recognize the exact module-unavailable redirect and page notice as
  `ModuleUnavailableError`, separate from disabled views and parser failures.
- Add an independent live-check freshness job to the dependency-drift workflow.
- Add reproducible targeted guard mutations and representative loopback load
  measurements with scoped numerical thresholds. See [quality evidence](contracts/quality-evidence.md).

## 1.5.0 (2026-10-08) - Sent receipts with a recipient class column

Compatible minor release. Existing fields, results and the two-column receipt
layout are unchanged.

- Read sent-message individual receipt tables that add a middle class-label
  column (recipient, class, status). Such a sent open previously failed with
  `UNSUPPORTED_CAPABILITY` (#60).
- Add `MessageRecipientReceipt.recipient_class` (default `None`, hidden from
  repr): the displayed class label, or `None` without that column or when its
  cell is empty. Consumers serializing receipts field by field see one new key.
- Rows of one receipt table must share one layout; mixed or other widths still
  fail. Class labels count toward the existing receipt text bounds.

## 1.4.0 (2026-10-08) - Formative assessments and the observation card

Compatible minor release. Existing fields, results and stored notification
identities are unchanged. One new failure mode: a page whose formative table
is recognised but uses unknown markup (for example an empty-state row, markup
inside the assessment text or a stray formative link) now fails the grades
read instead of being ignored, rather than returning partial output.

- Add `GradeRecords.formative` and `GradeWindow.formative`: `FormativeGrade`
  records from the grades page's "Oceny kształtujące" table, including the
  "KARTA SPOSTRZEŻEŃ" observation card, read from the page `grades()` already
  fetches. No request is added; formative detail links are never followed.
- Add the computed `formative_id` property to `NumericGrade` and
  `DescriptiveGrade`, identifying grid records that mirror a formative item.
  It is not a dataclass field, so grade notification identities stay stable.
- Reject unknown formative markup and stray formative links instead of
  dropping them; a page without the section has no formative items.
- The weekly live check reports formative counts for the grades step.

## 1.3.0 (2026-10-07) - School-year archive read

Compatible minor release. Existing calls and results are unchanged.

- Add `AccountClient.school_year_archive()` and frozen per-year records for
  subject marks, descriptive text, raw behaviour cells, absence counts and
  dated achievements. One read-only GET covers all earlier years without year
  selection, chart requests or fetching grade-detail links.
- Apply the shared account-isolated cache, coalescing, recovery and budgets.
  Reject ambiguous tables, unknown markup and exceeded bounds without partial
  output. Preserve empty marks and school-provided year-end values.
- Add guarded weekly archive coverage with redacted year counts. Older pinned
  libraries without the method skip this check. Installed live checks passed
  on two parent logins, covering populated and explicit empty archives with
  unchanged notification counters. Broader school-layout support is unqualified.
- Recognize the observed `Brak danych` empty notice and the malformed HTML
  chart container after the achievements footer. Nested tabular data still fails.
- Record the #40 grade-detail finding: the observed page added no fields beyond
  the list tooltip, so no separate grade-detail read is introduced.

## 1.2.1 (2026-10-06) - Live fixes for archive listing and teacher subjects

Compatible patch release found by the new pre-publication live check. 1.1.0 and
1.2.0 were tagged but not published to PyPI because that check failed.

- List the modern archive mailbox. Live archive pages report
  `archivingInProgress: true` while listing normally, and 1.1.0/1.2.0 treated
  that as unsupported, so every archive read failed. Archive pages and
  collections now report it as `archiving_in_progress`; the current mailbox
  still refuses the flag.
- Collapse identical repeated rows in `modern_teacher_subjects()` instead of
  failing with `PARSE`.

## 1.2.0 (2026-10-06) - Modern correspondent filters and teacher subjects

Compatible minor release. Existing calls and results are unchanged; new fields
have defaults.

- Add `modern_correspondents(folder)`, listing the senders (received) or
  receivers (sent) the modern mailbox can be filtered by.
- Filter `modern_messages_page()` and `modern_messages()` by `correspondent=`
  and, for received messages, `unread_only=True`, using the web app's own
  query filters. Pages, collections and cursors record the filter; a cursor
  never continues a differently filtered list. The archive mailbox does not
  accept filters.
- Add `modern_teacher_subjects()`, pairing teachers' modern account IDs with
  the subjects they teach the student.

## 1.1.0 (2026-10-06) - Modern archive mailbox and unread counts

Compatible minor release. Existing calls and results are unchanged; new fields
have defaults.

- List the modern archive mailbox (earlier school years) with
  `modern_messages_page(..., archived=True)` and `modern_messages(...,
  archived=True)`. Pages, collections, cursors and message references gain an
  `archived` field (default `False`), and a cursor never continues the other
  mailbox. Opening an archived message raises `UNSUPPORTED_CAPABILITY` until an
  archived content route is established.
- Add `modern_unread_counts()`, returning `ModernUnreadCounts` with current and
  archive `ModernUnreadFolders` counters (inbox, notes, alerts, substitutions,
  absences, justifications, trash) from the modern mailbox's own counter route.
  It opens no message.

## 1.0.3 (2026-10-06) - Notification counts for parent logins

Compatible patch release. The public library API is unchanged.

- Read `notification_counts()` from the information page (`/informacja`), which
  every login can open, instead of the student landing route `/uczen/index`.
  That route returned 403 for a parent login in a live check, and the session
  was unusable afterwards. The counters come from the menu shared by every
  page, so the result is unchanged for student logins. The read is now
  retry-safe: a proven session expiry is recovered once.
- Count the modern messages launcher link (`/wiadomosci3`) as the messages
  category. Before, schools linking it showed no messages counter.
- Keep `/uczen/index` only as an accepted login redirect target. It is never
  requested directly.

## 1.0.2 (2026-10-06) - Faster shared request policy

Compatible patch release. The public library API is unchanged.

- Raise the default `SchedulerLimits` to 10 requests/second, a shared burst of
  20 and four simultaneous requests across the service (from 5, 10 and 2).
  Each login still runs one request at a time, queue limits are unchanged, and
  429/503 responses still pause all traffic and resume without a burst. Measured
  with the MCP consumer on four logins, the earlier policy made real workloads
  about 35% slower than the unthrottled apix-based client. Pass explicit lower
  `SchedulerLimits` where stricter traffic is required.

## 1.0.1 (2026-10-06) - Bounded subject frequency and reliability fixes

Compatible patch release. The public library API is unchanged.

- Resolve subject-frequency lesson and subject names from the gateway `Lessons`
  and `Subjects` collections, read once per login session and cached for the
  existing one-hour TTL. A cold call now costs three requests regardless of how
  many lessons and subjects a student has. Before, it cost one request per unique
  lesson plus one per subject, which exceeded the default 32-request operation
  budget near 15 subjects and failed with `LIMIT`. References missing from a
  collection keep the strict per-reference routes. An unavailable, denied,
  oversized or malformed collection falls back to them; deadlines, budgets and
  cancellation still propagate.
- Report a published attachment as published when removing the private temporary
  name fails after the atomic link commit, instead of raising `STORAGE` for a
  complete file. The inert temporary file may remain.
- Wait up to one second, not 100 ms, for another process's SQLite write lock in
  ordinary store operations. Several local processes commonly share one store;
  final saves after upstream side effects keep their five-second wait.

## 1.0.0 (2026-10-05) - Stable native library API

Freeze the documented library API and compatibility policy for consumers moving
to native contracts. This is a library release, not proof of completed MCP 2.0
cutover or universal live-school compatibility. Existing school/layout limitations
and separately authorized live checks remain explicit. No live requests or
production-state migration occur during release qualification.

- Require sealed Windows disk qualification in addition to Linux/macOS release
  checks, on Python 3.13/3.14 with locked and newest permitted dependencies.
- Preserve explicit account keys, format-3 state and conservative UNKNOWN sending
  history. No automatic old-store import, silent notification reset or rollback.

- Support optional Windows disk workflows on fixed local NTFS: private protected
  inheritable ACLs, pinned directory/ancestor handles, cross-process notification
  locks and complete non-overwriting attachment publication by handle. Add explicit
  private attachment-directory preparation and Windows-only pywin32/tzdata runtime
  dependencies. Reject network namespaces, unsafe ACLs and reparse-point paths.

- Add compact, account-bound offline notification recovery status and pending-batch
  lookup. Discover original categories/backend/receipt, retained raw progress and
  uncertain consumption without remembered selections or implicit acknowledgement.

- Add a neutral offline notification bootstrap API for explicitly mapped baseline
  IDs and consumed historical events. Report unmapped IDs without writes; atomically
  stage bounded pending history with explicit missing provenance. Preserve restart,
  archive round-trip and acknowledgement without fabricating native metadata.

- Add explicit legacy/modern mailbox selection to durable notification workflows.
  Modern summaries use their own canonical ID domain; pending batches retain their
  original source across restart and archive import. Existing legacy IDs and
  format-3 state remain readable without reset or rewriting seen history.

## 1.0.0rc1 (2026-10-05) - Library-only release candidate

First candidate prepared for PyPI Trusted Publishing. The supported library API
is unchanged from 0.7.0; this is a beta prerelease, not stable 1.0 acceptance or
an MCP backend cutover.

- Add manual, approval-gated publishing with sealed wheel/sdist qualification on
  Linux/macOS and Python 3.13/3.14, using locked and newest permitted dependencies.
- Add public distribution checksum confirmation, installed runtime smokes, weekly
  dependency-drift checks and documented release recovery.
- Retain required application context keys and persistence/archive format 3.
  Older stores are refused without modification; automatic migration is absent.

MCP integration, durable-state migration/rollback and broader live qualification
remain unfinished. Behaviour notes and observation cards are not implemented;
some communication layouts and read-once operations remain unqualified. No live
Librus calls or message sends are part of release preparation or publishing.

## 0.7.0 (2026-10-05) - Application-keyed contexts and package usability

Pre-1.0 breaking changes: service construction now requires `context_key`, and
old persistent stores/notification archives need explicit migration outside this
release. See [the upgrade guide](contracts/account-context.md).

- Replace the public unkeyed login digest with domain-separated HMAC-SHA256 using
  a required application-owned 32-byte key. Password rotation remains stable;
  key changes deliberately change the namespace. No implicit key generation.
- Advance SQLite and notification archive formats to 3. Refuse older formats
  without reset or automatic migration, preserving old pending/UNKNOWN records.
- Remove Loguru from dependencies and replace the optional `loguru_sink` with
  standard-library `logging_sink`. The inspected MCP source and manifest do not
  use Loguru; custom diagnostic callbacks remain supported.
- Mark the package Beta with AsyncIO and POSIX/macOS classifiers. Document Linux
  qualification and the POSIX requirement for persistence/attachment publication;
  stores fail explicitly on unsupported platforms before creating files.
- Ship a lean sdist with runtime sources, build metadata and user documentation;
  exclude agent instructions, roadmap, capture scripts, tests and evidence logs.
  Check built archive contents and metadata in CI.
- Rewrite the README around installation, first requests, common tasks, error
  handling and upgrades. Execute its Python examples against offline HTTP fixtures.

No PyPI publication or live Librus access is included.

## 0.6.1 (2026-10-05) - Pre-1.0 readiness review

No public API, wire contract or storage format change. Offline only.

- Remove the unused `tenacity` runtime dependency.
- `publish_attachment` reports UNSUPPORTED_CAPABILITY on platforms without
  `os.O_DIRECTORY`/`os.O_NOFOLLOW` instead of failing with a raw AttributeError;
  directory-relative no-follow opens are its safety boundary (POSIX only).
- Remove the offline reference-client comparison scripts. Their recorded results
  stay in VERIFICATION.md and `release-evidence/`; the scripts remain in Git
  history. Documentation outside the validation records now calls that client
  "the reference client"; provenance is in VERIFICATION.md.
- Documentation: received-mailbox pagination evidence (observed live in 0.4.5)
  is no longer described as unqualified in the contract and OpenAPI note; API.md
  lists the attachment idle timeout and warns that `AccountContext.identifier` is
  an unsalted login-derived hash; README links are absolute so they work on PyPI.

## 0.6.0 (2026-10-04) - Native MCP 2.0 foundations

- Add `DetailField`/`DetailFieldKey` and stable-key `normalized_fields` to agenda,
  homework and attendance details. Preserve unknown/raw values and reject
  ambiguous labels before caching. No new upstream operation is introduced.
- Keep original detail constructor arguments and equality/hash semantics:
  derived normalized metadata defaults to an empty tuple for manually constructed
  results and does not participate in equality. Service results populate it.
- Target a direct native MCP 2.0 migration, replacing the planned intermediate
  MCP 1.x compatibility layer. Review all 18 consumer roadmap items and retain
  explicit durable-state migration, rollback and send-uncertainty safeguards.
- Add typed `HomeworkRangeRequest` and bounded `homework_range()` aggregation
  across disjoint monthly selections, under one total budget. Conflicting duplicate
  references and later failures produce errors, never partial cached success.
- Grade/attendance windows accept optional date boundaries and explicit upstream
  views, retain the selected view, and accept dates at most 370 days apart.
- Reject non-standard non-finite JSON constants and overflowing decoded numbers,
  including unknown fields. Four identity regressions fail before the correction.
- Extend modern sent/archive/zero-byte attachment publication proof offline.
- Record the MCP tool/type cutover matrix and Snyk-based security/architecture
  review. Populated notes, observation cards and further live qualification remain
  evidence-dependent; no consumer migration or new live access is included.

Compatibility: existing method calls and raw detail fields remain supported.
Dataclass serialization includes additive `normalized_fields` and window `view`
metadata; consumers needing exact wire schemas must project fields explicitly.
Window boundary annotations now allow `None` for new open-ended calls; existing
date-bounded calls still return their supplied dates. Non-finite JSON and
ambiguous detail labels now raise parse errors rather than accepting invalid
upstream data. This is a local-first release, not a PyPI publication.

## 0.5.0 (2026-10-04) - Modern live qualification

- Bounded server-selected numbered handoff namespaces, preserving exact origin,
  login, token, target/source and terminal checks without guessing or fallback.
- Identity-only bounded integer account-ID normalization before native owner/name
  comparison. Directory identifiers remain strict strings.
- Exact HTTP 201 JSON created/sent receipt acceptance, grounded in one separately
  approved dispatch and independent official-UI owner confirmation. Other positive
  hints remain UNKNOWN; no second send qualified this parser correction.
- Original wire/privacy/load/deadline/durable regressions and sanitized closed-scope
  evidence. No consumer migration, read-once consumption or publication.
- Same-PR continuation: optional atomic, non-overwriting local attachment file
  publication; modern mailbox pages and bounded continuation; consent-gated inert
  content/attachment metadata; ordinary school directory and virtual-query support.
  Source API live checks qualify only available inbox/outbox and directory branches.
  Final source, wheel and sdist qualification is recorded separately in
  `VERIFICATION.md`; download and receipt expansion is described below.
- Further same-PR expansion: explicit modern/archive attachment resolution and
  bounded credential-free streams; recipient read/null/unknown observations with
  unknown independent delivery status; plain/HTML/XML body decoding and inert
  withdrawn original metadata. Narrow live scopes qualify available mailbox
  layouts, a complete ordinary attachment and one consented mark-read transition.
  Unavailable directories/subgroups and unobserved archive/expanded receipt layouts
  remain explicit gates, without new sends or UNKNOWN history changes.
- Pre-merge review: recognize XML wrappers after a UTF-8 BOM or inert preamble,
  enforce their unique Content element and reject conflicting encoding declarations
  instead of silently corrupting text. Discovery accepts the explicitly supported
  combined parent/guardian type. Original HTTP regressions fail before these fixes.
  Malformed recipient-type values fail locally with `InvalidInputError` instead
  of leaking an untyped dictionary-key exception during send preparation.
- Synchronize README/TODO release status and OpenAPI capability/evidence notes;
  keep unavailable communication evidence tracked as C01-C05. Review is offline.

## 0.4.11 - Storage retention and communication review follow-ups

Offline-only S10(a-i), on a separate branch after the 0.4.10 merge.

- Explicit atomic `prune_seen` and `prune_send_history`, with no automatic age
  expiry. Uncertain/live sends, staged deliveries and reservations remain protected;
  accepted-send pruning needs explicit duplicate-risk opt-in. Retained raw replay
  can recover seen saturation without another consume; acknowledged raw prefix IDs
  remain protected until drain so archive imports preserve progress proof.
- Both SQLite schemas and neutral notification archives advance to version 2.
  Random durable per-store salts namespace persisted contexts, locks, raw digests
  and batches. Archive import validates then rebinds to the target salt. Version-1
  layouts refuse without reset or automatic migration; no production data changes.
- Exact modern-launch-to-native-login redirects report SESSION_EXPIRED. Every warm
  send freshly revalidates modern identity with one GET before its POST. Modern
  expiry/permission/parse failures clear only modern state, preserving valid legacy
  sessions. No modern read/send retry or replacement live authentication layout.
- `StaleCursorError` distinguishes detected mailbox/lesson continuation drift from
  malformed wire data. Full pager-less 50-row mailboxes refuse apparent completion.
  Unsupported attachment redirect shapes no longer install permission cooldown;
  foreign destinations and HTTP denials still fail closed. Origin, scheme and
  userinfo are checked before query, fragment, percent or backslash encoding, so
  a foreign destination is ACCESS_DENIED even when its shape is also unsupported.
- Paused attachment demand waits have an independent finite idle timeout (15 s
  default). Complete bounded send responses survive return-time deadline expiry;
  local receipt parsing has its own bounded deadline without granting more HTTP.
  External cancellation and incomplete-response UNKNOWN semantics remain intact.
- Original public-native loopback/SQLite/process/load and deterministic deadline
  regressions. Pre/post review is recorded in `contracts/review-followups.md`.
  MCP migration, live qualification, merge and publication remain separate gates.

## 0.4.10 - PR #13 review hardening

Fixes from an independent multi-agent review of the 0.4 series. Local-first;
no live Librus request, send or read-once consume was made.

- Legacy send acknowledgements tolerate the known legacy-module banner instead of
  reporting every send on a non-migrated account as UNKNOWN.
- Mid-page message cursors fingerprint row identities only, so a message opened
  (marked read) before resuming no longer raises a parse error.
- Final saves after an upstream side effect (read-once checkpoint, staged batch,
  acknowledgement, send outcome) wait up to `final_busy_timeout_seconds` (default
  5 s) for another context's SQLite write lock, instead of the 0.1 s default that
  could lose an already consumed read-once page.
- A post-claim send outcome save failure reports STORAGE, never LIMIT, which
  promises that no upstream work happened.
- Archive import rejects raw cursor progress past events missing from the seen
  set, and any progress without a known event total.
- The transport fails closed if aiohttp drops the private switch that prevents
  silent GET replays; transport close always closes every session.
- Capture scripts share a read-only transport base that refuses sends, modern
  authentication and read-once consumes, which bypass the per-request allowlist.
  Crosscheck expectation files are refused inside Git work trees, and their
  checks no longer rely on `assert`.
- New regression tests failed before each fix: send banner, read-state resume,
  real SQLite write-lock contention at post-consume and post-dispatch boundaries,
  import cursor tampering, concurrent same-login consume, capture refusals and
  official attachment destination rules.

## 0.4.9 - Optional notification persistence and replay

- Explicit native notification store/workflow with a private separate SQLite
  database, bounded POSIX process locks and no core/MCP storage dependency.
- Whole raw read-once envelopes commit before parsing; restart drains bounded
  local slices before another consume. Failed receipt/checkpoint keeps conservative
  uncertainty instead of replaying a potentially consumed upstream request.
- Durable batches require explicit delivery acknowledgement before atomically
  updating seen IDs/cursors. First-run/requested-category semantics and native
  canonical identities remain independent of MCP; delivery is at-least-once.
- Neutral exact-context/version-bound archive import/export into empty targets,
  retaining malformed raw bytes and rejecting inconsistent progress/delivery.
- Original real-SQLite/public-native loopback, process-loss/competition, cancellation,
  save-fault, capacity and representative load proofs. Existing send state remains
  unchanged; notification archives contain private data and are not encrypted.
- Modern authentication, broader coverage and live qualification move to the 0.5
  TODO. MCP migration, live operations, merge and publication remain separate gates.

## 0.4.8 - Optional durable send workflows

- Explicit optional SQLite store with private bounded files, versioned schema,
  cross-process transactions and cancellation-joined lifecycle, independent of MCP.
- Configured-login/backend/exact-submission-bound expiring confirmations, atomic
  single-use claims and durable outcomes. Persist hashes/status only, not message
  bodies, token plaintext, recipient labels, credentials or HTTP sessions.
- Claimed/unknown/accepted submissions block duplicate-preview/token bypass.
  Crash or final-save failure preserves uncertainty without replay or fallback.
- Original public legacy/modern loopback, competing-process, killed-sender,
  cancellation, fault, corruption, capacity and maximum-admission load proofs.
- MCP integration remains in its separate repository at backend migration time.
  Notification state/replay, manual reconciliation, live qualification and
  publication are not implemented or authorized by this increment.

## 0.4.7 - Explicit modern messaging backend

Local-first. No live credentialed operation, message or publication in this increment.

- Separate modern identity/type/council discovery, strict native-owner binding,
  account/backend-specific references and isolated modern session cookies.
- Exact bounded authentication handoff and six central routes with OpenAPI parity;
  no arbitrary redirect follow, legacy fallback or account-setting mutation.
- `prepare_modern_send` freezes plain-text input for the existing single-use
  attempt lifecycle. Fixed ordinary JSON uses recipient account IDs, UTF-8
  Base64, HTML-escaped body literals, null attachment storage and normal category.
- Modern 2xx is UNKNOWN, not inferred acceptance. Only allowlisted explicit
  source-informed denial codes on validation responses establish REJECTED.
  Response loss, cancellation, expiry and unqualified evidence never allow replay.
- Original two-origin loopback tests and independent Chromium plain-text rendering
  exercise installed runtime paths. Broader directory roles/layouts, modern
  content/attachments and positive acknowledgements remain unqualified.

## 0.4.6 - Single-use sending attempts

Local-first, offline qualification only. No live message sent or package published.

- Local immutable payload preparation and single-use execution with inspectable
  NOT_DISPATCHED, UNKNOWN, ACCEPTED and REJECTED outcomes.
- Dedicated write transport, fixed repeated-recipient form, encoded-byte/field
  limits and shared account/traffic budgets. No read cache/coalescing, replay,
  redirects, recipient lookup or fallback backend.
- Joined cancellation/shutdown preserve the attempt outcome. Unknown responses,
  response loss, expired sessions and post-dispatch limits never imply rejection
  or safe retry. Sent-list caches are conservatively invalidated at the boundary.
- Source-informed send request variant documented separately from sent-list
  pagination on the shared upstream URL, with validated OpenAPI parity.
- Original loopback fault proofs, four-account full-payload workload and optional
  inert same-byte Chromium/reference-client comparison. Live form/acknowledgement compatibility
  and the one-recipient manual test remain separately approved future work.

## 0.4.5 - Recipient and mailbox coverage

Local-first extension in the 0.4 PR; no sending or publication.

- Bounded group-choice discovery and account/type/selection-bound references,
  fixed nonzero-group forms and isolated cache keys. Populated subgroup dispatch
  is offline-qualified only; virtual classes remain disabled.
- Preserve the observed unnamed hidden recipient as `label=None`; report a
  class-unavailable notice as a typed capability error instead of an empty list.
- Sent content with absent correspondent metadata and ordered individual read
  receipts. No invented addressee, ID or aggregate timestamp; bounded whole results.
- Four-account ordinary discovery adds independently checked received pagination,
  five named recipient types, anonymous targets, empty group options and sent
  content. The reference client capability differences are classified rather than inherited.
- Original failure regressions, maximum receipt/body workloads and private
  Chromium expectations replayed against installed artifacts. Wider layouts,
  explicit empty recipients and populated subgroup semantics remain pending.

## 0.4.4 - Notification and checkpoint primitives

Local-first; no publication, sending or consumer migration. Read-once behavior
is qualified offline only and excluded from routine live checks.

- Typed token-scoped notification counts and three-string recent-event records,
  preserving event order/duplicates without library seen state or hashes.
- Explicitly consenting, uncached one-attempt consumption with mandatory durable
  encoded-response handoff before MIME/content decoding or parsing.
- Joined checkpoint ownership across receipt-boundary cancellation, repeated
  cancellation, operation deadline and service close. A finite cooperative
  checkpoint interval and redacted unknown-acknowledgement `CheckpointError`.
- Versioned private response envelopes and zero-network local decoding for
  consumer-owned serialization/recovery. No spool/state format is invented.
- Conservative original event layouts and real filesystem checkpoint/restart
  proofs; cross-process transactions and persisted hash compatibility remain P8.
- Correct later provenance labels: the external reference client's metadata advertises MIT while
  its bundled license is GPLv3. No external implementation or fixtures copied.

## 0.4.3 - Bounded attachment streams

Local-first; no sending, publication or consumer filesystem changes.

- Single-owner context-managed streams, credential-free validated signed
  destinations, shared request/byte/deadline budgets and joined cancellation.
- Bounded 64 KiB chunks, 50 MiB ceiling, no cache/replay/resume/redirect following
  and clean-EOF completion rather than implicit successful partial output.
- Independent encoding regressions and mixed saturation/maximum-file proofs;
  one installed live 930,056-byte received attachment streamed without saving it.
  Broader file/handler/effect variants remain pending.

## 0.4.2 - Message content and inert attachments

Local-first feature release; no downloads, sending or publication.

- Typed full plain-text content, civil send/read timestamps and account/folder/
  message-bound attachment references with untrusted displayed filenames.
- `message_content()` requires explicit `allow_mark_read=True` for received
  opens. Potential read effects invalidate cached received summaries even when
  the open fails. No automatic content replay or hidden aiohttp GET retry.
- Bounded body/file metadata, strict reference and layout validation, shared
  isolation, traffic, parsing, coalescing and cancellation boundaries.
- Independent original fixtures and regressions for the observed separate read
  receipt table and page comments. Populated sent content, attachment metadata
  and richer layouts remain live-unqualified; see [VERIFICATION.md](VERIFICATION.md).

## 0.4.1 - Recipient discovery

Local-first feature release; not published to PyPI. No send operation is enabled.

- Typed account-bound group and recipient references, displayed group labels,
  availability/subgroup metadata and ID-bearing recipient collections.
- `recipient_groups()` and `recipients(group)` use shared traffic, parsing and
  caching boundaries. Selection-view GET/POST requests are never replayed.
- Named selector tokens are preserved; distinct IDs with the same name cannot
  overwrite each other. Label/checkbox/value linkage and cardinality are checked.
- Explicit pre-I/O rejection of foreign/injected references and the unsupported
  subgroup selector. Unknown/empty layouts fail rather than silently returning
  an empty collection.
- Bounded one-login capture, public installed smoke and identical-byte reference-client and
  independent Chromium replay. Eight group types and three populated simple
  lookup types were observed; hierarchy, empty layouts and other roles remain
  pending.

## 0.4.0 - Ordinary message lists

Local-first feature release; not published to PyPI. Communication is split into
separate versions; sending remains plan-only.

- `MessageFolder`, immutable summary/reference/timestamp records and
  `messages_page` / `messages` under the shared account/budget/read boundary.
- Bounded zero-based pagination and account/folder-bound cursors with seen IDs,
  overlap deduplication, page/mid-page drift checks and explicit truncation reasons.
- School wall-time timestamps retain raw text and the `Europe/Warsaw` policy,
  without inventing UTC offsets or DST folds. Recipient-read status is not inbox
  unread status.
- Fixed pagination forms, including on the URL shared upstream with sending.
  Send, recipient, subject/body and upload fields are rejected before dispatch.
  No content opens, mark-read, deletes, downloads, sends or read-once calls.
- Private bounded list discovery/installed smoke tooling, offline identical-byte
  the reference client comparison and independent Chromium visible-field/reference/flag checks.
- Live-derived regressions for the blank footer and benign legacy-mailbox banner.
  Full bounded concurrent mailboxes, budgets, continuation and malformed layouts
  are exercised offline with original fixtures.
- Populated received and empty sent lists qualified on one login. Populated sent,
  multi-page metadata, attachment flags, other roles and newer mailbox layouts
  remain pending, not silently promoted by synthetic tests.

## 0.3.0 - School reads

Local-first release; not published to PyPI.

### Added

- Attendance: views, date windows, details, gateway records, and overall and
  per-subject frequency with explicit ratio policies.
- Timetable: explicit weeks with typed days, periods, lessons, notices and
  recesses.
- Announcements with full text and account-scoped content references.
- Agenda months and details. Homework windows and details.
- Completed-lesson pages and bounded resumable batches.
- `ViewDisabledError` for views the school has switched off, on every page.
- `scripts/live_capture.py` (one login, allowlist, request cap, private 0600
  captures outside any Git work tree) and `scripts/crosscheck.py` (offline Chromium
  comparison).

### Changed (breaking for 0.3.0.dev0 users)

- `HomeworkItem` now matches the live page: `subject`, `teacher`, `topic`,
  `category`, `assigned_on`, `due_on`, `submission_status`, `marked_done_at` and
  `reference`. `lesson`, `assigned`, `due`, `extra_cells` and `SchoolDateTime`
  are removed.
- `homework()` accepts at most one calendar month, the upstream limit.
- `AccountTransport.request` takes a plain string form for view POSTs, limited
  to that endpoint's known field names. The selection wrapper types are removed.

### Fixed

Each fix was found on live pages:

- Homework columns were mislabeled and weekday cells parsed as clocks, so every
  populated list failed.
- A homework range rejected upstream was reported as an empty list.
- The student profile failed on the current name label.
- Timetable substitution notices wrapped in their tooltip anchor failed.
- Long agenda descriptions exceeded the tooltip line cap, and their numbered
  lines became bogus fields.
- From review: text beside a wrapped timetable notice and unknown homework
  handlers now fail instead of being dropped.

### Internal

- One typed fetch per operation through a single read path, replacing two
  string-dispatched chains.
- Shared HTML helpers moved to `markup.py`.
- The shared read guarantees are tested once for every operation
  (`tests/test_account_reads.py`). 32 duplicated per-family tests, the reference-client
  parity suites and the tests that needed closed PR #38 were removed.
- The `mcp` development dependency was removed.

## 0.2.0 - Local-first grade coverage

- First increment: typed final-grade summaries through one bounded HTML GET,
  with school-provided strings and explicit optional-column availability.
- New original semantic-header, merged-behaviour, unassigned, malformed, bound,
  wire/isolation/cache/recovery fixtures and an opt-in real MCP stdio adapter.
- Existing lifecycle, budgets, diagnostics, and public identity/profile contracts
  are preserved. No PyPI publication or production consumer migration is included.
- Qualify exact PerformLogin/Grant continuations, explicit Account.UserId gateway
  references, and narrowly repaired browser HTML/spacer rows with original
  regressions. Reuse the authorization form instead of fetching it twice.
- Load optional Loguru diagnostics only when enabled. Add a paired synthetic
  parser measurement and document live sample benefits and non-wins.
- Raise the shared traffic defaults to five requests/second and burst ten while
  retaining concurrency, queues, deadlines, cooldowns, and token accounting for
  every login hop. These are configurable engineering defaults, not Librus quotas.
- Next increment: typed inline numeric/descriptive grade records, raw school
  average availability, and inclusive date windows over one cached collection.
  Grade-view POST is explicitly view-changing and never automatically replayed.
- Original regressions protect weekday date suffixes, invisible HTML comments,
  empty-grade markers, metadata/entry bounds, unsupported-layout rejection,
  four-login default-policy isolation/coalescing, budgets, and cancellation.
- Installed numeric-grade comparison with the unmodified reference client completed under approved
  caps with common-field parity. Document business gaps independently of speed,
  including intentional unknown-metadata and school-average differences.
- Complete descriptive-only rows, multiple publication blocks, dated period/annual
  and predicted marks, and all/week/last-login selections with isolated
  cache/coalescing keys. Preserve undated descriptive semester text separately.
- Expanded bounded qualification covered four independent login contexts, with
  three completed installed comparisons and one initial native parser failure
  followed by successful memory-only installed-parser replay. Original regressions
  protect the undated-text and overlapping-subject fixes. No automatic live retries.
  Populated averages, dated descriptions/publications/corrections remain live-unqualified.
- Close 0.2.0 scope at grades. Attendance and the remaining academic/school reads
  move to 0.3.0; messaging moves to 0.4.0. Daily live CI, broad capacity/RSS work,
  consumer migration, and PyPI publication retain separate gates.

## 0.1.0 - Local-first account and identity service

- Native async account-isolated transport with scoped cookies, fixed destinations,
  explicit TLS/proxy settings, and bounded streamed/decompressed bodies.
- Shared rate/burst/concurrency/queue and whole-operation budgets, deterministic
  cleanup, bounded parser workers, and repeated-cancellation regression coverage.
- Public typed service/client API, credentials/configuration, immutable owner/
  student identity and profile results, specific exception factory, and optional
  redacted structured Loguru diagnostics.
- Coalesced safe reads, explicit account/session freshness, and Tenacity-bounded
  recovery for proven expiry only, without automatic replay of login failures.
- Evidence-labelled OpenAPI wire contracts and independently authored fixtures.
- Installed-artifact loopback/MCP stdio qualification through an opt-in consumer
  adapter. No default consumer backend change or production release.

This version is a locally built delivery, not a PyPI publication or independently
verified live Librus integration. PyPI begins at 1.0.0rc1. Live authentication/
layout evidence, daily credentialed CI, wider platforms, and later endpoint
families remain explicitly pending.
