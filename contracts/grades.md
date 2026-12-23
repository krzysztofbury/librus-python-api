# Grade contracts and provenance

The development increments implement `AccountClient.final_grades()`, `grades()`,
and `grades_window()`. Delivery and qualification status are recorded in
VERIFICATION.md.

## Research boundary

The existing consumer's `get_final_grades` contract requires subject, midterm,
predicted annual, and annual summary strings. It maps an absent optional column
to `-`, retains unassigned subjects and descriptive values, and expects behaviour
summaries with merged body cells. Its existing parser/schema were inspected as
requirements references, not incorporated into this MIT library.

The fixed GET route was established by inspecting the reference client's URL definitions. No third-party implementation, fixture, or
documentation was copied. This is source-informed work, not a clean-room or
independently observed live-behaviour claim. `grade_parsers.py`, test markup, and
wire tests are original. The synthetic layout deliberately uses different column
ordering, element types, values, and noise than the research material.

JSON remains a candidate for individual records and metadata. No JSON field or
endpoint is enabled here based on a guessed schema, and no school-provided average
is replaced by arithmetic on grade symbols.

## Final-summary behaviour

- One GET under the existing shared scheduler, operation budget, parser pool,
  session recovery, coalescing, freshness, and login isolation.
- One unique semantic header row with the annual column; header widths include
  colspans and the two leading body-only cells. Optional midterm/predicted columns
  report unavailable rather than inventing values. Header labels and limits live
  in `config.py`; the matching raw HTML operation lives in `upstream.openapi.yaml`.
- Available empty strings, `-`, numeric symbols, and descriptive labels are
  preserved as whitespace-normalized text. There is no grade calculation or
  fabricated publication date, subject ID, or detail reference.
- At most 128 unique subject labels, 64 expanded columns, and 1024 characters per
  summary/subject/header title. Common HTML node/depth and transport/parser byte
  bounds still apply. These are conservative client limits, not school guarantees.
- Body colspans are accepted only for the evidenced behaviour subject. A merged
  cell cannot stand for multiple different summary fields, and a merged cell
  that covers a current-grade column (where the behaviour row holds its
  points) never supplies a summary field. A merged summary value in a table
  whose header does not name both periods' current-grade columns cannot be
  checked and fails (#192). Grade records read only the subject from such a
  row and still parse. Unsupported rowspans, short/long rows, duplicate
  labels, and ambiguous tables fail explicitly. The one exception is a
  repeated behaviour row (librus-mcp#187), described below.
- Nested expanded-detail wrappers and the narrow inline `Ocena` label variant
  do not become subjects. Unexpected content in a nested subject row is rejected.
- An empty single-cell, full-width spacer is ignored; nonempty or incorrectly
  spanned rows still fail. Shared HTML parsing accepts only the observed stray
  closing-tag repair category, not arbitrary recoverable parser errors.
- A valid all-unassigned page retains its subjects. No independently established
  no-subject marker is available, so missing subject rows fail instead of yielding
  a fabricated empty success. No live call, fallback source, or POST is involved.

The optional consumer adapter maps these library records to the unchanged four
legacy summary fields. The consumer alone maps unavailable columns to `-`; the
library preserves the distinction. Backend selection is programmatic, lifecycle
ownership is explicit, and native failures never trigger legacy HTTP fallback.

## Verification owners

`tests/test_final_grades.py` owns summary parsing, malformed, unassigned and
variant fixtures, bounds, scoped denial cooldowns and cache invalidation after a
re-login. `tests/test_account_reads.py` owns the shared read guarantees for every
operation: isolation, coalescing, caching, budgets, expiry recovery and wire
forms. The MCP stdio experiment from closed PR #38 was retired with that branch;
MCP serialization is proven again during the consumer migration.
All committed fixtures are synthetic. A bounded authorized summary observation
and in-memory parity check qualified a narrow layout, not all accounts. See
BENCHMARKS.md for measured gains, non-wins, and methodological limits.

## Inline grade collection increment

The installed reference client metadata advertises MIT, but its bundled license
file is GPLv3. Treat its implementation as a requirements reference only, not a
source for MIT code, tests, fixtures, or documentation. The numeric/descriptive
concepts, filter field, and tooltip labels were reviewed as source-informed
requirements. No third-party material is incorporated. `grade_records.py` and
`tests/grade_records_support.py` are original implementations and examples.

An explicitly authorized bounded discovery used one login and one all-view POST,
with a 20-request cap; ten requests were dispatched. The POST changes the view
filter, not school records. The raw response stayed in process memory. Structural
diagnostics established two current-grade columns, inline dated metadata,
optional missing count/weight, and dates with a display weekday suffix. The
first ISO-only parser failed on that suffix; an original failing regression
preceded the narrow date fix. In-memory replay also established HTML comments
and the `Brak ocen` empty-cell marker; original regressions protect both. No
private capture or school value is a fixture.

A guarded structure-only capture on 2026-10-12 established `nd.` as another
Sunday tooltip suffix. Civil-date parsing now accepts it alongside `ndz.`;
original metadata remains unchanged and unknown suffixes still fail. Synthetic
regressions exercise both spellings without retaining school values.

The parser requires the summary table alignment contract plus exactly two
`Oceny bieżące` headers, assigning semester 1/2 in displayed order. Average title
labels and bounds live in config.py. Inline grade-box anchors preserve symbolic
grades and tooltip fields. Direct linkless `span.ocena` children use the parent
box metadata for descriptive entries. Expanded details are not counted twice;
revised inline entries remain distinct. Empty valid subject tables yield empty
grade tuples, but unknown nonempty grade markup is a parse failure. Descriptive-only
rows support expander, subject, two semester cells, and optional undated summary
columns. Nested descriptive anchors retain inline metadata; script links are removed.
Dated period/annual columns produce records with explicit kinds and metadata.
Predicted period and annual columns use their own kinds. Undated final values remain summaries,
not invented dated entries. Plain undated descriptive semester text is preserved
as `DescriptiveGradeSummary`, excluded from dated windows. A subject can appear
in both families; duplicate rows within a family still fail, except the
behaviour row (`GRADE_MERGED_SUBJECTS`) in the ordinary table, see below.
Numeric averages are not overwritten or duplicated by the descriptive family's unavailable columns.
A predicted-period column takes its period from its title (first line, then a
second line that names the period). A title that names no period
(`GRADE_PREDICTED_UNNAMED_PERIOD_HEADER`, observed live in librus-mcp#189)
takes the period group it sits in, counted by that group's `Oceny bieżące`
column; outside the first two groups it maps to no period. A behaviour
row's cell for a period may also span that period's predicted column
(librus-mcp#197, spans 1, 1, 3, 1, 2, 3 at width 11). That cell is the
period's current cell, already read, and holds no predicted value, so the
column is skipped; a predicted behaviour grade in its own cell is still read.
A cell spanning the period's grade column still fails, and an ordinary
subject may not span columns at all.

The behaviour row (`GRADE_MERGED_SUBJECTS`) may hold behaviour points in its
current-grade cells: one tooltip span whose only content is an integer (the
tally; its title is not interpreted), then optional point entries in grade
boxes whose only child links to a behaviour-points detail
(`BEHAVIOUR_POINTS_DETAIL_PATH_PREFIX`) with a signed integer label. A cell
with entries may omit the tally span (see below). The entry tooltips open with
an unlabelled line and use `Data wystawienia`, not `Data`. Points are not grades:
such a cell adds no grade records. Any other content beside the points tooltip
and the entries, text beside the link in an entry's grade box (#270; no known
layout or public client's sample has any), the points tooltip outside the
behaviour row, or point entries in a cell spanning both periods' current-grade
columns fails. Behaviour cells
without a points tooltip keep the ordinary grade rules, except a cell with a
grade box that links to a behaviour-points detail with an integer label: it is
read as points without a tally. Observed offline on
2026-10-18 in two schools' pages, one with a tally and entries and one with a
tally alone. On 2026-11-13 none of the owner's four logins, nor one browser
session, showed behaviour points, so the guarded live gate stays pending.

From 1.10.0 (#138, asked for in #76) each such cell is a `BehaviourPoints`
item in `GradeRecords.behaviour_points`, with its period (`semester`, the
current-grade column it sits in), `tally` and `entries`. The tally is the
integer the cell shows. Whether it is the starting points or a running total
is not established, so it is not interpreted, and entries are never summed or
compared with it. Each `BehaviourPointEntry` has its signed `points`, the
`detail_id` of its link (never requested), `category` (the unlabelled first
line), `day` (`Data wystawienia`) and the labelled lines in `metadata`. Only
`Zakres od`, `Zakres do`, `Data wystawienia`, `Dodał` and `Komentarz`
(`BEHAVIOUR_POINT_LABELS`) may follow the first line; that set comes from the
1.6.2 synthetic entry, since the observed pages' tooltips were never read. A
label outside it, a first line that is a known label, a missing or invalid
date, or a missing tooltip fails, as for behaviour grade symbols. A page
without points gives `()`. If the point table shows the behaviour row too, an
equal item for the same period is one item and a different one fails. Point
entries count toward `GRADE_MAX_RECORDS` with the grades, also when gateway
grades are merged in afterwards (1.11.4, #195); an item the point table repeats
counts once. A tally alone in a cell spanning both periods'
current-grade columns parses, as before 1.10.0, but gives no item: its period
would be a guess. `final_grades()` fails for that row, since its midterm
column is covered by the tally (#192). `GradeWindow`
keeps an item when one of its entries is in the window, with only those
entries and its tally; a tally without entries in the window, like averages,
stays outside. Notification identities come from grades only and do not
change.

The tally may be missing. One parent login's page (2026-12-23, read by its
owner) has the standard behaviour row (spans 1, 1, 2, 1, 2, 3) whose first
period cell holds only `grade-box positive-behaviour` boxes: an unsigned integer
label, a behaviour detail link and the tooltip above with `Zakres od`,
`Zakres do`, `Data wystawienia`, `Dodał` and, on most entries, `Komentarz`. Up
to 1.14.5 the label failed the whole read as a grade symbol with digits. Such a
cell is a `BehaviourPoints` item whose `tally` is `None`. Each entry must then
name both range labels (`BEHAVIOUR_POINT_RANGE_LABELS`): an integer without them
could be a grade, so it still fails, as does a cell that mixes points with
grades or holds other text. An item without a tally equals only another without
one when a repeated row or the point table shows the period again.

A behaviour-row grade box that links to a behaviour detail with a grade symbol
instead of an integer, such as `wz`, is a behaviour grade (1.8.3, issue #114 by
@wiktorw). Its tooltip has the point entries' layout: an unlabelled first line
(`wzorowe`), then `Data wystawienia` and `Dodał`. It becomes a `NumericGrade`
whose `category` is that first line, as the first line of a point entry names
its category, and whose day is `Data wystawienia`. `teacher` stays `None` and
`Dodał` stays in `metadata`; count and weight are unknown. Only
`Data wystawienia`, `Dodał` and `Komentarz` may follow the first line. A first
line that is a known label, a missing date, a label with digits, a point
entry's range labels, such a box in a descriptive row (which has no category)
or anywhere but the behaviour row fails. An unlabelled first line in any other
tooltip still fails.
The layout comes from the reporter's synthetic example, not an observed page.

A repeated behaviour row (librus-mcp#187): one tester's ordinary table has two
rows whose subject is `Zachowanie`. The reporter's masked structure shows the
earlier one as an ordinary ten-cell subject row in alphabetical order, with
the subject's flag link, its hidden detail row and no grades or summaries,
and the table ending with the standard behaviour row (spans 1, 1, 2, 1, 2, 3)
whose period cells are empty.
Rows of a `GRADE_MERGED_SUBJECTS` subject in the one ordinary table are one
subject, in `grades()` and `final_grades()` alike. Every row is read. A grade
whose detail link an earlier row already gave counts once; a different grade
under the same link fails. Behaviour points for a period with the same tally
are one item, adding only entries whose detail ID is new; a different tally,
or a different entry under a known ID, fails. Averages and the midterm,
predicted and annual values combine as values shown by both tables do: an
assigned value fills an unassigned one, equal values are one, two different
assigned values fail. Linkless entries carry no identity and are kept from
every row. Any other repeated subject, and a repeated row in the point table,
still fails. `_observed_repeated_behaviour_page` in
`tests/test_grade_records.py` follows that structure with original values.

Missing metadata remains `None`. Raw school averages have explicit column
availability; empty/unassigned values do not become zero. Numeric weights require
explicit bounded nonnegative integers. Unknown metadata fields are preserved,
duplicates/malformed fields fail, and invalid dates are not skipped. Hrefs are
inert bounded data and are never fetched. No per-grade metadata requests are
needed for this supported layout; cache reuse uses the full collection's TTL and
session isolation. Bounds: 2048 entries, 8192 tooltip/href characters, 32 tooltip
fields, plus shared subject/column/text/tree/byte/deadline limits.

The service uses one fixed-form all/week/last-login POST per fresh collection. The operation is
classified `select_view`, not retry-safe; 401/login redirect and every ambiguous
failure must not replay it or credentials. The one exception (1.8.1) is
Synergia's logged-out page ("Brak dostępu", no signed-in menu), which shows the
POST was not applied: it is posted once more after a fresh login. Date windows validate before login,
filter inclusive civil dates over the same collection/cache, and exclude averages.
No last-login time, timezone-based week, grade arithmetic, or publication date is
inferred. View-specific caches and coalescing keys never substitute one selection
for another. Date windows default to all-view and now accept an explicit view,
either missing boundary, and supplied dates at most 370 days apart. The result
retains its view and reuses only that view's collection. Publication blocks
preserve date, teacher, and paragraphs; multiple blocks are retained. Semester
stays unknown unless explicitly established by the title, unlike the baseline's
implicit first-period default. Unknown layouts fail closed.

`tests/test_grade_records.py` owns numeric/descriptive/average/window semantics,
metadata/date/bounds failures, unsupported-layout detection, fixed form delivery,
no POST recovery, shared default-policy four-login traffic, coalescing/cache reuse,
and cancellation. Common transport/identity/scheduler tests retain their
existing guarantees. Numeric populated discovery is observed; populated
descriptive and numeric-average live coverage is not claimed by synthetic tests.

## Business comparison with the reference client

This is the current business baseline, not a specification copied into the new
library. Live checks used the unmodified reference client with the same selected account and
completed all-view reads. Subject, raw grade, civil date, semester, category, and
teacher matched for the populated numeric variant. Both returned no descriptive
entries; that is not descriptive qualification. Full record parity is not claimed.

| Business flow | Baseline behavior | Library status / gap |
| --- | --- | --- |
| All-grade selection | POST selects all view | Fixed form, explicit side effect, no automatic replay; installed live path exercised |
| Semester/subject grouping | Two per-subject semester maps | Typed semester fields plus subject averages; consumer grouping stays outside the library |
| Symbolic marks | Raw strings, including nonnumeric marks | Original symbolic fixtures; populated common fields match live |
| Revised grades | Nested inline boxes can retain multiple entries | Original revised-entry fixture preserves both, avoiding expanded-detail duplicates; live corrected-entry variant pending |
| Count/weight/category/teacher | Inline tooltip metadata with defaults for missing fields | Present fields preserved; absent count/weight/category/teacher remain None rather than fabricated false/zero/empty |
| GPA / school averages | Reads school average cells, falls back to zero | Raw school text and column availability retained; populated numeric averages remain live-unqualified |
| Linkless descriptive entries | Parent-box metadata and descriptive spans | Inline and descriptive-only fixtures implemented; nested anchors supported; live population evidence required |
| Undated descriptive semester text | Non-grade-box text is omitted | Preserved as separate typed summaries; independently observed and offline verified; not an invented dated record |
| Separate semester descriptions | Publication header plus following description | Multiple blocks and paragraph boundaries preserved; missing semester remains unknown rather than first-period default; offline verified |
| Dated midterm/end-period marks | Baseline scans cells beyond current grades | Explicit dated period/annual and predicted kinds retain metadata; undated summaries stay separate; annual semester zero is a documented superset |
| Week / last-login filters | Upstream view-selection POSTs | Strict view enum, fixed forms, isolated cache/coalescing, no local timestamp inference; installed qualification recorded separately |
| Date windows | Consumer extension, not a standalone reference-client operation | Inclusive civil-date filtering, shared collection cache, original offline boundaries and installed live cache check |
| Hrefs and rich descriptions | Raw link/description fields | Library preserves inert numeric hrefs and structured metadata, never dispatches a scraped URL; legacy formatting belongs to a future consumer mapping |
| No entries / unavailable columns | Empty maps and fallback values vary by layout | Valid subject rows with blank/Brak ocen current cells are empty; absent averages remain unavailable; unknown markup fails |

Grade-family completion is gated on implementing these declared contracts and
explicitly recording supported limits and qualification gaps,
not on a green numeric comparison or parser speedup. Later feature families need
the same business review, even where the reference client covers only part of the desired scope.

## Revised 0.2.0 acceptance and qualification

The declared grade contracts above are implemented and tested with original fixtures.
Source-informed support for dated descriptions, publication blocks, corrections, and
populated averages is not independently observed live qualification. These limits
remain explicit, not treated as populated checks passing on empty samples.

A separately approved four-context comparison dispatched 94 requests under a
128-request combined cap, at most 16 per implementation/context. Each implementation
was limited to one login and all/week/last-login view POSTs, with no automatic retry.
Three contexts completed the installed native/reference-client paths and matched the legacy
numeric projection (missing native metadata projected to baseline defaults only
in the private comparison). Dated descriptive collections were empty; populated
numeric averages, publications, dated period marks, and corrections were absent.

The second context failed native parsing after ten requests. Its remaining authorized
reference-client run completed the three views; all response bytes stayed in memory/private pipes.
Original regressions exposed undated descriptive text and the same subject in both
families before the fixes. Installed native parser replay then passed all views with
common numeric parity; the final-summary parser also passed those response bodies.
The fourth context independently completed the updated installed-client path with
populated undated descriptive summaries. This does not turn the second context's
failed full runtime run into a passed run. Its installed-client rerun needs new
authorization. The replay process was closed and private response data discarded.

Week/last-login forms were independently exercised. Last-login state is changed by
each authentication; sequential equality is sample evidence, not proof of identical
historical-login semantics. View caches never claim that upstream state is immutable.
This is a documented local-first grade delivery, not complete account/layout or
sustained-load qualification. Other school reads are outside 0.2.0.

## School-year archive (1.3.0)

`AccountClient.school_year_archive(*, budget=None, max_age_seconds=0.0)` reads
the fixed GET `/archiwum`. All earlier years are rendered on one page; there is
no year-selection request or session-view mutation. The parser ignores the
student-name header, chart containers and scripts. It never calls the chart AJAX
route or follows page links. Config and OpenAPI classify the read as retry-safe,
`SideEffect.NONE`; authentication still has its ordinary last-login effects.
Account identity, cache/coalescing, parser admission and original request/body/
deadline budgets are inherited from the shared read path.

The evidence is an owner-authorized read-only browser observation on 2026-10-07
of one early-education parent account. The page showed three earlier years;
menu counters were unchanged. A subsequent owner-authorized installed-wheel
check on two independent parent logins confirmed populated and explicit empty
archives, with notification counters unchanged. It also established the
post-footer chart-table repair described below. Fixtures and all record values
are independently authored synthetic examples. Older numeric layouts, populated
behaviour, more than three years and broader school coverage remain unqualified.

For a populated archive the parser requires one decorated archive table and one
achievement table, located by their semantic first-row headers. Ancestor/nested
tables fail with `PARSE`, except the observed trailing chart container below.
The archive has an empty leading TD plus one colspan-3 TD per year,
with span/b header markup; each year is a unique consecutive `YYYY/YYYY+1` pair
with a nonempty class name. An empty leading period cell precedes repeated
`okres 1`, `okres 2`, `koniec roku` columns. In order, the body contains:

1. Grade rows: a TH label, then per year either three TD marks or one
   colspan-3 descriptive TD, with unique labels. One row may mix the two
   (observed 2026-11-30 after the yearly fill added a fourth year: a subject
   with marks in one year and text in the others). A year's record lists the
   row under `subjects` or `descriptive` by that year's cells, so a label can
   be a subject in one year and descriptive in another.
2. One `Zachowanie` heading and one row with an empty TH, then a TD and a
   colspan-2 TD per year.
3. One `Nieobecności` heading, then exactly one row for each upstream label:
   `nieusprawiedlione`, `usprawiedlione`, `spóźnienia`. Spelling is intentional;
   case is ignored. Each count is one to six ASCII digits, not a computed sum.
4. One empty full-width footer row, with no subsequent archive rows.

Achievement headers are `Data`, `Klasa`, `Kategoria`, `Osiągnięcie`; rows hold
four TD cells with civil dates. A header-only table is an explicit empty list.
An optional footer must be a single empty full-width TD and the final row.
The live HTML leaves one bare nested table directly after the achievements
TFOOT, containing charts/scripts. This final sibling is ignored only when it
has no attributes, nested tables, rows, cells or table sections. Other nested
tables still fail. Scripts are never executed or chart endpoints requested.
Data cells allow plain text, with BR additionally allowed in descriptive and
achievement text. Tooltips, event handlers and other child markup are unsupported
rather than silently discarded. Whitespace is normalized; explicit BR boundaries
remain newlines. Missing tables, an unfinished section sequence, duplicate
years/labels, invalid dates/counts and contradictory footers fail with `PARSE`;
unexpected section rows, unknown labels, markup and geometry fail with
`UNSUPPORTED_CAPABILITY`.

`SchoolYearArchive` carries identity, observation, per-year `ArchiveYear` records
and `ArchiveAchievement` records. All school text and record containers are
excluded from reprs. Empty marks and `-` stay unchanged. The archive's `year_end`
mark is not asserted to be the same as `SubjectGradeSummary.annual`. Raw
`behaviour_first_semester` and `behaviour_second_semester_and_year_end` preserve
position without claiming populated semantics. Unlike current-grade parsing,
these explicitly named raw fields do not infer grade kinds from their contents.

The observed empty layout is a `warning-box information medium` DIV directly
inside `container-background`, with a `warning-head` DIV containing one
`warning-title` SPAN reading exactly `Brak danych` after normalization. With no
archive/achievement or decorated data tables, it returns empty tuples for both
collections. Duplicate notices and contradictions with data tables fail; a
missing table without that marker still fails with `PARSE`. Repeated school
years, including class changes, also fail with `PARSE`; no data is merged or
silently dropped.
Bounds are 16 years, 128 subjects, 32 descriptive rows, 256 achievements, 1024
characters per label/mark/class/category, 65536 per long text cell and 262144
rendered characters shared across both tables. Exceeding a bound raises `LIMIT`.
Shared HTML byte/node/depth and transport limits remain in force.

`tests/test_school_year_archive.py` owns parser values, geometry, malformed
layouts, limits and header-name exclusion. `tests/test_account_reads.py` owns
account isolation, coalescing, freshness, budgets, view-disabled handling,
safe-read recovery and exact GET-without-body delivery. Weekly fixtures cover
redaction and no-effect traffic. The weekly check reports only year counts and
uses a method-availability guard for older pinned library releases. Its committed
slot-0 expectation is empty, matching the dedicated live-check account rather
than assuming another independent login's populated history applies. The focused
installed live check passed on both layouts; a full weekly-profile run including
the new read remains separate.

### Per-grade detail finding (#40)

In the same recorded browser observation, the per-grade detail page contained
the mark, category, dates, teacher, subject, optional count flag, added-by field
and full comment already present in the list tooltip. A correction row used
TD/TD rather than TH/TD. No additional public field was established, so no new
route or per-grade read is enabled. This closes that discovery question for the
observed layout only; it does not establish every school's detail fields.
Revised in 1.13.0 (#225): that grade's comment was short. A long comment is
shortened in the tooltip and complete only on the detail page, which is now an
on-demand read (see
[grade detail and full comments](#grade-detail-and-full-comments-1130-225)). The
observation card is covered in the formative section below (#26).

## Formative grades and the observation card (1.4.0)

Observed on 2026-10-08 on one parent login (owner-authorized, read-only,
structure only; notification counters unchanged). The grades page has an H3
"Oceny kształtujące" section with a `stretch decorated` table whose THEAD row
holds TD labels Przedmiot, Ocena kształtująca, Kategoria, Okres, Data and Typ.
Body rows have a subject TH, a cell with one formative detail link
(`/przegladaj_oceny/szczegoly/ksztaltujace/<id>`, link text is the full
assessment text) plus an empty `span.grade-box` marker, the category, the
period, an ISO date and the type; the footer is one empty cell.

"KARTA SPOSTRZEŻEŃ" (observation card) is a pseudo-subject: it is the
Przedmiot of formative rows and a subject row of the grade grid. Real subjects
carry formative items too. This corrects the 2026-10-02 note recorded here
for two student contexts, which read that subject cell as a table heading and
the integer column as points; the observed header is "Okres" (period).
Student-login rendering is not re-verified.

`GradeRecords.formative` returns `FormativeGrade` records from this table, and
`GradeWindow.formative` filters them by date. The grid already returned the
same items as ordinary records (same IDs); they are unchanged. Their computed
`formative_id` property identifies them. It is deliberately not a dataclass
field: grade notification identities hash the record's fields, and a new field
would change every stored identity.

Repeated corrections (1.8.4, observed live 2026-11-08, structure only): in
the week view, a correction's tooltip listed `Poprawa oceny` twice. That label
may repeat; its values stay in page order in one metadata pair, joined by a
newline. Any other repeated tooltip label is still `PARSE`. The all view
showed that grade with one line, so one grade's `metadata`, and with it its
record and notification identity, can differ between views. Correction
(1.9.0): 1.8.4 read the two lines as two corrected grades. Compared with the
all view by grade ID, both name the same original (value and category), and
the first ends in a comma; the line is not a list of corrected grades. Links
come from correction brackets only (next section).

## Grade IDs and correction brackets (1.9.0, librus-mcp#88)

Requested by an external user in krzysztofbury/librus-mcp#88; confirmed by
structure-only observation of one student login and its parent login on
2026-11-08 (all and week views; masked tags, attributes, label names and
booleans, never values).

Grade IDs: every ordinary grade anchor links to
`/przegladaj_oceny/szczegoly/<digits>` (`config.GRADE_DETAIL_PATH_PREFIX`),
the grade's own detail ID. All observed IDs on a page were unique.
`NumericGrade.grade_id` and `DescriptiveGrade.grade_id` hold it; they are
computed properties for the same identity reason as `formative_id`. The
formative prefix is a sub-path of this one, but a formative link has a
non-digit rest and never yields a `grade_id`. `grades()` never requests the
detail page; `grade_detail(grade_id)` reads it on demand (1.13.0, see
[grade detail and full comments](#grade-detail-and-full-comments-1130-225)).

All view, observed layout (five groups on each login, all the same shape):

```html
<td>
  <span>
    [
    <span class="grade-box" id="Ocena…"><a class="ocena" href="/przegladaj_oceny/szczegoly/…" title="…">1</a></span>
    <span class="grade-box" id="Ocena…"><a class="ocena" href="/przegladaj_oceny/szczegoly/…" title="…Poprawa oceny: 1 (…)…">5</a></span>
    ]
  </span>
</td>
```

- The wrapper is a bare `<span>` (no attributes) directly in the grade cell.
  Its text is `[`, its children are the grade boxes, and the last box's tail
  is `]`.
- The original comes first; only the later box's tooltip has a
  `Poprawa oceny` line, whose value is the original's symbol and category.
  The correction's own category began with the original's. Its date was later
  or the same day, and its ID was higher; neither is used for linking.
- Every correction on the page was inside a bracket; ungrouped grades share
  the cell.

`GradeRecords.corrections` holds one `GradeCorrection(subject, semester,
grade_ids)` per bracket, `grade_ids` in page order. Only groups of two were
observed; a longer group is accepted as a chain in which each grade corrects
the ones before it. `GradeWindow.corrections` keeps a group, whole, when at
least one of its grades is in the window.

Week view: no brackets at all. One correction shared its cell with its
original, unbracketed; another's original was not in the view. Pairing them
would be a guess, so nothing links them and `corrections` came back `()`.
The parser reads brackets in any view; an empty `corrections` outside the all
view is "not shown", not "not corrected". Last-login was not observed.

Failures: any `[` or `]` outside grade boxes that is not exactly the observed
layout is `PARSE`: an unbalanced or nested bracket, a bracket around one
grade, a wrapper with attributes or not directly in the cell, a grade in two
different groups (the same bracket shown again for a period grade in both the
ordinary and the point table is one link, like the record), or a member without an ordinary grade link (point, formative,
behaviour or unlinked entries; brackets were not observed in the point
table). Brackets inside a grade's own symbol or tooltip are not markup and
are ignored, as are comments inside a bracket. In the point table, where no
bracket was observed, the only bracket accepted is a period grade's bracket
that the ordinary table already showed; any other is `PARSE`. Failure
diagnostics print the brackets (`'['`, `']'`), and `inspect_page grades`
reports a `corrections` count.

Grid mirror tooltips (1.8.4, observed live 2026-11-08, structure only): a
mirror's tooltip opens with `Ocena`, followed by the assessment text and then
`Kategoria`, `Data`, `Nauczyciel` and `Dodał`. The text may span lines
separated by blank ones, and a line may hold a colon. In a formative mirror
only, an unlabelled line continues `Ocena` or the preceding teacher-written
field (a label that is not a known tooltip label), joined by a newline. It
never continues a known label such as `Data`, and the same lines in an
ordinary grade's tooltip still fail with `PARSE`. A line of the assessment
text that starts with a known label, such as `Komentarz:` or `Data:`, stays
text: only the tooltip's closing run of known-label lines (`Kategoria`,
`Data`, `Nauczyciel`, `Dodał`) are fields. A line holding a colon
starts a field named by the text before it, as before, so tooltips that
already parsed keep the same metadata and notification identity. Before
1.8.4 the first unlabelled line failed every grade read of the login.

Rules: exact header labels; a subject TH may span its group with `rowspan`
(only rowspan 1 was observed; grouping is synthetic coverage); exactly the
observed cell vocabulary; a hidden template row with ID `000000` is skipped.
Unknown markup, foreign links and formative links outside both known tables
are unsupported. Duplicate IDs, broken groups, periods other than 1 or 2,
invalid dates and nonempty footers fail. Formative rows count toward the
2048-record bound; assessment text is bounded at 65536 characters.

Compatibility note: 1.3.0 ignored this table. From 1.4.0 a recognised but
unknown formative layout (an empty-state row, markup inside the assessment
text, category-sort grouping beyond the supported rowspan form) fails the
whole grades read instead of returning partial output. The observed template
box is an ordinary grade link to detail ID `000000` in a separate hidden table
without THEAD; it is not formative and is still ignored.

Choices: a page without the section yields no formative items, because the
week and last-login views may not render it; the parser does not cross-check
the grid against the table. The view semantics of the table are not
established, so `formative` may include items outside the selected view. The
formative detail page added only "Widoczność" (visibility) beyond the table
and tooltip, so no detail request is enabled.

## Grade detail and full comments (1.13.0, #225)

Reported in #225: a grade with a long comment showed only its first 100 or so
characters, ending in `…`, and `grades()` returned that as the whole comment.

Evidence from one owner-authorized live read of a student login on 2026-12-01
(lengths and labels only, no school text kept):

- The grades list tooltip shortens `Komentarz`: of 56 comments, 9 ended in
  `…`, all 100 to 102 characters long; the longest comment without it was 91.
- `GET /przegladaj_oceny/szczegoly/<digits>` answered HTTP 200 (about 39 KB).
  Its tables are classed `decorated stretch`, `stretch` and
  `decorated medium center`. The last holds the grade, one TH label and one
  TD value per row, in this order: `Ocena`, `Kategoria`, `Data`,
  `Nauczyciel`, `Przedmiot`, `Licz do średniej` (its TD holds only an
  image), `Dodał`, `Komentarz`. That `Komentarz` was 405 characters with
  `<br>` line breaks and began with the tooltip text before the `…`.
- Row classes were not recorded, and whether other grades show more rows (such
  as `Waga`) is unknown.

Public clients: Mati365/librus-api reads this page for a grade
(`getGrade`, selector `.container-background table.decorated.medium.center
tbody`); szkolny-android reads comments from the gateway `Grades/Comments`
resource. This parser needs no `container-background` wrapper, but exactly one
table with all three classes.

Contract (`grade_detail.parse_grade_detail`, `AccountClient.grade_detail`):

- On demand only. `grades()` and its records are unchanged and never request
  the page, because grade notification identities hash every record field
  ([ADR 0001](../docs/adr/0001-grade-comments-on-demand.md)).
- `NumericGrade.comment_truncated` and `DescriptiveGrade.comment_truncated`
  are computed properties: true when `comment`, right-stripped, ends with `…`
  (U+2026) or `...`. Only the tooltip's ending marks it; a comment that
  happens to end in an ellipsis is also flagged, and the detail read settles it.
- `grade_detail(grade_id)` takes the digits of `grade_id` and returns
  `GradeDetail(identity, grade_id, fields, observation)`. `fields` are the
  rows of the one `decorated medium center` table outside THEAD/TFOOT, in page
  order: label without a trailing colon, non-empty and unique; value as
  rendered text with `<br>` kept as a line break, never shortened (an
  image-only value is empty). `Ocena` is required; any other unique label is
  kept. `GradeDetail.comment` is the `Komentarz` value, `None` when absent
  or empty.
- A label cell is a TH, or a TD: #40 recorded a correction row on this page
  as TD/TD, and Mati365's `getGrade` reads the second cell of any row.
- Zero or several matching tables, a row other than one label cell and one TD,
  a span,
  an empty or repeated label, or no `Ocena` is `PARSE`. More than 32 rows or
  a value over 16384 characters is `LIMIT`.
- The weekly live check reads one detail after `grades`, preferring a grade
  whose comment is shortened, and fails (`detail_comment_mismatch`) when that
  detail's comment does not begin with the tooltip text before the ellipsis.

## Point grades (1.7.0)

Evidence: a parent account at a point-grade school returned `PARSE` from both
grade reads (relayed 2026-10-27, with a screenshot of the "Oceny punktowe"
table). A public issue report on another Librus client quoted one subject row
of that table, including the row expander ID, the tooltip labels and the
`/przegladaj_oceny_punktowe/szczegoly/<id>` entry link; two public browser
extensions refer to the same row IDs. The screenshot shows the current-grade
and "Wyn.I" header labels, percentage entries (90 and 44) and their
first-period result (67). No page was captured and no third-party code or
fixture is incorporated; the fixtures are original.

Cause: the table is a second `decorated stretch` table with two "Oceny bieżące"
headers. `grades()` requires exactly one such table and `final_grades()`
exactly one table with an annual summary title, so its presence made both
reads ambiguous.

Rules: a point table is a `decorated stretch` table whose subject rows carry an
expander image with ID `przedmioty_OP_<id>_node`. At most one is accepted. It
aligns on its single current-grade header row, not on an annual column, and
needs no ordinary table beside it. An ordinary grade table beside it still
needs its annual column. Point rows use the ordinary width, colspan,
nested-detail and behaviour rules; hidden detail rows mirror the entries and
are skipped. Entries keep their raw score and tooltip fields; "Licz do wyniku"
stays metadata and is not mapped to `counts_toward_average`. Every current
point entry must link to a point-grade detail, which is never requested, so an
unseen link layout fails instead of passing as a grade symbol. The computed
`point_grade_id` holds that detail ID; like `formative_id` it is not a field,
so notification identities stay unchanged. A period grade both tables show is
one record.

"Wyn.I", "Wyn.II" and "Wyn.R" header text (optionally with a space after the
dot) marks the period results, reported as `point_results`. They are on the
score scale, so they are never merged with the ordinary `averages`, even for a
subject both tables list. Only "Wyn.I" was observed; schools differ in which
result columns they show. In `final_grades()` a point table contributes
subjects when it has titled summary columns, and an absent column is
unavailable. For a subject in both tables each summary value is merged on its
own: an assigned value fills an unassigned one, equal values are one value and
two different assigned values fail. The subject bound counts ordinary and point
rows separately in `grades()` and unique subjects in `final_grades()`.

Observed page (1.7.1): the affected account's point table, relayed as HTML on
2026-10-27, has all eight titled columns (current grades, "Wyn." result and
period grade per period, "Wyn.R" and "R"), results as links whose tooltip
holds the point sums, hidden detail rows with nested tables, a merged
behaviour row and an empty footer cell spanning 20 columns. 1.7.0 failed it in
three places, each fixed for point tables only:

- A formative entry (`/przegladaj_oceny/szczegoly/ksztaltujace/<id>`) sits
  among the point entries; it is the mirror of its formative-table row and
  keeps `formative_id`.
- The empty footer row is skipped instead of read as a subject.
- Period titles break their own label with `<br>`, so a point table's title
  is read whole instead of up to its first break.

The same page's formative table holds line breaks in its assessment text,
which the formative reader now accepts in every table. The fixture
`observed_point_page` is original and follows this structure.

Limits: a point table with no subject rows is not recognised and still fails.
Point entries other than percentages (`(0-100)`) are not observed.

## Gateway descriptive grades (1.8.0, issue #73)

Evidence: source-informed. The routes and JSON field names come from public
client code and the official grades page script. A guarded structure-only
observation on 2026-10-12 found the new-schema table
(`table.newSchemaGradesByStudentTable`) with empty `gradesCell` elements, and
explicitly authorized, budgeted probes that called the PartialGrades read
directly returned valid JSON with an empty `data` collection and a pagination
member on all four available logins. The owner decided to implement the read
from these requirements before a populated capture. No third-party code, test
or fixture is incorporated; the fixtures in `tests/gateway_grades_support.py`
are original and every value is invented.

First populated observation (2026-10-28, authorized live read of the owner's
logins, structure only, nothing retained in the repository): one school's
login returned four PartialGrades records. All four parsed and mapped: no
`scaleValue` (the grade is the `content` text, 22 to 163 characters), an
`area` name, an author and a teacher resolved through Users, no `comments`,
semester 1, and every subject found in the page table. None duplicates a
formative assessment (no shared subject and day, no shared text). The same
page showed a layout the first implementation rejected: an unclosed,
row-less `newSchemaGradesByStudentTable` precedes the real one, so HTML
parsing nests the rest of the page in it, and the real table has a period
header row (`tr.bolded`), a hidden `tr.studentGradesDetailsRow` after each
subject row and an empty footer. Only a table with subject rows of its own
counts now (`observed_descriptive_page` follows this structure). On the grade
page, the owner's other logins have no new-schema table and make no gateway
request. The pagination member's key names were not recorded then; see the
2026-11-13 observation below.

A refused gateway route (403) fails the read as `UNSUPPORTED_CAPABILITY`, not
`ACCESS_DENIED`: the access-denied cooldown is keyed by the grades operation,
so it would also block the week and last-login views that notifications read.
A gateway 401 stays `SESSION_EXPIRED` and clears the session like other reads.

Practical bound: every gateway response goes through the parser pool's
256 KiB limit, which is reached before the record caps; a school whose Users
list or PartialGrades collection is larger fails the all-view read with
`LIMIT`. The response sizes of a large school are not observed.

Page table: rows `tr.studentRow` carry numeric `data-subject_id` and
`data-user_id`, then an expander `td.micro.center.screen-only`, the subject
name and two empty `td.gradesCell` cells with `data-semester` 1 and 2. The
existing parser already reads these rows as descriptive subjects with no
grades and unavailable averages; that result is unchanged. The table's header
was not described; the fixture's header has no "Oceny bieżące" label, which
would make the table an ordinary grade table. In every view (all view only
before 1.8.4, issue #123) the table must
be unique, have exactly that row geometry (otherwise `UNSUPPORTED_CAPABILITY`),
unique numeric subject IDs, nonblank names, at most 128 rows and one
`data-user_id` (otherwise `PARSE`). A `gradesCell` the page already filled
would duplicate the gateway records, so it is `UNSUPPORTED_CAPABILITY`.

Filled table (1.8.3, issue #115 by @wiktorw): another school renders the same
rows with semester cells that are bare text, with no attributes and no markup,
holding values such as `5` or `Brak ocen`. The existing parser reads them like
any descriptive row: text becomes a `DescriptiveGradeSummary` and `Brak ocen`
is empty. Such a table makes no gateway request. A blank cell, a cell with any
attribute or markup (a renamed or moved script hook included), a table mixing
both row layouts, or a filled table that still has `studentGradesDetailsRow`
rows, which the page script fills from the gateway, is
`UNSUPPORTED_CAPABILITY`. The shape comes from the reporter's synthetic
example, not an observed page; the owner's logins have no such table.
Summaries are undated, so notifications, which publish only dated numeric and
descriptive grades, do not report them in any view.

Box table (1.10.1, issue #173, reported on #76 by @sanyok-ua): another school renders the
same rows with semester cells that have no attributes and hold grade boxes,
each one inert link whose text is the grade (such as `O`, `O+`, `C+` or `+`)
and whose tooltip has `Obszar oceniania`, `Umiejętność`, `Data`, `Nauczyciel`,
`Dodał` and an optional `Komentarz`, or a bare empty marker (`Brak ocen` or `-`).
Each subject row is followed by a hidden `studentGradesDetailsRow` that the
page already filled: one `td.studentGradesDetailsCell` holding a table with
the columns `Ocena`, `K`, `Obszar oceniania`, `Umiejętność`, `Data`,
`Nauczyciel`, `Treść oceny` and `Dodał`, then per period a heading row
(`Okres 1`, `Okres 2`) and either `tr.detail-grades` rows or one `Brak ocen`
row, and an empty footer. The existing parser reads the boxes as
`DescriptiveGrade`s (kind `CURRENT`, no `href`, the tooltip lines in
`metadata`); the table makes no gateway request in any view. The detail rows
are a check, not a second source: every subject row needs exactly one, with
the same grades, value and date, in the same order, per period. A detail grade
with `Treść oceny` text, which the boxes do not carry, a missing, extra or
repeated detail row, other columns or periods, an empty detail row next to
filled ones, a semester cell with other text or markup, or a table mixing this
layout with another is `UNSUPPORTED_CAPABILITY` (a repeated detail row is
`PARSE`). The shape comes from two sanitized pages the reporter checked with
`inspect_page`; the fixtures (`box_row`, `details_row`, `skill_box`) are
original. On 2026-11-15 none of the owner's four logins showed this table, and
their grade reads gave the same counts with and without the change in every
view. Whether the week and last-login views narrow the boxes and the detail
rows alike is not observed; if they do not, those views fail closed.
Since 1.11.4 (librus-mcp#136) the `Umiejętność` and `Obszar oceniania` values
may continue on unlabelled lines, as `Komentarz` does: a parent login's grade
box had a skill that wrapped onto a 14-character line of its own, and the
whole grades read failed. The lines are kept in order, joined with newlines.
A known label such as `Data` still never continues.
Since 1.11.5 the 32-field bound counts fields, not lines: on the same login a
descriptive grade's tooltip split into more than 32 lines and the read failed
with `LimitError`. The old count included blank lines; how many were blank, and
which field the extra lines continue, is not known. Non-blank lines have their
own bound of 256, as each is parsed on its own.
Since 1.12.0 a line inside `Komentarz`, `Umiejętność` or `Obszar oceniania`
whose label is no known Librus label (teacher text such as `Uwaga: ...`)
continues that free text. It used to start a field of its own, and the next
plain line failed the whole read with `PARSE`. A known label such as `Waga`
still starts its own field, so a teacher line starting with one is still read
as that field.

A subject with no grades in either period (1.10.3, #184, from @wiktorw's masked
failure report) has a detail table with the header and one `Brak ocen` row
spanning the columns, without period headings. It reads as no grades in both
periods, so its semester cells must show the empty marker too; any row after
it, a second such row or other text there is `UNSUPPORTED_CAPABILITY`.

On the same date the reporter's numeric-grades page showed the behaviour row
with a tally alone, no entries, whose tooltip reads `Punkty startowe`
(starting points). That settles the tally's meaning only before any entry
exists, so it stays uninterpreted.

Every view runs these table checks (1.8.4, issue #123). Up to 1.8.3 only the
all view did; the week and last-login views, which notification polls read,
returned summaries or nothing for a layout the all view rejected. A rejected
table now fails the whole notification poll, as other grade parse failures do.

The table's header row (`Przedmiot`, `Okres 1`, `Okres 2`) is skipped. Before
1.8.3 the observed layout's header, whose first cell has the expander classes,
was read as a subject named `Przedmiot` with those labels as summaries.

Reads: only `grades(view=GradeView.ALL)` on a page whose table has the empty
`gradesCell` layout requests, after the grades POST, under the same session, budget, scheduler, parser pool
and deadline:

1. GET `/gateway/api/2.0/Auth/TokenInfo`: `UserIdentifier`.
2. GET `/gateway/api/2.0/Auth/UserInfo/{UserIdentifier}`: a parent login's
   `IdentifierOfStudentAssignedWithUser`; absent, null or empty means the login
   is the student and its own identifier is used.
3. POST `/gateway/api/2.0/Auth/DescriptiveGradingSystem/PartialGrades/Student/{id}`
   with exactly the JSON body `{}` and `Content-Type: application/json`.
   Callers supply no body; it is classified side-effect free but not
   retry-safe and is never replayed.
4. GET `/gateway/api/3.0/Auth/Subjects` and 5. GET `/gateway/api/2.0/Users`,
   only when step 3 returned records.

A fresh all-view read on such a page therefore makes three more requests, or
five when there are grades. A bare-text or box table makes none in any view. Both identifiers must match `[A-Za-z0-9_-]{1,128}`
(the transport enforces it for these two routes only; every other `{id}` route
stays numeric); an upstream value outside it is a `PARSE` failure. Nothing is
cached beyond the grade collection itself.

Mapping to `DescriptiveGrade` (no new dataclass field, so notification
identities keep their shape):

- `subject`: the page's name for the Subjects row whose `numericIdentifier`
  equals `data-subject_id`, else that row's `name`; an unknown `subjectId` or a
  subject with neither name is `PARSE`.
- `raw`: `scaleValue.value`, else `content`; with neither the read fails
  rather than inventing a symbol. Blank strings count as absent.
- `day`: the first ten characters of `date`, which must be an ISO date or
  date-time. A date-time offset does not move the civil date.
- `semester`: 1 or 2; anything else, including booleans, is `PARSE`.
- `teacher`: "LastName FirstName" from Users for `teacherId`, or `None` when
  the user is not listed. `comment`: `comments`.
- `metadata`: only present fields, in this order: ("Obszar", area name),
  ("Treść", content), ("Dodał", author name for `addedBy`, omitted when not
  listed), ("Komentarz", comments), ("Skala", scale value).
- `kind` is `CURRENT` and `href` is `None`. The records follow the page's
  descriptive records in `GradeRecords.descriptive`, and grade windows filter
  them by `day` from the same cached collection.

Views: the page script narrows the week and last-login views by comparing a
`showGradesSinceDate` with an `addDate` field whose meaning is not
established. Returning every gateway record for those views would be wrong,
so they make no gateway request and contain none of these grades.
Notifications read the last-login view and therefore do not report them.

Failures: gateway HTTP errors propagate as the transport classifies them (401
session expired without a new login or replay, 403 access denied, 429/503
throttle and maintenance, other 4xx/5xx connection), and a non-200 or
non-JSON response is `PARSE`; the grade read never returns without these
grades. An empty `data` array is a valid empty result. Validation is strict:
wrong types, missing required fields, duplicate subject `identifier` or
`numericIdentifier`, and a repeated user `AccountId` with different names are
`PARSE`. Unknown extra keys are ignored.

Pagination (recorded 2026-11-13, structure-only read of one student at a
new-schema school through two logins; the PartialGrades responses were
byte-identical, so one observation): PartialGrades has top-level keys
`Resources`, `Url`, `data` and `pagination`, with `pagination` =
`{"limit": 800, "page": 1, "total": 12}` for 12 items; `3.0/Auth/Subjects` has
no member (90 items in `data`); `2.0/Users` has `pagination` =
`{"limit": 62, "page": 1, "total": 62}` beside `Users` (62 items), so `limit`
is not a fixed page size. `Resources` and `Url` are not pagination. Only the
`pagination` member beside `data` (or `Users`) is read, nothing else:
`limit`, `page` and `total` must be integers (not strings, floats or booleans),
`limit` at least 1, `total` not below the items received (`PARSE` otherwise).
`page` other than 1, or `total` above the items received, fails as
`UNSUPPORTED_CAPABILITY`: further pages are not followed, and a first page is
never returned as everything. A full page with an equal total is complete.
Other keys (`count`, `next`, `pages`, `Resources`, `Url`) decide nothing.

A PartialGrades response without a `pagination` member is rejected as `PARSE`:
every observed response, empty or populated, carried it, so its absence is an
unrecorded shape. Subjects has no member, so a missing member is accepted
there; Users (observed once) validates the member when present and accepts its
absence. The 2026-10-12 empty responses also had a member whose keys were not
recorded. Real 800-record pages cannot be reached: at about 900 bytes per
record the 256 KiB parse limit fails a response near 290 records with `LIMIT`.

Bounds: 2048 records counted together with the page's records, 8192
characters per text field (longer is `LIMIT`), 1024 subjects, 8192 users,
1024 characters per name, 128 per identifier, plus the shared transport,
body, request and deadline budgets.

`tests/test_gateway_grades.py` owns the table, JSON parsers, mapping,
pagination, wire (routes, methods, body, content type, identifiers), view,
failure, budget and bound behaviour. `tests/test_transport.py` and
`tests/test_attendance_frequency.py` hold the body and identifier rules. The
weekly live check declares the five routes for its grade checks, and
`scripts/live_capture.py` allows them, so a guarded populated capture can
qualify this section.
