"""Bounded parser for one ordinary grade's own detail page (#225)."""

from librus_python_api import markup
from librus_python_api.config import (
    GRADE_DETAIL_MAX_FIELDS,
    GRADE_DETAIL_MAX_VALUE_LENGTH,
    GRADE_DETAIL_REQUIRED_LABEL,
    GRADE_DETAIL_TABLE_CLASSES,
)
from librus_python_api.exceptions import ErrorKind, LibrusError
from librus_python_api.parsers import parse_page


def parse_grade_detail(body: bytes) -> tuple[tuple[str, str], ...]:
    """The grade's labelled fields in page order, values never shortened.

    A value keeps its line breaks; an image-only value is empty. A label cell
    is a TH, or a TD as in the correction row #40 recorded.
    """
    document = parse_page(body)
    tables = [
        table
        for table in document.iter("table")
        if GRADE_DETAIL_TABLE_CLASSES <= set(table.get("class", "").split())
    ]
    if len(tables) != 1:
        raise LibrusError(ErrorKind.PARSE)
    rows = [
        row
        for row in markup.rows(tables[0])
        if not markup.in_header(row) and next(row.iterancestors("tfoot"), None) is None
    ]
    if len(rows) > GRADE_DETAIL_MAX_FIELDS:
        raise LibrusError(ErrorKind.LIMIT)
    fields: dict[str, str] = {}
    for row in rows:
        cells = markup.cells(row)
        if (
            len(cells) != 2
            or cells[0].tag not in {"th", "td"}
            or cells[1].tag != "td"
            or any(
                c.get("rowspan", "1") != "1" or c.get("colspan", "1") != "1"
                for c in cells
            )
        ):
            raise LibrusError(ErrorKind.PARSE)
        label = markup.text(cells[0]).rstrip(":")
        if not label or label in fields:
            raise LibrusError(ErrorKind.PARSE)
        fields[label] = markup.text(
            cells[1], GRADE_DETAIL_MAX_VALUE_LENGTH, multiline=True
        )
    if GRADE_DETAIL_REQUIRED_LABEL not in fields:
        raise LibrusError(ErrorKind.PARSE)
    return tuple(fields.items())
