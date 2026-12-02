# 1. Full grade comments are read on demand

Status: accepted (2026-12-01, #225)

## Context

The grades list (`/przegladaj_oceny/uczen`) gives each grade's details in its
link tooltip, and Librus cuts the tooltip's `Komentarz` to about 100
characters ending in `…`. One owner-authorized live read on 2026-12-01 found
9 of 56 comments cut this way; the grade's own detail page
(`/przegladaj_oceny/szczegoly/<id>`) had the full text. In 1.3.0 (#40) that
page was compared with one tooltip whose comment was short, showed nothing
more, and was never requested.

## Decision

- `AccountClient.grade_detail(grade_id)` reads one grade's detail page when a
  caller asks and returns `GradeDetail` with the full `comment`.
- `NumericGrade.comment_truncated` and `DescriptiveGrade.comment_truncated`
  are computed properties that flag a comment ending in an ellipsis.
- `grades()` and the records it returns stay as they are: they never request
  a detail page and keep the tooltip text in `comment`.

## Why

- Grade notification identities hash every `NumericGrade` and
  `DescriptiveGrade` field
  (`_notification_codec.canonical_notification_id`). Replacing the shortened
  comment, or adding a field, would change the identity of every stored grade
  with a long comment and announce it again; a detail read that sometimes
  fails would make the identity flap between the two texts.
- Filling comments inside `grades()` would add one request per shortened
  comment to every grades read and every notification poll, on every login,
  under the shared request budgets.

## Consequences

- A caller that needs the full text reads it per grade, one request each, and
  chooses the grades by `comment_truncated`.
- librus-mcp adds a separate `get_grade_detail(account_alias, grade_id)` tool
  and marks shortened comments with `comment_truncated` in its grade items.
- Notifications keep announcing the shortened comment.
