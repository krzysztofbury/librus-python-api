"""Original bounded HTML summary parsing from source-informed requirements."""

import re
from collections.abc import Iterator

from lxml import html

from librus_python_api import markup
from librus_python_api.config import (
    GRADE_BEHAVIOUR_OVERFLOW_SPANS,
    GRADE_BODY_PREFIX_COLUMNS,
    GRADE_CURRENT_HEADER,
    GRADE_EMPTY_MARKERS,
    GRADE_INLINE_DETAIL_LABEL,
    GRADE_MAX_COLUMNS,
    GRADE_MAX_SUBJECTS,
    GRADE_MAX_VALUE_LENGTH,
    GRADE_MERGED_SUBJECTS,
    GRADE_POINT_ROW_NODE,
    GRADE_SUMMARY_HEADERS,
)
from librus_python_api.exceptions import ErrorKind, LibrusError
from librus_python_api.models import (
    Availability,
    GradeSummaryValue,
    SubjectGradeSummary,
)
from librus_python_api.parsers import parse_page


def title_label(title: str, *, points: bool = False) -> str:
    """A header title's label: its first line, or for a point table all of it.

    Ordinary titles append an explanation after a line break. Point tables
    break the label itself ("Ocena śródroczna <br> z pierwszego okresu").
    """
    if points:
        return " ".join(re.sub(r"<br\s*/?>", " ", title, flags=re.I).split())
    return " ".join(re.split(r"<br\s*/?>", title, flags=re.I)[0].split())


def _summary_field(cell: html.HtmlElement, *, points: bool = False) -> str | None:
    title = cell.get("title", "")
    if len(title) > GRADE_MAX_VALUE_LENGTH:
        raise LibrusError(ErrorKind.LIMIT)
    return GRADE_SUMMARY_HEADERS.get(title_label(title, points=points))


def _header(
    row: html.HtmlElement, *, points: bool = False
) -> tuple[dict[str, int], int, frozenset[int]]:
    """Summary field columns, the width, and the current-grade columns."""
    fields: dict[str, int] = {}
    current: set[int] = set()
    position = GRADE_BODY_PREFIX_COLUMNS
    for cell in markup.cells(row):
        span = markup.colspan(cell)
        if position + span > GRADE_MAX_COLUMNS:
            raise LibrusError(ErrorKind.LIMIT)
        if markup.text(cell) == GRADE_CURRENT_HEADER:
            current.update(range(position, position + span))
        field = _summary_field(cell, points=points)
        if field is not None:
            if field in fields:
                raise LibrusError(ErrorKind.PARSE)
            fields[field] = position
        position += span
    return fields, position, frozenset(current)


def is_point_table(table: html.HtmlElement) -> bool:
    """A grade table whose subject rows carry point-grade expander images."""
    if not {"decorated", "stretch"} <= set(table.get("class", "").split()):
        return False
    return any(
        GRADE_POINT_ROW_NODE.fullmatch(image.get("id", ""))
        for row in markup.rows(table)
        for cell in markup.cells(row)[:1]
        for image in cell.iter("img")
    )


def _current_header(table: html.HtmlElement) -> bool:
    """A grade table: decorated, with a current-grade header row."""
    return {"decorated", "stretch"} <= set(table.get("class", "").split()) and any(
        next(row.iterancestors("thead"), None) is not None
        and any(markup.text(cell) == GRADE_CURRENT_HEADER for cell in markup.cells(row))
        for row in markup.rows(table)
    )


def point_layout(
    table: html.HtmlElement,
) -> tuple[dict[str, int], int, frozenset[int]]:
    """Summary fields, width and current-grade columns from the point table's
    current-grade header row.

    Point tables are not required to have an annual column, so the row with
    the two current-grade headers defines the body alignment instead.
    """
    headers = [
        row
        for row in markup.rows(table)
        if next(row.iterancestors("thead"), None) is not None
        and any(markup.text(cell) == GRADE_CURRENT_HEADER for cell in markup.cells(row))
    ]
    if len(headers) != 1:
        raise LibrusError(ErrorKind.PARSE)
    return _header(headers[0], points=True)


_Layout = tuple[html.HtmlElement, dict[str, int], int, frozenset[int]]


def _candidates(document: html.HtmlElement) -> list[_Layout]:
    candidates: list[_Layout] = []
    for table in document.iter("table"):
        if not {"decorated", "stretch"} <= set(table.get("class", "").split()):
            continue
        if is_point_table(table):
            continue
        for row in markup.rows(table):
            if next(row.iterancestors("thead"), None) is None:
                continue
            # Why: only the annual-summary heading row fixes column alignment.
            if not any(_summary_field(cell) == "annual" for cell in markup.cells(row)):
                continue
            fields, width, current = _header(row)
            candidates.append((table, fields, width, current))
    return candidates


def _locate(document: html.HtmlElement) -> _Layout:
    candidates = _candidates(document)
    if len(candidates) != 1:
        raise LibrusError(ErrorKind.PARSE)
    return candidates[0]


def _outside_nested_tables(row: html.HtmlElement) -> str:
    """Reject a subject row masquerading as an expanded-detail wrapper."""
    parts: list[str] = []
    pending = [row]
    while pending:
        element = pending.pop()
        if element.tail:
            parts.append(element.tail)
        if element.tag == "table":
            continue
        if element.text:
            parts.append(element.text)
        pending.extend(element)
    return " ".join(parts).strip()


def _subject_columns(
    cells: list[html.HtmlElement], width: int
) -> tuple[str, list[html.HtmlElement]]:
    if len(cells) < GRADE_BODY_PREFIX_COLUMNS:
        raise LibrusError(ErrorKind.PARSE)
    subject = markup.text(cells[1])
    if not subject or markup.colspan(cells[0]) != 1 or markup.colspan(cells[1]) != 1:
        raise LibrusError(ErrorKind.PARSE)
    columns: list[html.HtmlElement] = []
    for cell in cells:
        span = markup.colspan(cell)
        if span > 1 and subject not in GRADE_MERGED_SUBJECTS:
            raise LibrusError(ErrorKind.PARSE)
        if len(columns) + span > GRADE_MAX_COLUMNS:
            raise LibrusError(ErrorKind.LIMIT)
        columns.extend([cell] * span)
    # Why: #189's behaviour row overruns the header; other spans could shift fields.
    if (
        subject in GRADE_MERGED_SUBJECTS
        and tuple(markup.colspan(cell) for cell in cells)
        == GRADE_BEHAVIOUR_OVERFLOW_SPANS
        and len(columns) == width + 1
    ):
        del columns[width:]
    if len(columns) != width:
        raise LibrusError(ErrorKind.PARSE)
    return subject, columns


def _summary(
    cells: list[html.HtmlElement],
    fields: dict[str, int],
    width: int,
    current: frozenset[int] | None = None,
) -> SubjectGradeSummary:
    """One subject's summary values.

    `current` holds the header's current-grade columns. Pass it whenever the
    values are returned; `grades()` reads only the subject and passes none.
    """
    subject, columns = _subject_columns(cells, width)
    selected = [columns[index] for index in fields.values()]
    if len({id(cell) for cell in selected}) != len(selected):
        # Why: one merged value cannot mean two different summary fields.
        raise LibrusError(ErrorKind.PARSE)
    # Why: a merged cell may be behaviour points (#192); both current columns must show.
    for cell in selected:
        if (
            current is not None
            and markup.colspan(cell) > 1
            and (len(current) != 2 or any(columns[index] is cell for index in current))
        ):
            raise LibrusError(ErrorKind.PARSE)
    values = {
        name: GradeSummaryValue(Availability.AVAILABLE, markup.text(columns[index]))
        for name, index in fields.items()
    }
    absent = GradeSummaryValue(Availability.UNAVAILABLE, None)
    return SubjectGradeSummary(
        subject,
        values.get("midterm", absent),
        values.get("predicted_annual", absent),
        # Why: only a point table may lack the annual column.
        values.get("annual", absent),
    )


def _subject_rows(
    table: html.HtmlElement, width: int, *, points: bool = False
) -> Iterator[list[html.HtmlElement]]:
    for row in markup.rows(table):
        if next(row.iterancestors("thead"), None) is not None:
            continue
        cells = markup.cells(row)
        if not cells:
            raise LibrusError(ErrorKind.PARSE)
        # Why: the point table ends with an empty footer cell wider than the table.
        if (
            points
            and next(row.iterancestors("tfoot"), None) is not None
            and not any(markup.text(cell) for cell in cells)
        ):
            continue
        if list(row.iter("table")):
            if _outside_nested_tables(row):
                raise LibrusError(ErrorKind.PARSE)
            continue
        # Why: an empty full-width spacer is layout, not an unassigned subject.
        if (
            len(cells) == 1
            and markup.colspan(cells[0]) == width
            and not markup.text(cells[0])
        ):
            continue
        # Why: expanded inline detail rows (label `Ocena`) are not subjects.
        if len(cells) > 1 and markup.text(cells[1]) == GRADE_INLINE_DETAIL_LABEL:
            continue
        yield cells


def merge_value(
    first: GradeSummaryValue, other: GradeSummaryValue
) -> GradeSummaryValue:
    """One subject's value shown by both grade tables.

    An assigned value fills an unassigned one and equal values are one value;
    two different assigned values are ambiguous.
    """
    first_set, other_set = (
        value.raw is not None and value.raw not in GRADE_EMPTY_MARKERS
        for value in (first, other)
    )
    if first_set and other_set and first.raw != other.raw:
        raise LibrusError(ErrorKind.PARSE)
    if other_set and not first_set:
        return other
    # Why: an unassigned shown column still says more than an absent one.
    return other if first.availability is Availability.UNAVAILABLE else first


def parse_final_grades(body: bytes) -> tuple[SubjectGradeSummary, ...]:
    document = parse_page(body)
    point_tables = [table for table in document.iter("table") if is_point_table(table)]
    if len(point_tables) > 1:
        raise LibrusError(ErrorKind.PARSE)
    # Why: point schools may omit the ordinary table; one without annual stays unknown.
    sources = _candidates(document)
    if len(sources) > 1 or not (sources or point_tables):
        raise LibrusError(ErrorKind.PARSE)
    if point_tables:
        located = {id(table) for table, _, _, _ in sources}
        if any(
            _current_header(table) and id(table) not in located
            for table in document.iter("table")
            if table not in point_tables
        ):
            raise LibrusError(ErrorKind.PARSE)
        fields, width, current = point_layout(point_tables[0])
        if fields:
            sources.append((point_tables[0], fields, width, current))
    items: dict[str, SubjectGradeSummary] = {}
    for table, fields, width, current in sources:
        family_subjects: set[str] = set()
        for cells in _subject_rows(table, width, points=table in point_tables):
            item = _summary(cells, fields, width, current)
            # Why: librus-mcp#187 shows two behaviour rows; they are one subject.
            if item.subject in family_subjects and (
                item.subject not in GRADE_MERGED_SUBJECTS or table in point_tables
            ):
                raise LibrusError(ErrorKind.PARSE)
            family_subjects.add(item.subject)
            previous = items.get(item.subject)
            items[item.subject] = (
                item
                if previous is None
                else SubjectGradeSummary(
                    item.subject,
                    merge_value(previous.midterm, item.midterm),
                    merge_value(previous.predicted_annual, item.predicted_annual),
                    merge_value(previous.annual, item.annual),
                )
            )
            if len(items) > GRADE_MAX_SUBJECTS:
                raise LibrusError(ErrorKind.LIMIT)
    # Why: no empty-page marker is known; an all-unassigned page still lists '-' rows.
    if not items:
        raise LibrusError(ErrorKind.PARSE)
    return tuple(items.values())
