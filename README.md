# librus-python-api

[![Weekly live check](https://github.com/krzysztofbury/librus-python-api/actions/workflows/live-check.yml/badge.svg?branch=main)](https://github.com/krzysztofbury/librus-python-api/actions/workflows/live-check.yml)

Read grades, attendance, homework, timetables and messages from **Librus Synergia**
in Python. This independent, asynchronous client handles login, session recovery,
pagination and request limits, returning typed Python objects rather than HTML.

Use it in personal scripts, notification services or application backends. One
service can manage multiple logins while keeping their sessions and data separate.
It is not an official Librus product.

> **Unofficial project.** This is an independent, private open-source project.
> It is not affiliated with, endorsed by or sponsored by Librus or its owner.
> "Librus" and "Librus Synergia" are trademarks of their owner, named here only
> to say which service this software works with. See
> [Trademarks and affiliation](#trademarks-and-affiliation).

**Requirements:** Python 3.13 or newer. Disk workflows require a trusted local
POSIX filesystem on Linux/macOS, or a fixed local NTFS or ReFS volume (such as a
Dev Drive) on Windows with private ACLs. Windows installations include `pywin32` and `tzdata` automatically.
Network paths, reparse-point paths and unsafe storage permissions fail closed.
See [platform requirements](contracts/persistence.md#windows-disk-boundary-25).

**Status:** `1.16.2` lets a save on Windows wait out another program that keeps
the database closed for a moment, instead of failing. `1.16.1` reads attendance entries whose
tooltip has an unexpected line, such as a lesson topic on two lines. `1.16.0` can read the modern received, sent and archived received
lists for a date range (`start=` and `end=`). `1.15.0` reads behaviour points shown without a tally
(`BehaviourPoints.tally` is then `None`). `1.14.5` reads the modern recipient type list again after Librus
added type ids with an underscore. `1.14.4` reads a grades page whose behaviour row also spans the
predicted mid-year column. `1.14.3` reads a grades page that has an ordinary subject named
`Zachowanie` as well as the behaviour row. `1.14.2` reads a predicted mid-year grade whose column title does not name
the period. `1.14.1` requires `lxml>=6.2.1` for its parser security fixes
(GHSA-59qx-3jjv-x996, GHSA-23p9-v872-36p9). `1.14.0` accepts state and download folders on ReFS volumes,
such as a Windows 11 Dev Drive, as well as NTFS. `1.13.2` reads a grade's full comment from its detail page
(`grade_detail`), which the grades list shortens, and e-Justifications
entries listed by a bare date (1.13.0 and 1.13.1 were never published). `1.12.1` reads school-year archive rows that hold marks for one
year and text for another. `1.12.0` resolves a school's own attendance types, counts
attendance whose lesson or subject cannot be resolved apart instead of failing
the subject frequency read, keeps grade comment lines that hold a colon as
text and groups repeated gateway validation errors. `1.11.5` reads gateway attendance records whose ID is not a
number and grade tooltips longer than 32 lines. `1.11.4` recovers the messages sign-in after a page that ended the
session, reports e-Justifications switched off for a parent login as
`ViewDisabledError`, reads descriptive grade skills that wrap onto a second
tooltip line and names the failing field of a gateway JSON envelope.
`1.11.3` never returns behaviour points as a final grade when the
behaviour row's cells are merged differently. `1.11.2` reads a behaviour row whose last cell spans past the
grade table and names the failing cell in diagnostics. `1.11.1` fixes a Windows store shared by several processes
reporting `StorageError`, also after a dispatched send. `1.11.0` raises `TemporarilyUnavailableError` for the archive's
loading notice, a view that is unavailable for now while the rest of Synergia
works. `1.10.3` reads pages with the libxml2 that lxml's Windows wheels
bundle and reads a grade detail table without period headings. `1.10.2` rejects a date whose weekday
label names another day and a completed-lesson cell with more than one comma,
and fixes two cache bugs. `1.10.1` reads descriptive grades that the new-schema table
shows as grade boxes. `1.10.0` returns behaviour points as a typed value
(`GradeRecords.behaviour_points`), reads the e-Justifications list on parent
logins (`AccountClient.justifications()`) and checks the gateway grade
pagination member recorded live.
`1.9.0` gives every ordinary grade its stable Librus ID (`grade_id`)
and links a corrected grade to its corrections, as the all view brackets them
(`GradeRecords.corrections`, [grade corrections](API.md#grade-ids-and-corrections-190)).
`1.8.4` reads multi-line formative assessment text and repeated
correction lines in grade tooltips, checks the new-schema grade table in every grade view and reports
missing calendar-consumption consent as `ConsentRequiredError`.
`1.8.3` reads behaviour grade symbols, filled descriptive
grade tables, the "Aktualnie brak ogłoszeń" page and absences excused
through e-Usprawiedliwienia. `1.8.2` keeps the modern mailbox session across a cancelled read
or a reached limit and sends its own version in the `User-Agent`. `1.8.1` recovers a session Synergia no longer knows (it answers
with a "Brak dostępu" page, not a login redirect), reads the lucky number
from the page header and summarizes a page that fails as a whole in
diagnostics. `1.8.0` reports where a failure
happened (code locations and a redacted page structure, see
[failure diagnostics](API.md#failure-diagnostics-180)), reads gateway descriptive grades for schools on the new descriptive schema
(source-informed, first populated read live on one school) and keeps the 1.7.1 point
grades and multi-line grade comments. It keeps the 1.6.4 linear-time message body
rendering and the 1.6.2 completed-lesson and grade layouts, including behaviour
points, which are validated and not reported as grades.
Class free days, typed capability outcomes and the live-check freshness watchdog
remain available. See [verification](VERIFICATION.md).
The stable 1.x API does not guarantee every school layout. School features depend
on what each account can access. See the [compatibility policy](API.md#compatibility-policy).
See [limitations](#supported-features-and-limitations) below.

## Install

Install the exact release from PyPI after its gated publication completes:

```sh
python -m pip install librus-python-api==1.16.2
```

Pin the exact version qualified by your application. Before publication, use a
checkout or locally built wheel instead.
From a checkout, install into a virtual environment:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
```

To install a locally built wheel instead:

```sh
python -m pip install ./dist/librus_python_api-1.16.2-py3-none-any.whl
```

No console script or background process is installed: import the library in your
own program. `python -m librus_python_api.inspect_page` only parses a saved page
offline for a bug report.

## First request

Provide your login and password through your application's secret management.
The example reads environment variables; the library itself does not discover
environment variables or credential files.

You also need an application context key. Generate it **once**, store it alongside
your other application secrets, and reuse it across runs:

```sh
python -c 'import secrets; print(secrets.token_hex(32))'
```

Set `LIBRUS_LOGIN`, `LIBRUS_PASSWORD` and `LIBRUS_CONTEXT_KEY` in your environment.
The last variable is the 64-character hex output from that command. Do not use
your password as this key. Then run:

```python
import asyncio
import os
from datetime import date

from librus_python_api import AccountCredentials, HomeworkRangeRequest, LibrusService


async def main() -> None:
    accounts = {
        "school": AccountCredentials(
            login=os.environ["LIBRUS_LOGIN"],
            password=os.environ["LIBRUS_PASSWORD"],
        )
    }
    context_key = bytes.fromhex(os.environ["LIBRUS_CONTEXT_KEY"])
    async with LibrusService(accounts, context_key=context_key) as service:
        client = service.account("school")
        profile = await client.student_information()
        print(profile)

        today = date.today()
        homework = await client.homework_range(
            HomeworkRangeRequest(today.replace(day=1), today)
        )
        for item in homework.items:
            print(item.subject, item.topic, item.due_on)


asyncio.run(main())
```

`"school"` is your local account alias, not a student ID. Login occurs on the first
request. The async context manager closes sessions and outstanding work when it
exits. Results are immutable dataclasses; personal fields are omitted from their
`repr`, so access named attributes when displaying data intentionally.

## Common tasks

Inside the service context above:

```python
from datetime import timedelta

# School-provided final grades, grouped into typed subject records.
grades = await client.final_grades()
for subject in grades.items:
    print(subject.subject, subject.annual.raw)

# A week always starts on Monday.
today = date.today()
monday = today - timedelta(days=today.weekday())
timetable = await client.timetable(monday)

# Inclusive date window. Neither attendance nor grades computes a GPA.
attendance = await client.attendance_window(today.replace(day=1), today)

# Permit reuse of this account's cached result for up to 60 seconds.
announcements = await client.announcements(max_age_seconds=60)

# Earlier school years, separate from the message archive (1.3.0).
archive = await client.school_year_archive()
for year in archive.years:
    print(year.school_year, year.subjects)
```

Collections expose named record tuples, for example `homework.items`, rather than
name-keyed dictionaries. Dates are Python `date` values where established by the
upstream contract. Displayed detail values remain strings; missing or unknown
values are not replaced with guessed zeros. Full signatures, result fields and
examples are in the [API reference][api].

### Multiple accounts

Add more aliases to `accounts`, then use `service.account(alias)` for each login.
Reuse **one service** so concurrent calls share its request budget and connection
limits. A parent login and a student login are separate contexts even when they
refer to the same student. Separate processes need application-level coordination
if they share an upstream traffic allowance.

### Bounded pagination and errors

```python
from librus_python_api import RequestBudget
from librus_python_api.exceptions import LibrusError, ViewDisabledError

budget = RequestBudget(max_requests=20, timeout_seconds=60)
try:
    batch = await client.messages(limit=25, max_pages=2, budget=budget)
    for message in batch.items:
        print(message.subject)
    # Request another batch with cursor=batch.next_cursor when it is not None.
except ViewDisabledError:
    print("This school has disabled the requested view.")
except LibrusError as error:
    print(f"Request failed: {error.kind.value}")
```

A budget covers login, queueing and all pages of an operation. Defaults allow
10 requests/second, a burst of 20 and four simultaneous requests across the
service, with one at a time per login.
Fresh reads are the default. Unsupported layouts raise typed errors rather than
silently returning incomplete data. Cursors detect changes; they are not snapshots.

## Messages, files and notifications

- **Message content:** opening received content can mark it read. Pass
  `allow_mark_read=True` only when your application permits that effect.
- **Sending:** prepare a single-use send attempt and obtain approval in your
  application. An `UNKNOWN` result must not trigger an automatic resend.
- **Attachments:** stream bytes with explicit limits, or use the optional
  `files.publish_attachment()` helper to save atomically into an existing directory.
- **Notifications:** optional `NotificationStore` and `NotificationWorkflow`
  provide durable checkpoints, pending delivery and explicit acknowledgement.
- **Persistent sends:** optional `PersistenceStore` records confirmations, claims
  and uncertain outcomes across restarts. Stores create or validate private
  caller-selected directories; core reads do not create files. Use explicit
  `files.prepare_attachment_directory(path)` to provision a private download
  directory without writing platform-specific ACL code.

The legacy and modern messaging backends have distinct references and permissions;
select one explicitly. See the [API reference][api] for complete workflows.

## Context keys and upgrading from 0.6

`LibrusService` now requires `context_key`, exactly 32 secret random bytes.
`client.context.identifier` is an HMAC-SHA256 pseudonym bound to that key, the
alias, login and configured origins. Password changes preserve it. Different
application keys produce different identifiers; the identifier is not a login
credential or permission token. The separate `context.alias` is still plain text.

**Back up and reuse the key with persistent state.** Losing or rotating it changes
all context identifiers. Do not treat an empty history under a different key as
permission to resend a message. Version 0.7 uses storage and notification archive
format 3 and refuses older formats without modifying them. Keep 0.6 stores and
their pending/UNKNOWN records for reconciliation; there is no automatic migration.
See the [upgrade guide][upgrade] before reusing a persistent application.

Loguru is no longer a dependency. For optional diagnostics, pass
`diagnostic_sink=librus_python_api.diagnostics.logging_sink` after importing that
function. Configure handlers with Python's standard `logging` module. You can
also pass your own callable; events contain allowlisted timing/outcome fields,
not credentials, account aliases or response bodies. The old `loguru_sink` was
removed in 0.7.

## Supported features and limitations

| Area | Available |
| --- | --- |
| School data | Profile, grades, school-year archive, attendance, timetable, announcements, agenda, homework and completed lessons |
| Communication | Legacy/modern message lists and content, recipient discovery, bounded attachment streams and explicit sending |
| Application workflows | Shared multi-account limits, caching, notification checkpoints, optional durable send/notification stores |

Completed lessons may be disabled by the school. Behaviour notes are not
implemented. Some recipient, archive and receipt layouts remain
unqualified; backend acceptance is not proof of delivery. Tests cover supported
contracts, not every school or role. Detailed coverage is in the
[verification log][verification]; open work is tracked in [issues][issues].

## Diagnosing failures

Errors carry only their kind. To see where a failure happened without any page
data, use the helpers in `librus_python_api.diagnostics` (see
[API.md](API.md#failure-diagnostics-180)):

```python
from librus_python_api.diagnostics import describe_failure, failure_frames
from librus_python_api.exceptions import LibrusError

try:
    await client.grades()
except LibrusError as error:
    print(
        error.kind, failure_frames(error)
    )  # ('grade_records:_numeric:100', 'markup:tooltip_fields:113')
    print(describe_failure(error))  # masked HTML structure around the failure
```

To check a saved page offline (a page source saved with Ctrl+U, or a copied
table), run `python -m librus_python_api.inspect_page grades page.html` (or
`final-grades`, or `profile` for the information page `/informacja`). Save the
page source itself: in Safari use File > Save As with format Page Source; in
Chrome on macOS open it with Option+Cmd+U, then Cmd+S. A source view copied
into TextEdit is a text document, which `inspect_page` rejects. It prints counts, or the failure's code locations and masked
structure, and makes no request. Pass a `diagnostic_sink` to `LibrusService`
to receive one `DiagnosticEvent` per operation, with `frames` on failure.
None of these print page text, values, logins or exception messages.

## Development and support

Use a repository checkout for tests and development tools; they are deliberately
excluded from published source archives. See [CONTRIBUTING.md][contributing] for
setup and offline checks. Report bugs through [GitHub Issues][issues] and security
concerns according to [SECURITY.md][security]. Do not attach credentials or raw
school data to public reports.

MIT licensed. See [LICENSE][license].

## Trademarks and affiliation

This is an independent, private open-source project. It is not affiliated with,
endorsed by, sponsored by or otherwise connected to Librus or its owner, and it
is not an official Librus product. "Librus", "Librus Synergia" and related
names and logos are trademarks of their owner. They are used here only to
describe which service this software works with; the author claims no rights to
them. Use of the service through this software remains subject to the
service's own terms.

[api]: https://github.com/krzysztofbury/librus-python-api/blob/main/API.md
[upgrade]: https://github.com/krzysztofbury/librus-python-api/blob/main/contracts/account-context.md
[verification]: https://github.com/krzysztofbury/librus-python-api/blob/main/VERIFICATION.md
[contributing]: https://github.com/krzysztofbury/librus-python-api/blob/main/CONTRIBUTING.md
[issues]: https://github.com/krzysztofbury/librus-python-api/issues
[security]: https://github.com/krzysztofbury/librus-python-api/blob/main/SECURITY.md
[license]: https://github.com/krzysztofbury/librus-python-api/blob/main/LICENSE
