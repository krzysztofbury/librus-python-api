"""Original bounded attendance HTML parser from source-informed requirements."""

import re
from typing import Literal, cast

from lxml import html

from librus_python_api import markup
from librus_python_api.config import (
    ATTENDANCE_DETAIL_MAX_FIELDS,
    ATTENDANCE_EMPTY_MARKERS,
    ATTENDANCE_MAX_RECORDS,
    ATTENDANCE_SEMESTER_LABELS,
    ATTENDANCE_TOOLTIP_MULTILINE_LABELS,
    ATTENDANCE_TOOLTIP_NOTICES,
    ATTENDANCE_TOOLTIP_UNIQUE_LABELS,
    GRADE_MAX_METADATA_FIELDS,
    GRADE_MAX_METADATA_LENGTH,
    GRADE_MAX_VALUE_LENGTH,
)
from librus_python_api.exceptions import ErrorKind, LibrusError
from librus_python_api.models import (
    AttendanceDetailContent,
    AttendanceRecord,
    AttendanceRecords,
)
from librus_python_api.parsers import parse_page


def _entry(element: html.HtmlElement, semester: Literal[1, 2]) -> AttendanceRecord:
    # Why: some tooltips separate bold label/value blocks without BR tags.
    title = element.get("title", "")
    if len(title) > GRADE_MAX_METADATA_LENGTH:
        raise LibrusError(ErrorKind.LIMIT)
    # Why: a known Librus notice is a whole line, never part of a topic above it.
    notices: list[tuple[str, str]] = []
    lines = []
    for line in re.split(r"<br\s*/?>|\n", title, flags=re.I):
        notice = ATTENDANCE_TOOLTIP_NOTICES.get(markup.tooltip_line(line))
        if notice is None:
            lines.append(line)
        else:
            notices.append(notice)
    title = "<br>".join(lines)
    holder = html.Element("span")
    holder.set("title", re.sub(r"</b>\s*(?=<b[ >])", "</b>\n", title, flags=re.I))
    extras: list[tuple[str, str]] = []
    fields = markup.tooltip_fields(
        holder, multiline=ATTENDANCE_TOOLTIP_MULTILINE_LABELS, extras=extras
    )
    metadata = (*fields.items(), *extras, *notices)
    if len(metadata) > GRADE_MAX_METADATA_FIELDS or any(
        len(part) > GRADE_MAX_VALUE_LENGTH
        for key, value in metadata
        for part in (key, *value.split("\n"))
    ):
        raise LibrusError(ErrorKind.LIMIT)
    if any(key in ATTENDANCE_TOOLTIP_UNIQUE_LABELS for key, _ in extras):
        raise LibrusError(ErrorKind.PARSE)
    period = fields.get("Godzina lekcyjna")
    if period is not None and not re.fullmatch(r"[0-9]{1,2}", period):
        raise LibrusError(ErrorKind.PARSE)
    excursion = fields.get("Czy wycieczka")
    if excursion is not None and excursion.casefold() not in ("tak", "nie"):
        raise LibrusError(ErrorKind.PARSE)
    symbol = markup.text(element)
    if not symbol:
        raise LibrusError(ErrorKind.PARSE)
    return AttendanceRecord(
        symbol,
        markup.civil_date(fields.get("Data")),
        semester,
        fields.get("Rodzaj"),
        fields.get("Nauczyciel"),
        None if period is None else int(period),
        None if excursion is None else excursion.casefold() == "tak",
        fields.get("Temat zajęć"),
        fields.get("Lekcja"),
        markup.attendance_detail_id(element),
        metadata,
    )


def _plain_cell_is_layout(cell: html.HtmlElement) -> bool:
    value = markup.text(cell)
    if value in ATTENDANCE_EMPTY_MARKERS or re.fullmatch(r"[0-9]{1,2}", value):
        return True
    # Why: civil day labels in grid cells do not create attendance records.
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}(?: \([^()]+\))?", value):
        markup.civil_date(value)
        return True
    return False


def parse_attendance(body: bytes) -> AttendanceRecords:
    document = parse_page(body)
    tables = [
        table
        for table in document.iter("table")
        if {"center", "big", "decorated"} <= set(table.get("class", "").split())
    ]
    if len(tables) != 1:
        raise LibrusError(ErrorKind.PARSE)
    table = tables[0]
    if list(table.iterdescendants("table")):
        raise LibrusError(ErrorKind.UNSUPPORTED_CAPABILITY)
    for anchor in document.iter("a"):
        if table not in anchor.iterancestors("table") and "Data:" in anchor.get(
            "title", ""
        ):
            raise LibrusError(ErrorKind.UNSUPPORTED_CAPABILITY)
    semesters: list[Literal[1, 2]] = []
    semester: Literal[1, 2] | None = None
    items: list[AttendanceRecord] = []
    for row in markup.rows(table):
        if next(row.iterancestors("thead"), None) is not None:
            continue
        cells = markup.cells(row)
        if not cells or any(c.get("rowspan", "1") != "1" for c in cells):
            raise LibrusError(ErrorKind.PARSE)
        headings = [
            c for c in cells if {"bolded", "center"} <= set(c.get("class", "").split())
        ]
        if headings:
            if len(headings) != 1 or list(row.iter("a")):
                raise LibrusError(ErrorKind.PARSE)
            period = ATTENDANCE_SEMESTER_LABELS.get(
                markup.text(headings[0]).casefold().rstrip(":")
            )
            if period is None or period in semesters:
                raise LibrusError(ErrorKind.PARSE)
            semester = cast(Literal[1, 2], period)
            semesters.append(semester)
            continue
        for cell in cells:
            anchors = list(cell.iter("a"))
            if anchors:
                if semester is None or "center" not in cell.get("class", "").split():
                    raise LibrusError(ErrorKind.PARSE)
                for anchor in anchors:
                    items.append(_entry(anchor, semester))
                    if len(items) > ATTENDANCE_MAX_RECORDS:
                        raise LibrusError(ErrorKind.LIMIT)
            elif "center" in cell.get(
                "class", ""
            ).split() and not _plain_cell_is_layout(cell):
                raise LibrusError(ErrorKind.PARSE)
    if not semesters:
        raise LibrusError(ErrorKind.PARSE)
    return AttendanceRecords(tuple(items), tuple(semesters))


def parse_attendance_detail(body: bytes) -> AttendanceDetailContent:
    document = parse_page(body)
    containers = [
        node
        for node in document.iter("div")
        if "container-background" in node.get("class", "").split()
    ]
    if len(containers) != 1:
        raise LibrusError(ErrorKind.PARSE)
    fields: dict[str, str] = {}
    notes: list[str] = []
    tables: set[html.HtmlElement] = set()
    for row in containers[0].iter("tr"):
        if not {"line0", "line1"}.intersection(row.get("class", "").split()):
            continue
        cells = markup.cells(row)
        table = next(row.iterancestors("table"), None)
        if table is None:
            raise LibrusError(ErrorKind.PARSE)
        tables.add(table)
        if (
            fields
            and len(cells) == 1
            and cells[0].tag == "td"
            and cells[0].get("colspan") == "2"
            and cells[0].get("rowspan", "1") == "1"
        ):
            notes.append(markup.text(cells[0]))
            if len(fields) + len(notes) > ATTENDANCE_DETAIL_MAX_FIELDS:
                raise LibrusError(ErrorKind.LIMIT)
            continue
        if (
            len(cells) != 2
            or cells[0].tag != "th"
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
        fields[label] = markup.text(cells[1])
        if len(fields) + len(notes) > ATTENDANCE_DETAIL_MAX_FIELDS:
            raise LibrusError(ErrorKind.LIMIT)
    if not fields or len(tables) != 1:
        raise LibrusError(ErrorKind.PARSE)
    return AttendanceDetailContent(tuple(fields.items()), tuple(notes))
