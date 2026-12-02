# 4. Resolve attendance lessons and subjects from two collection reads

Status: accepted (2026-12-02, #214)

## Context

Gateway attendance rows name a lesson, and each lesson names a subject. Reading
each reference on its own costs one request per lesson and per subject, so the
request count grew with the size of a student's timetable. The attendance row
cap bounds both counts (#199). Collection rows may omit a subject, and a
subject in the collection may have a blank name.

## Decision

- `AccountClient` reads the lessons collection and the subjects collection
  once each and caches the parsed maps per login.
- A reference absent from a collection, a lesson row without a subject, or a
  subject with a blank name resolves with one request of its own, under the
  strict single-reference contract. The lookups are counted first, and the
  read fails before spending the budget on lookups it cannot finish.
- A collection that is unavailable or unexpected falls back to per-reference
  lookups for that call only and is not cached; the next call reads it again.
  Deadlines, exhausted budgets, cancellation and session failures still
  propagate, and an exhausted caller budget is never read as a large
  collection.
- A reference Librus will not give is counted as unresolved attendance, as
  public clients do; if nothing resolves, the first failure is raised, so a
  failing route is not hidden in a cached all-unresolved result.
- The attendance types collection shares the read and the no-cache fallback,
  but has no per-reference lookup: when the list is unavailable, custom types
  stay `unknown` for that call.

## Consequences

- The usual read costs a fixed number of requests whatever the timetable size.
- Collections that change shape degrade to the slower path instead of failing.
- `SubjectFrequencies.unresolved` reports attendance whose lesson or subject
  could not be resolved.
