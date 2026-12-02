# 2. Descriptive grade sources

Status: accepted (2026-12-02, #214)

## Context

Schools on new-schema descriptive grading render the grades page with a table
of class `newSchemaGradesByStudentTable`. Its `studentRow` rows hold
`gradesCell` semester cells, which the page can fill in three ways:

- empty, for the page script to fill from the gateway routes
  (`descriptive_token_info`, `descriptive_user_info`,
  `descriptive_partial_grades`);
- bare semester text;
- grade boxes, with a filled `studentGradesDetailsRow` below the row.

A filled detail row (reported page, #173) holds a table with the
`DESCRIPTIVE_DETAIL_COLUMNS` labels, then for each period a heading row with
one `DESCRIPTIVE_PERIOD_LABELS` cell, followed by either `detail-grades` rows
or one empty-marker row.

## Decision

Read the gateway routes only for empty semester cells. Parse bare semester
text and filled detail rows from the page itself, and accept a detail table
only in the layout above.

## Consequences

The class names, labels and routes live in `config.py`; `gateway_grades.py`
and `service.py` depend on them.
A page with text or detail rows costs no gateway request. Any other detail
layout fails the read instead of being guessed.
