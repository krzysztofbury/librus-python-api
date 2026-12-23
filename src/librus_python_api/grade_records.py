"""Original bounded parser for inline semester grades and school averages."""

import re
from dataclasses import dataclass, field
from typing import Literal, cast

from lxml import html

from librus_python_api import markup
from librus_python_api.config import (
    BEHAVIOUR_GRADE_LABELS,
    BEHAVIOUR_POINT_LABELS,
    BEHAVIOUR_POINT_RANGE_LABELS,
    BEHAVIOUR_POINTS_DETAIL_PATH_PREFIX,
    FORMATIVE_DETAIL_PATH_PREFIX,
    GRADE_AVERAGE_HEADERS,
    GRADE_BODY_PREFIX_COLUMNS,
    GRADE_CORRECTION_BRACKETS,
    GRADE_CURRENT_HEADER,
    GRADE_EMPTY_MARKERS,
    GRADE_INLINE_DETAIL_LABEL,
    GRADE_MAX_METADATA_LENGTH,
    GRADE_MAX_RECORDS,
    GRADE_MAX_SUBJECTS,
    GRADE_MERGED_SUBJECTS,
    GRADE_PERIOD_HEADERS,
    GRADE_POINT_RESULT_HEADER,
    GRADE_POINT_RESULT_PERIODS,
    GRADE_PREDICTED_ANNUAL_HEADER,
    GRADE_PREDICTED_PERIOD_HEADERS,
    GRADE_PREDICTED_UNNAMED_PERIOD_HEADER,
    GRADE_PUBLICATION_DATE_LABEL,
    GRADE_PUBLICATION_PERIOD_LABELS,
    GRADE_PUBLICATION_TEACHER_LABEL,
    TOOLTIP_LABELS,
    TOOLTIP_MULTILINE_LABELS,
)
from librus_python_api.exceptions import ErrorKind, LibrusError
from librus_python_api.formative_grades import is_formative_table, read_formative_table
from librus_python_api.grade_parsers import (
    _locate,
    _subject_columns,
    _subject_rows,
    _summary,
    is_point_table,
    merge_value,
    point_layout,
    title_label,
)
from librus_python_api.models import (
    Availability,
    BehaviourPointEntry,
    BehaviourPoints,
    DescriptiveGrade,
    DescriptiveGradeSummary,
    FormativeGrade,
    GradeCorrection,
    GradeKind,
    GradeRecords,
    GradeSummaryValue,
    NumericGrade,
    SchoolAverage,
)
from librus_python_api.parsers import parse_page

BEHAVIOUR_POINTS_LABEL = re.compile(r"[+-]?[0-9]{1,4}")


def _label(title: str, *, points: bool = False) -> str:
    return title_label(title, points=points)


def _layout(
    table: html.HtmlElement, *, points: bool = False
) -> tuple[list[int], dict[int, int]]:
    current: list[int] = []
    averages: dict[int, int] = {}
    for row in markup.rows(table):
        if next(row.iterancestors("thead"), None) is None:
            continue
        cells = markup.cells(row)
        if not any(markup.text(c) == GRADE_CURRENT_HEADER for c in cells):
            continue
        if current:
            raise LibrusError(ErrorKind.PARSE)
        position = GRADE_BODY_PREFIX_COLUMNS
        for cell in cells:
            if markup.text(cell) == GRADE_CURRENT_HEADER:
                if markup.colspan(cell) != 1:
                    raise LibrusError(ErrorKind.PARSE)
                current.append(position)
            period = GRADE_AVERAGE_HEADERS.get(
                _label(cell.get("title", ""), points=points)
            )
            result = GRADE_POINT_RESULT_HEADER.fullmatch(markup.text(cell))
            if points and period is None and result is not None:
                period = GRADE_POINT_RESULT_PERIODS[result.group(1)]
            if period is not None:
                if period in averages or markup.colspan(cell) != 1:
                    raise LibrusError(ErrorKind.PARSE)
                averages[period] = position
            position += markup.colspan(cell)
    if len(current) != 2:
        raise LibrusError(ErrorKind.PARSE)
    return current, averages


def _numeric(
    element: html.HtmlElement,
    subject: str,
    semester: Literal[0, 1, 2],
    kind: GradeKind = GradeKind.CURRENT,
) -> NumericGrade:
    if markup.detail_id(element.get("href"), FORMATIVE_DETAIL_PATH_PREFIX) is None:
        metadata = markup.tooltip_fields(element)
    else:
        # Why: formative text after `Ocena` is free text spanning lines and colons.
        metadata = markup.tooltip_fields(
            element,
            multiline=TOOLTIP_MULTILINE_LABELS | {GRADE_INLINE_DETAIL_LABEL},
            unknown_multiline=True,
        )
    counts = metadata.get("Licz do średniej")
    if counts is not None and counts.casefold() not in ("tak", "nie"):
        raise LibrusError(ErrorKind.PARSE)
    weight = metadata.get("Waga")
    if weight is not None and not re.fullmatch(r"[0-9]{1,4}", weight):
        raise LibrusError(ErrorKind.PARSE)
    raw = markup.text(element)
    if not raw:
        raise LibrusError(ErrorKind.PARSE)
    href = element.get("href")
    if href is not None and len(href) > GRADE_MAX_METADATA_LENGTH:
        raise LibrusError(ErrorKind.LIMIT)
    return NumericGrade(
        subject,
        raw,
        markup.civil_date(metadata.get("Data")),
        semester,
        None if counts is None else counts.casefold() == "tak",
        None if weight is None else int(weight),
        metadata.get("Kategoria"),
        metadata.get("Nauczyciel"),
        metadata.get("Komentarz"),
        href,
        tuple(metadata.items()),
        kind,
    )


def _behaviour_grade(
    element: html.HtmlElement,
    subject: str,
    semester: Literal[0, 1, 2],
    kind: GradeKind = GradeKind.CURRENT,
) -> NumericGrade:
    """A behaviour entry with a grade symbol, such as `wz`, instead of points.

    Its tooltip has the point entries' layout: an unlabelled first line, then
    `Data wystawienia` and `Dodał`. The first line names the entry, as the
    point category does, so it is the category. `Dodał` stays in metadata. A
    label with digits, a point entry's range labels or any other label fails.
    """
    heading: list[str] = []
    metadata = markup.tooltip_fields(element, heading)
    raw = markup.text(element)
    if (
        not heading
        # Why: a labelled first line means the heading is missing.
        or heading[0].partition(":")[0].strip() in TOOLTIP_LABELS
        # Why: symbols carry no digits; points or a range are a point entry.
        or not raw
        or re.search(r"[0-9]", raw)
        or not BEHAVIOUR_GRADE_LABELS >= metadata.keys()
    ):
        raise LibrusError(ErrorKind.PARSE)
    href = element.get("href")
    if href is not None and len(href) > GRADE_MAX_METADATA_LENGTH:
        raise LibrusError(ErrorKind.LIMIT)
    return NumericGrade(
        subject,
        raw,
        markup.civil_date(metadata.get("Data wystawienia")),
        semester,
        None,
        None,
        heading[0],
        None,
        metadata.get("Komentarz"),
        href,
        tuple(metadata.items()),
        kind,
    )


def _descriptive(
    box: html.HtmlElement,
    element: html.HtmlElement,
    subject: str,
    semester: Literal[0, 1, 2],
    kind: GradeKind = GradeKind.CURRENT,
) -> DescriptiveGrade:
    metadata = markup.tooltip_fields(box)
    raw = markup.text(element)
    if not raw:
        raise LibrusError(ErrorKind.PARSE)
    return DescriptiveGrade(
        subject,
        raw,
        markup.civil_date(metadata.get("Data")),
        semester,
        metadata.get("Nauczyciel"),
        metadata.get("Komentarz"),
        tuple(metadata.items()),
        kind,
    )


@dataclass(slots=True)
class _Collection:
    numeric: list[NumericGrade] = field(default_factory=list, repr=False)
    descriptive: list[DescriptiveGrade] = field(default_factory=list, repr=False)
    descriptive_summaries: list[DescriptiveGradeSummary] = field(
        default_factory=list, repr=False
    )
    averages: list[SchoolAverage] = field(default_factory=list, repr=False)
    point_results: list[SchoolAverage] = field(default_factory=list, repr=False)
    corrections: list[GradeCorrection] = field(default_factory=list, repr=False)
    corrected: set[str] = field(default_factory=set, repr=False)
    subjects: set[tuple[bool, str]] = field(default_factory=set, repr=False)
    point_subjects: set[str] = field(default_factory=set, repr=False)
    consumed: set[html.HtmlElement] = field(default_factory=set, repr=False)
    publication_rows: set[html.HtmlElement] = field(default_factory=set, repr=False)
    behaviour: list[BehaviourPoints] = field(default_factory=list, repr=False)
    formative: int = 0

    def check_size(self, pending: int = 0) -> None:
        if (
            len(self.numeric)
            + len(self.descriptive)
            + len(self.descriptive_summaries)
            + self.formative
            + sum(len(item.entries) for item in self.behaviour)
            + pending
            > GRADE_MAX_RECORDS
        ):
            raise LibrusError(ErrorKind.LIMIT)

    def count_formative(self, count: int) -> None:
        self.formative = count
        self.check_size()

    def subject(self, value: str, *, descriptive: bool = False) -> None:
        key = (descriptive, value)
        if not value or key in self.subjects:
            raise LibrusError(ErrorKind.PARSE)
        self.subjects.add(key)
        if len(self.subjects) + len(self.point_subjects) > GRADE_MAX_SUBJECTS:
            raise LibrusError(ErrorKind.LIMIT)

    def point_subject(self, value: str) -> None:
        # Why: a subject can appear in both the ordinary and the point table.
        if not value or value in self.point_subjects:
            raise LibrusError(ErrorKind.PARSE)
        self.point_subjects.add(value)
        if len(self.subjects) + len(self.point_subjects) > GRADE_MAX_SUBJECTS:
            raise LibrusError(ErrorKind.LIMIT)


def _boxes(cell: html.HtmlElement) -> list[html.HtmlElement]:
    return [node for node in cell.iter("span") if _is_box(node)]


def _is_box(node: html.HtmlElement) -> bool:
    return isinstance(node.tag, str) and "grade-box" in node.get("class", "").split()


def _brackets(
    cell: html.HtmlElement, boxes: list[html.HtmlElement]
) -> list[list[html.HtmlElement]]:
    """The correction brackets of a grade cell, each its grade boxes in order.

    A bracket is a bare <span> directly in the cell whose text is "[", whose
    element children are two or more grade boxes, and whose last child's tail
    is "]" (config.GRADE_CORRECTION_BRACKETS); comments are ignored. Any other
    bracket text outside grade boxes, such as an unbalanced or nested bracket,
    fails the read instead of dropping a correction link.
    """
    opening, closing = GRADE_CORRECTION_BRACKETS
    inside = set(boxes)
    outside = [cell.text or ""]
    pending = list(cell)
    while pending:
        node = pending.pop()
        outside.append(node.tail or "")
        if node not in inside and isinstance(node.tag, str):
            outside.append(node.text or "")
            pending.extend(node)
    marks = sum(text.count(opening) + text.count(closing) for text in outside)
    if not marks:
        return []
    groups = []
    for wrapper in cell:
        if wrapper.tag != "span" or wrapper.attrib:
            continue
        if (wrapper.text or "").strip() != opening:
            continue
        children = list(wrapper)
        members = [child for child in children if isinstance(child.tag, str)]
        if (
            len(members) < 2
            or not all(member in inside for member in members)
            or any((child.tail or "").strip() for child in children[:-1])
            or (children[-1].tail or "").strip() != closing
        ):
            raise LibrusError(ErrorKind.PARSE)
        groups.append(members)
    if marks != 2 * len(groups):
        raise LibrusError(ErrorKind.PARSE)
    return groups


def _read_corrections(
    groups: list[list[html.HtmlElement]],
    ids: dict[html.HtmlElement, str | None],
    subject: str,
    period: Literal[0, 1, 2],
    collection: _Collection,
    *,
    points: bool,
) -> None:
    for boxes in groups:
        members = [ids.get(box) for box in boxes]
        if any(member is None for member in members):
            # Why: only ordinary grades with their own detail link were observed.
            raise LibrusError(ErrorKind.PARSE)
        correction = GradeCorrection(
            subject, period, tuple(cast(str, member) for member in members)
        )
        if points:
            # Why: point-table brackets were never seen; accept only a repeated one.
            if correction not in collection.corrections:
                raise LibrusError(ErrorKind.PARSE)
            continue
        grade_ids = correction.grade_ids
        if len(set(grade_ids)) != len(grade_ids) or not collection.corrected.isdisjoint(
            grade_ids
        ):
            raise LibrusError(ErrorKind.PARSE)
        collection.corrected.update(grade_ids)
        collection.corrections.append(correction)


def _shows_points(cell: html.HtmlElement) -> bool:
    """Whether a grade box in the cell links a behaviour detail with an integer."""
    return any(
        markup.detail_id(anchor.get("href"), BEHAVIOUR_POINTS_DETAIL_PATH_PREFIX)
        is not None
        and BEHAVIOUR_POINTS_LABEL.fullmatch(markup.text(anchor)) is not None
        for box in _boxes(cell)
        for anchor in box.iter("a")
    )


def _behaviour_point_entry(element: html.HtmlElement) -> BehaviourPointEntry:
    """A point entry's link: signed points, detail ID and its tooltip.

    The tooltip has an unlabelled first line, the category, then only
    `config.BEHAVIOUR_POINT_LABELS`; `Data wystawienia` is required. A first
    line that is a known label means the category is missing and fails.
    """
    detail = markup.detail_id(element.get("href"), BEHAVIOUR_POINTS_DETAIL_PATH_PREFIX)
    raw = markup.text(element)
    if detail is None or not BEHAVIOUR_POINTS_LABEL.fullmatch(raw):
        raise LibrusError(ErrorKind.PARSE)
    heading: list[str] = []
    metadata = markup.tooltip_fields(element, heading)
    if (
        not heading
        or heading[0].partition(":")[0].strip() in TOOLTIP_LABELS
        or not BEHAVIOUR_POINT_LABELS >= metadata.keys()
    ):
        raise LibrusError(ErrorKind.PARSE)
    return BehaviourPointEntry(
        int(raw),
        detail,
        heading[0],
        markup.civil_date(metadata.get("Data wystawienia")),
        tuple(metadata.items()),
    )


def _behaviour_points(
    cell: html.HtmlElement,
    period: Literal[1, 2] | None,
    collection: _Collection,
    *,
    points: bool = False,
    repeated: bool = False,
) -> bool:
    """Read a behaviour-points cell into `collection.behaviour`; not grades.

    The cell holds one tooltip span showing an integer, the tally (its title
    is not interpreted), point entries linking to behaviour details, each with
    its own tooltip, or both. Any other content beside them, or beside the link
    in an entry's grade box, fails instead of being skipped. The point table may
    show the same cell again: an equal item is one item, a different one for the
    same period fails, and only an item that is appended counts toward
    `GRADE_MAX_RECORDS`. A cell spanning both periods (`period` None) holds no
    entries and is validated, not recorded: its period would be a guess. A
    `repeated` behaviour row of the same table adds the entries whose detail ID
    is new to an item with the same tally; a different tally or a different
    entry under a known ID fails.

    A cell may show point entries without a tally, which is then None. Each
    entry must then name its range (`config.BEHAVIOUR_POINT_RANGE_LABELS`),
    as nothing else tells its points from a grade written as a digit.
    """
    tallies = [
        node
        for node in cell
        if node.tag == "span" and "tooltip" in node.get("class", "").split()
    ]
    if not tallies and not _shows_points(cell):
        return False
    elements = [node for node in cell if isinstance(node.tag, str)]
    boxes = [node for node in elements if node not in tallies]
    if (
        len(tallies) > 1
        or any(
            len(node) or not re.fullmatch(r"-?[0-9]{1,4}", markup.text(node))
            for node in tallies
        )
        or (cell.text or "").strip()
        or any((node.tail or "").strip() for node in cell)
        or _boxes(cell) != boxes
    ):
        raise LibrusError(ErrorKind.PARSE)
    tally = int(markup.text(tallies[0])) if tallies else None
    same = [known for known in collection.behaviour if known.semester == period]
    if same and not (points or repeated):
        raise LibrusError(ErrorKind.PARSE)
    merging = bool(same) and repeated and not points
    if merging and same[0].tally != tally:
        raise LibrusError(ErrorKind.PARSE)
    known = {entry.detail_id: entry for entry in same[0].entries} if merging else {}
    entries = []
    added = 0
    for box in boxes:
        anchors = [node for node in box if isinstance(node.tag, str)]
        if (
            box.getparent() is not cell
            or len(anchors) != 1
            or anchors[0].tag != "a"
            or len(anchors[0])
            or (box.text or "").strip()
            or any((node.tail or "").strip() for node in box)
        ):
            raise LibrusError(ErrorKind.PARSE)
        entry = _behaviour_point_entry(anchors[0])
        if tally is None and not (
            BEHAVIOUR_POINT_RANGE_LABELS <= dict(entry.metadata).keys()
        ):
            raise LibrusError(ErrorKind.PARSE)
        entries.append(entry)
        if merging:
            if entry.detail_id in known:
                if known[entry.detail_id] != entry:
                    raise LibrusError(ErrorKind.PARSE)
            else:
                added += 1
                collection.check_size(added)
        elif not same:
            collection.check_size(len(entries))
        elif len(entries) > len(same[0].entries):
            raise LibrusError(ErrorKind.PARSE)
    if period is not None:
        item = BehaviourPoints(period, tally, tuple(entries))
        if not same:
            collection.behaviour.append(item)
        elif merging:
            new = tuple(entry for entry in entries if entry.detail_id not in known)
            collection.behaviour[collection.behaviour.index(same[0])] = BehaviourPoints(
                period, same[0].tally, same[0].entries + new
            )
        elif same != [item]:
            raise LibrusError(ErrorKind.PARSE)
    collection.consumed.update(boxes)
    return True


def _entries(
    cell: html.HtmlElement,
    subject: str,
    period: Literal[0, 1, 2],
    collection: _Collection,
    *,
    kind: GradeKind = GradeKind.CURRENT,
    descriptive: bool = False,
    require_empty_marker: bool = True,
    points: bool = False,
    read: dict[str, NumericGrade] | None = None,
) -> None:
    """Read a grade cell's entries into `collection`.

    `read` maps the detail links of grades already read for a repeated
    behaviour row: an equal grade under a known link counts once, a different
    one fails.
    """
    boxes = _boxes(cell)
    groups = _brackets(cell, boxes) if boxes else []
    ids: dict[html.HtmlElement, str | None] = {}
    if (
        not boxes
        and require_empty_marker
        and markup.text(cell) not in GRADE_EMPTY_MARKERS
    ):
        if (
            not descriptive
            or period == 0
            or any(isinstance(node.tag, str) for node in cell)
        ):
            raise LibrusError(ErrorKind.PARSE)
        raw = markup.text(cell)
        if len(raw) > GRADE_MAX_METADATA_LENGTH:
            raise LibrusError(ErrorKind.LIMIT)
        collection.descriptive_summaries.append(
            DescriptiveGradeSummary(subject, period, raw)
        )
        collection.check_size()
    for box in boxes:
        anchors = [e for e in box if e.tag == "a"]
        descriptions = [
            e for e in box if e.tag == "span" and "ocena" in e.get("class", "").split()
        ]
        if len(anchors) + len(descriptions) != 1:
            raise LibrusError(ErrorKind.PARSE)
        if anchors:
            behaviour = (
                subject in GRADE_MERGED_SUBJECTS
                and markup.detail_id(
                    anchors[0].get("href"), BEHAVIOUR_POINTS_DETAIL_PATH_PREFIX
                )
                is not None
            )
            if behaviour and descriptive:
                # Why: a descriptive record has no category for the first line.
                raise LibrusError(ErrorKind.PARSE)
            record = (
                _behaviour_grade(anchors[0], subject, period, kind)
                if behaviour
                else _numeric(anchors[0], subject, period, kind)
            )
            if descriptive:
                href = record.href
                if href is not None and re.sub(
                    r"[\x00-\x20]", "", href
                ).casefold().startswith(("javascript:", "data:", "vbscript:")):
                    href = None
                collection.descriptive.append(
                    DescriptiveGrade(
                        record.subject,
                        record.raw,
                        record.day,
                        record.semester,
                        record.teacher,
                        record.comment,
                        record.metadata,
                        kind,
                        href,
                    )
                )
                ids[box] = collection.descriptive[-1].grade_id
            else:
                shown = (
                    None
                    if read is None or record.href is None
                    else read.get(record.href)
                )
                if shown is None:
                    collection.numeric.append(record)
                elif shown != record:
                    raise LibrusError(ErrorKind.PARSE)
                ids[box] = record.grade_id
        else:
            collection.descriptive.append(
                _descriptive(box, descriptions[0], subject, period, kind)
            )
        collection.consumed.add(box)
        collection.check_size()
    _read_corrections(groups, ids, subject, period, collection, points=points)


def _descriptive_row(cells: list[html.HtmlElement]) -> bool:
    return (
        len(cells) in (4, 6)
        and {"micro", "center", "screen-only"} <= set(cells[0].get("class", "").split())
        and all(markup.colspan(cell) == 1 for cell in cells)
    )


def _read_descriptive_row(
    cells: list[html.HtmlElement], collection: _Collection
) -> None:
    subject = markup.text(cells[1])
    collection.subject(subject, descriptive=True)
    for period in (1, 2):
        _entries(cells[period + 1], subject, period, collection, descriptive=True)
    if len(cells) == 6:
        for cell in cells[4:]:
            if _boxes(cell):
                # Why: these columns have no established semester semantics.
                raise LibrusError(ErrorKind.UNSUPPORTED_CAPABILITY)


def _period_columns(
    table: html.HtmlElement, *, points: bool = False
) -> dict[tuple[int, GradeKind], int]:
    result: dict[tuple[int, GradeKind], int] = {}
    for row in markup.rows(table):
        cells = markup.cells(row)
        if next(row.iterancestors("thead"), None) is None or not any(
            markup.text(c) == GRADE_CURRENT_HEADER for c in cells
        ):
            continue
        position = GRADE_BODY_PREFIX_COLUMNS
        sections = 0
        for cell in cells:
            if markup.text(cell) == GRADE_CURRENT_HEADER:
                sections += 1
            title = cell.get("title", "")
            label = _label(title, points=points)
            # Why: a two-line title may name the predicted period on its second line.
            named = _label(title, points=True)
            period = GRADE_PERIOD_HEADERS.get(label)
            kind = GradeKind.ANNUAL if period == 0 else GradeKind.PERIOD
            if label == GRADE_PREDICTED_ANNUAL_HEADER:
                period, kind = 0, GradeKind.PREDICTED_ANNUAL
            elif predicted := GRADE_PREDICTED_PERIOD_HEADERS.get(
                label, GRADE_PREDICTED_PERIOD_HEADERS.get(named)
            ):
                period, kind = predicted, GradeKind.PREDICTED_PERIOD
            elif label == GRADE_PREDICTED_UNNAMED_PERIOD_HEADER and sections in (1, 2):
                # Why: each period's group opens with its current-grade column.
                period, kind = sections, GradeKind.PREDICTED_PERIOD
            if period is not None:
                if (period, kind) in result or markup.colspan(cell) != 1:
                    raise LibrusError(ErrorKind.PARSE)
                result[(period, kind)] = position
            position += markup.colspan(cell)
    return result


def _read_numeric_table(
    table: html.HtmlElement, collection: _Collection, *, points: bool = False
) -> None:
    # Why: a point table aligns on its current-grade header row and may lack summaries.
    if points:
        fields, width, _ = point_layout(table)
    else:
        _, fields, width, _ = _locate(table)
    current, means = _layout(table, points=points)
    periods = _period_columns(table, points=points)
    averages = collection.point_results if points else collection.averages
    # Why: period grades shown by both tables are one record, kept from the first.
    prior = set(collection.numeric) if points else set()
    for cells in _subject_rows(table, width, points=points):
        if cells[0].getparent() in collection.publication_rows:
            continue
        if points:
            subject = _subject_columns(cells, width)[0]
            collection.point_subject(subject)
        elif _descriptive_row(cells):
            _read_descriptive_row(cells, collection)
            continue
        else:
            subject = _summary(cells, fields, width).subject
        # Why: librus-mcp#187 shows two behaviour rows; they are one subject.
        repeated = (
            not points
            and subject in GRADE_MERGED_SUBJECTS
            and (False, subject) in collection.subjects
        )
        if not points and not repeated:
            collection.subject(subject)
        read = (
            {
                record.href: record
                for record in collection.numeric
                if record.subject == subject and record.href is not None
            }
            if repeated
            else None
        )
        columns = [cell for cell in cells for _ in range(markup.colspan(cell))]
        for period in (1, 2, 0):
            index = means.get(period)
            value = (
                GradeSummaryValue(Availability.UNAVAILABLE, None)
                if index is None or markup.colspan(columns[index]) != 1
                else GradeSummaryValue(
                    Availability.AVAILABLE, markup.text(columns[index])
                )
            )
            if repeated:
                place, earlier = next(
                    (place, average)
                    for place, average in enumerate(averages)
                    if (average.subject, average.semester) == (subject, period)
                )
                averages[place] = SchoolAverage(
                    subject, period, merge_value(earlier.value, value)
                )
            else:
                averages.append(SchoolAverage(subject, period, value))
        spanning = columns[current[0]] is columns[current[1]]
        if spanning and _boxes(columns[current[0]]):
            raise LibrusError(ErrorKind.PARSE)
        seen: set[html.HtmlElement] = set()
        for period, index in enumerate(current, start=1):
            if columns[index] not in seen:
                if not (
                    subject in GRADE_MERGED_SUBJECTS
                    and _behaviour_points(
                        columns[index],
                        None if spanning else cast(Literal[1, 2], period),
                        collection,
                        points=points,
                        repeated=repeated,
                    )
                ):
                    start = len(collection.numeric)
                    _entries(
                        columns[index],
                        subject,
                        cast(Literal[1, 2], period),
                        collection,
                        points=points,
                        read=read,
                    )
                    # Why: an unlinked point entry would pass as a grade symbol.
                    if points and any(
                        record.point_grade_id is None and record.formative_id is None
                        for record in collection.numeric[start:]
                    ):
                        raise LibrusError(ErrorKind.PARSE)
                seen.add(columns[index])
        for (period, kind), index in periods.items():
            cell = columns[index]
            # Why: a behaviour period cell spanning its predicted column holds no value.
            if (
                kind is GradeKind.PREDICTED_PERIOD
                and subject in GRADE_MERGED_SUBJECTS
                and cell is columns[current[period - 1]]
            ):
                continue
            if cell in seen and _boxes(cell):
                raise LibrusError(ErrorKind.PARSE)
            start = len(collection.numeric)
            _entries(
                cell,
                subject,
                cast(Literal[0, 1, 2], period),
                collection,
                kind=kind,
                require_empty_marker=False,
                points=points,
                read=read,
            )
            collection.numeric[start:] = [
                record for record in collection.numeric[start:] if record not in prior
            ]


def _read_publications(table: html.HtmlElement, collection: _Collection) -> None:
    rows = list(markup.rows(table))
    for index, row in enumerate(rows):
        headers = [
            cell
            for cell in markup.cells(row)
            if cell.tag == "th"
            and list(cell.iter("strong"))
            and GRADE_PUBLICATION_DATE_LABEL in cell.text_content()
        ]
        if not headers:
            continue
        if len(headers) != 1 or index + 1 == len(rows):
            raise LibrusError(ErrorKind.PARSE)
        header = headers[0]
        titles = list(header.iter("strong"))
        if len(titles) != 1:
            raise LibrusError(ErrorKind.PARSE)
        title = markup.text(titles[0])
        info = markup.text(header)
        date_info = info.partition(GRADE_PUBLICATION_DATE_LABEL)[2].strip()
        day = markup.civil_date(date_info[:10])
        if len(date_info) > 10 and date_info[10] not in (" ", ",", ")"):
            raise LibrusError(ErrorKind.PARSE)
        teacher_info = info.partition(GRADE_PUBLICATION_TEACHER_LABEL)[2].strip()
        teacher = teacher_info.rsplit(")", 1)[0].strip() if teacher_info else None
        matching = {
            period
            for label, period in GRADE_PUBLICATION_PERIOD_LABELS.items()
            if re.search(r"(?<!\w)" + re.escape(label) + r"(?!\w)", title)
        }
        if len(matching) > 1:
            raise LibrusError(ErrorKind.PARSE)
        paragraphs = list(rows[index + 1].iter("p"))
        raw = "\n".join(markup.text(paragraph) for paragraph in paragraphs).strip()
        if not title or not raw:
            raise LibrusError(ErrorKind.PARSE)
        if len(raw) > GRADE_MAX_METADATA_LENGTH:
            raise LibrusError(ErrorKind.LIMIT)
        metadata = (("Data", date_info[:10]),)
        collection.descriptive.append(
            DescriptiveGrade(
                title,
                raw,
                day,
                cast(Literal[1, 2] | None, next(iter(matching), None)),
                teacher,
                None,
                metadata,
                GradeKind.PUBLICATION,
            )
        )
        collection.consumed.add(header)
        collection.publication_rows.update((row, rows[index + 1]))
        collection.check_size()


def parse_grade_records(body: bytes) -> GradeRecords:
    return read_grade_records(parse_page(body))


def read_grade_records(document: html.HtmlElement) -> GradeRecords:
    """The grade collection of an already parsed grades page."""
    collection = _Collection()
    numeric_tables = []
    tables = list(document.iter("table"))
    point_tables = [table for table in tables if is_point_table(table)]
    if len(point_tables) > 1:
        raise LibrusError(ErrorKind.PARSE)
    for table in tables:
        if not {"decorated", "stretch"} <= set(
            table.get("class", "").split()
        ) or is_point_table(table):
            continue
        if any(
            next(row.iterancestors("thead"), None) is not None
            and any(markup.text(c) == GRADE_CURRENT_HEADER for c in markup.cells(row))
            for row in markup.rows(table)
        ):
            numeric_tables.append(table)
    if len(numeric_tables) > 1:
        raise LibrusError(ErrorKind.PARSE)
    formative_tables = [table for table in tables if is_formative_table(table)]
    if len(formative_tables) > 1:
        raise LibrusError(ErrorKind.PARSE)
    formative: tuple[FormativeGrade, ...] = ()
    for table in tables:
        if table in formative_tables:
            formative = read_formative_table(table, collection.count_formative)
            continue
        _read_publications(table, collection)
        if table in numeric_tables:
            _read_numeric_table(table, collection)
        elif table in point_tables:
            _read_numeric_table(table, collection, points=True)
        else:
            for row in markup.rows(table):
                if markup.in_header(row):
                    # Why: the header row has a subject row's shape ("Przedmiot").
                    continue
                cells = markup.cells(row)
                if _descriptive_row(cells):
                    _read_descriptive_row(cells, collection)
                elif (
                    cells
                    and cells[0].tag == "td"
                    and {"micro", "center", "screen-only"}
                    <= set(cells[0].get("class", "").split())
                ):
                    raise LibrusError(ErrorKind.PARSE)
    grade_tables = numeric_tables + point_tables
    for element in document.iter():
        if not isinstance(element.tag, str) or element in collection.consumed:
            continue
        dated_box = "grade-box" in element.get("class", "").split() and any(
            "Data:" in (node.get("title") or "") for node in element.iter()
        )
        if dated_box:
            if any(parent in grade_tables for parent in element.iterancestors("table")):
                # Why: a nested detail-mirror table repeats grades already read.
                cell = next(element.iterancestors("td", "th"), None)
                if (
                    cell is not None
                    and next(cell.iterancestors("table"), None) not in grade_tables
                ):
                    continue
            raise LibrusError(ErrorKind.UNSUPPORTED_CAPABILITY)
    for anchor in document.iter("a"):
        # Why: a formative link outside the known tables is a new layout.
        if markup.detail_id(
            anchor.get("href"), FORMATIVE_DETAIL_PATH_PREFIX
        ) and not any(
            parent in grade_tables or parent in formative_tables
            for parent in anchor.iterancestors("table")
        ):
            raise LibrusError(ErrorKind.UNSUPPORTED_CAPABILITY)
    if (
        not collection.subjects
        and not collection.point_subjects
        and not collection.descriptive
    ):
        raise LibrusError(ErrorKind.PARSE)
    for descriptive, subject in sorted(collection.subjects):
        if descriptive and (False, subject) not in collection.subjects:
            collection.averages.extend(
                SchoolAverage(
                    subject,
                    period,
                    GradeSummaryValue(Availability.UNAVAILABLE, None),
                )
                for period in (1, 2, 0)
            )
    return GradeRecords(
        tuple(collection.numeric),
        tuple(collection.descriptive),
        tuple(collection.averages),
        tuple(collection.descriptive_summaries),
        formative,
        tuple(collection.point_results),
        tuple(collection.corrections),
        tuple(collection.behaviour),
    )
