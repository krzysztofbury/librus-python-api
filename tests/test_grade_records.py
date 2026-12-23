import asyncio
from datetime import date
from html import escape

import pytest

from librus_python_api import (
    Availability,
    BehaviourPointEntry,
    BehaviourPoints,
    GradeKind,
    GradeView,
)
from librus_python_api.config import GRADE_MAX_METADATA_LENGTH, GRADE_MAX_RECORDS
from librus_python_api.exceptions import (
    LimitError,
    ParseError,
    UnsupportedCapabilityError,
)
from librus_python_api.grade_parsers import parse_final_grades
from librus_python_api.grade_records import parse_grade_records
from tests.grade_records_support import (
    BEHAVIOUR_TOOLTIP,
    FORMATIVE_LINK,
    GRADE_LINK,
    GradeRecordsFixture,
    behaviour_box,
    behaviour_grade_box,
    behaviour_points,
    behaviour_row,
    grade_box,
    grades_html,
    observed_point_page,
    point_box,
    point_row,
    point_table,
)
from tests.http_support import serve


@pytest.mark.parametrize(
    "day,expected",
    [
        ("2026-09-30", "2026-09-30"),
        ("2026-09-30 (śr.)", "2026-09-30"),
        ("2026-10-04 (nd.)", "2026-10-04"),
        ("2026-10-04 (ndz.)", "2026-10-04"),
        ("2026-11-15 (nd.)", "2026-11-15"),
        ("2026-11-15 (ndz.)", "2026-11-15"),
        ("2026-11-16 (pon.)", "2026-11-16"),
    ],
)
def test_grade_date_is_a_civil_date_with_optional_display_weekday(
    day: str, expected: str
) -> None:
    # Why: a live page showed the short Sunday label "nd." beside "ndz.".
    result = parse_grade_records(grades_html(first=grade_box(day=day)).encode())
    (grade,) = result.numeric
    assert grade.day.isoformat() == expected
    assert dict(grade.metadata)["Data"] == day


@pytest.mark.parametrize(
    "day",
    [
        "2026-02-30",
        "2026-09-30 (unknown)",
        "2026-09-30 12:00",
        "",
        # Why: known weekday labels naming the wrong day of the week.
        "2026-11-15 (pon.)",
        "2026-11-16 (ndz.)",
        "2026-11-16 (nd.)",
    ],
)
def test_invalid_or_unevidenced_grade_date_is_not_silently_skipped(day: str) -> None:
    with pytest.raises(ParseError) as caught:
        parse_grade_records(grades_html(first=grade_box(day=day)).encode())
    assert caught.value.__context__ is None


def _with_behaviour(first: str | None = None, second: str | None = None) -> bytes:
    return grades_html(rows=behaviour_row(first, second)).encode()


def test_behaviour_starting_points_are_not_a_malformed_grade_cell() -> None:
    records = parse_grade_records(
        _with_behaviour(behaviour_points(), behaviour_points())
    )
    other = parse_grade_records(
        _with_behaviour(behaviour_points("45"), behaviour_points("0"))
    )
    assert (records.numeric, records.averages) == (other.numeric, other.averages)
    assert [(p.semester, p.tally) for p in other.behaviour_points] == [(1, 45), (2, 0)]
    assert [g.subject for g in records.numeric] == ["Fixture Language"]
    assert [
        (a.semester, a.value.availability)
        for a in records.averages
        if a.subject == "Zachowanie"
    ] == [
        (1, Availability.UNAVAILABLE),
        (2, Availability.UNAVAILABLE),
        (0, Availability.AVAILABLE),
    ]


def test_behaviour_running_total_alone_is_not_a_malformed_grade_cell() -> None:
    total = '<span class="tooltip" title="Fixture points history"> {} </span>'
    records = parse_grade_records(
        _with_behaviour(total.format("120"), total.format("-15"))
    )
    assert [g.subject for g in records.numeric] == ["Fixture Language"]
    assert records.descriptive == ()
    assert records.descriptive_summaries == ()


def test_behaviour_point_entries_are_recognized_but_never_reported_as_grades() -> None:
    boxes = behaviour_box() + behaviour_box("-2", "902")
    records = parse_grade_records(_with_behaviour(behaviour_points(boxes=boxes), "-"))
    assert [g.subject for g in records.numeric] == ["Fixture Language"]
    assert records.descriptive == ()


def test_behaviour_points_are_a_typed_value_beside_the_grades() -> None:
    boxes = behaviour_box("+5", "11") + behaviour_box("-3", "12")
    records = parse_grade_records(
        _with_behaviour(behaviour_points("50", boxes), behaviour_points("-7"))
    )
    remark = (
        ("Zakres od", "1"),
        ("Zakres do", "5"),
        ("Data wystawienia", "2026-09-21"),
        ("Dodał", "Teacher Fixture"),
        ("Komentarz", "Fixture remark"),
    )
    assert records.behaviour_points == (
        BehaviourPoints(
            1,
            50,
            (
                BehaviourPointEntry(
                    5, "11", "fixture points category(+5)", date(2026, 9, 21), remark
                ),
                BehaviourPointEntry(
                    -3, "12", "fixture points category(-3)", date(2026, 9, 21), remark
                ),
            ),
        ),
        BehaviourPoints(2, -7, ()),
    )
    # Why: same grades as plain behaviour cells keep notification identities.
    plain = parse_grade_records(_with_behaviour("-", "-"))
    assert plain.behaviour_points == ()
    assert (records.numeric, records.descriptive, records.averages) == (
        plain.numeric,
        plain.descriptive,
        plain.averages,
    )
    assert parse_grade_records(grades_html().encode()).behaviour_points == ()


def test_behaviour_points_keep_school_text_out_of_reprs() -> None:
    (item,) = parse_grade_records(
        _with_behaviour(behaviour_points("4321", behaviour_box("+987", "11")), "-")
    ).behaviour_points
    (entry,) = item.entries
    for text in (repr(item), repr(entry), repr(item.entries)):
        assert "Teacher Fixture" not in text
        assert "fixture points category" not in text
        assert "4321" not in text
        assert "987" not in text
        assert "2026" not in text


def test_a_tally_alone_is_an_item_without_entries() -> None:
    total = '<span class="tooltip" title="Fixture points history"> {} </span>'
    records = parse_grade_records(_with_behaviour(total.format("120"), "-"))
    assert records.behaviour_points == (BehaviourPoints(1, 120, ()),)


NO_RANGE_TOOLTIP = BEHAVIOUR_TOOLTIP.replace("<br/>Zakres od: 1<br/>Zakres do: 5", "")


def test_a_tallied_entry_needs_no_range_labels() -> None:
    # Why: only an entry without a tally must name its range.
    cell = behaviour_points("50", behaviour_box("+5", "11", NO_RANGE_TOOLTIP))
    records = parse_grade_records(_with_behaviour(cell, "-"))
    remark = (
        ("Data wystawienia", "2026-09-21"),
        ("Dodał", "Teacher Fixture"),
        ("Komentarz", "Fixture remark"),
    )
    entry = BehaviourPointEntry(
        5, "11", "fixture points category(+5)", date(2026, 9, 21), remark
    )
    assert records.behaviour_points == (BehaviourPoints(1, 50, (entry,)),)


def test_point_entries_without_a_tally_are_an_item_with_no_tally() -> None:
    # Why: one school's behaviour cell holds unsigned entries and no tally span.
    cell = "\n" + behaviour_box("3", "11") + " \n" + behaviour_box("2", "12") + " "
    records = parse_grade_records(_with_behaviour(cell, " "))
    (item,) = records.behaviour_points
    assert (item.semester, item.tally) == (1, None)
    assert [(e.points, e.detail_id, e.day) for e in item.entries] == [
        (3, "11", date(2026, 9, 21)),
        (2, "12", date(2026, 9, 21)),
    ]
    plain = parse_grade_records(_with_behaviour(" ", " "))
    assert plain.behaviour_points == ()
    assert (records.numeric, records.averages) == (plain.numeric, plain.averages)
    later = parse_grade_records(_with_behaviour(" ", cell)).behaviour_points
    assert later == (BehaviourPoints(2, None, item.entries),)


@pytest.mark.parametrize(
    "cell",
    [
        behaviour_box(tooltip=BEHAVIOUR_TOOLTIP.replace("<br/>Zakres od: 1", "")),
        behaviour_box(tooltip=BEHAVIOUR_TOOLTIP.replace("<br/>Zakres do: 5", "")),
        behaviour_box() + behaviour_grade_box(),
        behaviour_grade_box() + behaviour_box(),
        behaviour_box("3", "11") + behaviour_box("2", "12", NO_RANGE_TOOLTIP),
        behaviour_box() + grade_box(),
        behaviour_box() + "Fixture text",
        "50 " + behaviour_box(),
        f"<b>{behaviour_box()}</b>",
        behaviour_box().replace("</a>", "</a><a>1</a>"),
    ],
    ids=[
        "no-range-start",
        "no-range-end",
        "points-then-symbol",
        "symbol-then-points",
        "later-entry-without-range",
        "ordinary-grade",
        "text-after",
        "bare-number",
        "nested",
        "second-link",
    ],
)
def test_point_entries_without_a_tally_fail_closed(cell: str) -> None:
    with pytest.raises(ParseError):
        parse_grade_records(_with_behaviour(cell, "-"))


def _box_with(before: str = "", after: str = "") -> str:
    """A point entry whose grade box holds more than its link."""
    box = behaviour_box("2", "12")
    return box.replace("<a ", f"{before}<a ").replace("</a>", f"</a>{after}")


@pytest.mark.parametrize("tallied", [True, False], ids=["tally", "no-tally"])
@pytest.mark.parametrize(
    "box",
    [
        _box_with(before="Fixture text"),
        _box_with(after="*"),
        _box_with(before="<!-- Fixture -->Fixture text"),
        _box_with(after="<!-- Fixture -->Fixture text"),
    ],
    ids=["before-link", "after-link", "comment-before", "comment-after"],
)
def test_text_beside_a_point_entrys_link_fails(box: str, tallied: bool) -> None:
    boxes = behaviour_box("3", "11") + box
    cell = behaviour_points(boxes=boxes) if tallied else boxes
    with pytest.raises(ParseError):
        parse_grade_records(_with_behaviour(cell, "-"))


@pytest.mark.parametrize("tallied", [True, False], ids=["tally", "no-tally"])
def test_blank_space_and_comments_beside_a_point_entrys_link_are_not_text(
    tallied: bool,
) -> None:
    blank = "\n <!-- Fixture --> &#160;\n"

    def read(box: str) -> tuple[BehaviourPoints, ...]:
        cell = behaviour_points(boxes=box) if tallied else box
        return parse_grade_records(_with_behaviour(cell, "-")).behaviour_points

    padded = read(_box_with(blank, blank))
    assert padded == read(_box_with())
    assert [entry.points for entry in padded[0].entries] == [2]


def test_point_entries_without_a_tally_outside_the_behaviour_row_fail() -> None:
    with pytest.raises(ParseError):
        parse_grade_records(grades_html(first=behaviour_box()).encode())
    row = _spanning_behaviour_row(behaviour_box())
    with pytest.raises(ParseError):
        parse_grade_records(grades_html(rows=row).encode())


def _spanning_behaviour_row(cell: str) -> str:
    return (
        '<tr><td class="center micro screen-only"></td><td>Zachowanie</td>'
        f'<td colspan="5">{cell}</td><td>-</td><td>-</td><td>-</td></tr>'
    )


def test_a_spanning_tally_alone_parses_without_an_item() -> None:
    # Why: a spanning tally's period would be a guess, so it yields no item.
    records = parse_grade_records(
        grades_html(rows=_spanning_behaviour_row(behaviour_points())).encode()
    )
    assert records.behaviour_points == ()
    assert [g.subject for g in records.numeric] == ["Fixture Language"]
    row = _spanning_behaviour_row(behaviour_points(boxes=behaviour_box()))
    with pytest.raises(ParseError):
        parse_grade_records(grades_html(rows=row).encode())


def _overflowing_behaviour_row(spans: tuple[int, int, int] = (2, 2, 3)) -> str:
    """The behaviour row with spans 1+1+2+1+2+1+3: one column wider than the
    ten-column header, as reported in #189. Summary values are distinct."""
    first, second, last = spans
    return (
        '<tr class="bolded line0"><td class="center micro screen-only"></td>'
        f'<td>Zachowanie</td><td colspan="{first}">'
        f"{behaviour_points(boxes=behaviour_box())}</td>"
        f'<td class="center">good</td><td colspan="{second}">{behaviour_points()}'
        f'</td><td>fair</td><td class="center" colspan="{last}">very good</td></tr>'
    )


def test_a_behaviour_row_whose_last_cell_runs_past_the_header_parses() -> None:
    body = grades_html(rows=_overflowing_behaviour_row()).encode()
    records = parse_grade_records(body)
    usual = parse_grade_records(_with_behaviour())
    assert (records.numeric, records.behaviour_points) == (
        usual.numeric,
        usual.behaviour_points,
    )
    # Why: the last cell spans the annual average and grade: no average value.
    assert [
        (a.semester, a.value.availability)
        for a in records.averages
        if a.subject == "Zachowanie"
    ] == [
        (1, Availability.UNAVAILABLE),
        (2, Availability.UNAVAILABLE),
        (0, Availability.UNAVAILABLE),
    ]
    behaviour = next(s for s in parse_final_grades(body) if s.subject == "Zachowanie")
    assert (
        behaviour.midterm.raw,
        behaviour.predicted_annual.raw,
        behaviour.annual.raw,
    ) == ("good", "fair", "very good")


@pytest.mark.parametrize(
    "row",
    [
        # Why: an inner cell one column wider makes the summary read shifted cells.
        _overflowing_behaviour_row((2, 3, 2)),
        _overflowing_behaviour_row((1, 3, 3)),
        _overflowing_behaviour_row((2, 2, 4)),
        _overflowing_behaviour_row((4, 2, 1)),
        _overflowing_behaviour_row((2, 2, 2)).replace(
            "</td></tr>", "</td><td>-</td></tr>"
        ),
    ],
    ids=["shifted-inner", "shifted-first", "two-over", "inner-cell", "extra-cell"],
)
def test_other_behaviour_rows_wider_than_the_header_still_fail(row: str) -> None:
    body = grades_html(rows=row).encode()
    with pytest.raises(ParseError):
        parse_grade_records(body)
    with pytest.raises(ParseError):
        parse_final_grades(body)


TALLY = "tally"


def _behaviour_cells(*cells: tuple[int, str]) -> str:
    """A behaviour row of (colspan, value) cells after the two prefix cells.

    `grades_html` puts the current grades in columns 2 and 5, the midterm in
    4, the predicted grade in 7 and the annual grade in 9 (width 10). TALLY
    stands for a period's points cell: starting points and point entries.
    """
    return (
        '<tr class="bolded line0"><td class="center micro screen-only"></td>'
        "<td>Zachowanie</td>"
        + "".join(
            f'<td colspan="{span}">'
            f"{behaviour_points() if value == TALLY else escape(value)}</td>"
            for span, value in cells
        )
        + "</tr>"
    )


@pytest.mark.parametrize(
    ("row", "expected"),
    [
        (
            _behaviour_cells(
                (2, TALLY),
                (1, "good"),
                (2, TALLY),
                (1, "fair"),
                (1, "-"),
                (1, "very good"),
            ),
            ("good", "fair", "very good"),
        ),
        # Why: the point table and #189 merge the annual grade with the average.
        (
            _behaviour_cells(
                (2, TALLY), (1, "good"), (2, TALLY), (1, "fair"), (2, "very good")
            ),
            ("good", "fair", "very good"),
        ),
        (
            _behaviour_cells(
                (1, TALLY),
                (2, "good"),
                (2, TALLY),
                (1, "fair"),
                (1, "-"),
                (1, "very good"),
            ),
            ("good", "fair", "very good"),
        ),
    ],
    ids=["observed", "annual-over-average", "midterm-over-average"],
)
def test_a_behaviour_field_may_share_a_cell_with_columns_other_than_grades(
    row: str, expected: tuple[str, str, str]
) -> None:
    body = grades_html(rows=row).encode()
    parse_grade_records(body)
    behaviour = next(s for s in parse_final_grades(body) if s.subject == "Zachowanie")
    assert (
        behaviour.midterm.raw,
        behaviour.predicted_annual.raw,
        behaviour.annual.raw,
    ) == expected


@pytest.mark.parametrize(
    "row",
    [
        _behaviour_cells(
            (2, TALLY), (1, "good"), (3, TALLY), (1, "-"), (1, "very good")
        ),
        _behaviour_cells(
            (3, TALLY), (2, TALLY), (1, "fair"), (1, "-"), (1, "very good")
        ),
        # Why: even "-" may belong to the grades column, so it is not the midterm.
        _behaviour_cells(
            (2, TALLY),
            (2, "-"),
            (1, "-"),
            (1, "fair"),
            (1, "-"),
            (1, "very good"),
        ),
        _spanning_behaviour_row(behaviour_points()),
    ],
    ids=[
        "tally-over-predicted",
        "tally-over-midterm",
        "midterm-over-grades",
        "tally-over-both-periods",
    ],
)
def test_a_behaviour_field_never_comes_from_a_current_grades_cell(row: str) -> None:
    body = grades_html(rows=row).encode()
    with pytest.raises(ParseError):
        parse_final_grades(body)
    # Why: grade records read no summary value from the row.
    records = parse_grade_records(body)
    assert [g.subject for g in records.numeric] == ["Fixture Language"]


@pytest.mark.parametrize(
    "tooltip",
    [
        BEHAVIOUR_TOOLTIP + "<br/>Kategoria: Fixture",
        BEHAVIOUR_TOOLTIP.replace("Zakres od", "Zakres"),
        BEHAVIOUR_TOOLTIP.partition("<br/>")[2],
        "Dodał: Teacher Fixture<br/>" + BEHAVIOUR_TOOLTIP.partition("<br/>")[2],
        BEHAVIOUR_TOOLTIP.replace("<br />Data wystawienia: 2026-09-21", ""),
        BEHAVIOUR_TOOLTIP.replace("2026-09-21", "2026-02-30"),
        BEHAVIOUR_TOOLTIP.replace("Data wystawienia", "Data"),
        "",
    ],
    ids=[
        "unknown-label",
        "renamed-range-label",
        "missing-first-line",
        "label-as-first-line",
        "no-issue-date",
        "impossible-date",
        "renamed-date-label",
        "empty",
    ],
)
def test_behaviour_point_entry_tooltip_fails_closed(tooltip: str) -> None:
    cell = behaviour_points(boxes=behaviour_box(tooltip=tooltip))
    with pytest.raises(ParseError):
        parse_grade_records(_with_behaviour(cell, "-"))


@pytest.mark.parametrize("count", [GRADE_MAX_RECORDS, GRADE_MAX_RECORDS + 1])
def test_behaviour_point_entries_share_the_grade_record_bound(count: int) -> None:
    grades = grade_box(extra="") * (count - 2)
    cell = behaviour_points(boxes=behaviour_box() + behaviour_box("-1", "902"))
    body = grades_html(first=grades, rows=behaviour_row(cell, "-")).encode()
    if count == GRADE_MAX_RECORDS:
        records = parse_grade_records(body)
        assert len(records.numeric) + len(records.behaviour_points[0].entries) == count
    else:
        with pytest.raises(LimitError):
            parse_grade_records(body)


def _point_behaviour_row(cell: str) -> str:
    return (
        '<tr class="line0"><td class="center micro screen-only"><img '
        'id="przedmioty_OP_zachowanie_node"></td><td>Zachowanie</td>'
        f'<td colspan="2">{cell}</td><td class="center"> - </td>'
        f'<td colspan="2">-</td><td class="center"> - </td>'
        '<td class="center"> - </td></tr>'
    )


@pytest.mark.parametrize("count", [GRADE_MAX_RECORDS, GRADE_MAX_RECORDS + 1])
def test_behaviour_points_shown_by_both_tables_count_once_toward_the_bound(
    count: int,
) -> None:
    grades = grade_box(extra="") * (count - 2)
    cell = behaviour_points(boxes=behaviour_box() + behaviour_box("-1", "902"))
    extra = point_table(_point_behaviour_row(cell))
    body = grades_html(first=grades, rows=behaviour_row(cell, "-"), extra=extra)
    if count == GRADE_MAX_RECORDS:
        records = parse_grade_records(body.encode())
        (item,) = records.behaviour_points
        assert len(records.numeric) + len(item.entries) == count
    else:
        with pytest.raises(LimitError):
            parse_grade_records(body.encode())


def test_behaviour_points_shown_by_both_tables_are_one_item() -> None:
    cell = behaviour_points("50", behaviour_box("+5", "11"))
    extra = point_table(point_row() + _point_behaviour_row(cell))
    body = grades_html(rows=behaviour_row(cell, "-"), extra=extra)
    (item,) = parse_grade_records(body.encode()).behaviour_points
    assert (item.semester, item.tally, len(item.entries)) == (1, 50, 1)
    alone = grades_html(rows=behaviour_row("-", "-"), extra=extra)
    assert parse_grade_records(alone.encode()).behaviour_points == (item,)
    other = point_table(point_row() + _point_behaviour_row(behaviour_points("49")))
    with pytest.raises(ParseError):
        parse_grade_records(
            grades_html(rows=behaviour_row(cell, "-"), extra=other).encode()
        )


def _without_predicted(rows: str) -> bytes:
    """librus-mcp#187's header: Okres 2 ends with its own midterm column."""
    body = grades_html(rows=rows)
    predicted = '<th title="Przewidywana ocena roczna">Predicted</th>'
    assert body.count(predicted) == 1
    return body.replace(
        predicted, '<th title="Ocena śródroczna z drugiego okresu">Midterm</th>'
    ).encode()


def _standard_behaviour_row(
    first: str | None = None, midterm: str = "good", last: str = "-"
) -> str:
    """The behaviour row of librus-mcp#187: spans 1+1+2+1+2+3, ten columns."""
    if first is None:
        first = behaviour_points("50", behaviour_box("+5", "11"))
    return (
        '<tr class="bolded line0"><td class="center micro screen-only"></td>'
        f'<td>Zachowanie</td><td colspan="2">{first}</td>'
        f'<td class="center">{midterm}</td><td colspan="2">-</td>'
        f'<td class="center" colspan="3">{last}</td></tr>'
    )


def _plain_behaviour_row(first: str = "Brak ocen", midterm: str = "-") -> str:
    """A ten-cell row titled Zachowanie, no merged cells."""
    return (
        '<tr class="line0"><td class="center micro screen-only"></td>'
        f"<td>Zachowanie</td><td>{first}</td><td>-</td><td>{midterm}</td>"
        "<td>Brak ocen</td><td>-</td><td>-</td><td>-</td><td>-</td></tr>"
    )


HINT = (
    '<img class="tooltip helper-icon" alt="Fixture hint" title="Fixture hint"'
    ' src="/images/fixture-help.png">'
)


def _observed_subject_row(subject: str, node: str, line: int, first: str) -> str:
    """A subject row of librus-mcp#187's masked dump and its hidden detail row.

    The subject cell ends with a small flag link; each average cell holds only
    a tooltip icon.
    """
    return (
        f'<tr class="line{line}"><td class="center micro screen-only"><img'
        f' src="/images/tree_colapsed.png" id="przedmioty_{node}_node"'
        f' onclick="showHide.Fixture({node})"></td><td>{subject}<a'
        ' href="javascript:void(0);" title="Fixture flag"><img'
        ' src="/images/fixture-flag.png" border="0"></a></td>'
        f'<td>{first}</td><td>{HINT}</td><td class="center">-</td>'
        f'<td>Brak ocen</td><td class="center">{HINT}</td><td class="center">-</td>'
        f'<td class="center">{HINT}</td><td class="center">-</td></tr>'
        f'<tr class="line{line}" name="przedmioty_all" id="przedmioty_{node}"'
        ' style="display: none;"><td colspan="14"><table class="stretch"><thead>'
        '<tr class=""><td>Ocena</td></tr></thead><tbody><tr class="line1">'
        "<td>Brak ocen</td></tr></tbody><tfoot><tr><td></td></tr></tfoot></table>"
        "</td></tr>"
    )


def _observed_repeated_behaviour_page() -> bytes:
    """The two Zachowanie rows of librus-mcp#187, as its masked dump shows them.

    The earlier one is an ordinary subject row in alphabetical order with no
    grades or summaries; the table ends with the standard behaviour row, whose
    period cells are empty. The header has no predicted columns.
    """
    head = (
        '<thead><tr><th class="micro screen-only" rowspan="2"><img'
        ' src="/images/tree_colapsed.png" id="przedmioty_all_node"'
        ' onclick="showHide.FixtureAll()"></th><td rowspan="2">Przedmiot</td>'
        '<td colspan="3" class="colspan center"><span>Okres 1</span></td>'
        '<td colspan="3" class="colspan center"><span>Okres 2</span></td>'
        '<td colspan="2" class="colspan center"><span>Koniec roku</span></td></tr>'
        '<tr><td class="no-border-top spacing">Oceny bieżące</td>'
        '<td class="no-border-top no-border-left" title="Średnia ocen">Śr.I</td>'
        '<td class="no-border-top" title="Ocena śródroczna z pierwszego okresu">'
        'I</td><td class="no-border-top">Oceny bieżące</td>'
        '<td class="no-border-top" title="Średnia ocen z drugiego okresu">Śr.II</td>'
        '<td class="no-border-top" title="Ocena śródroczna z drugiego okresu">'
        'II</td><td class="no-border-top" title="Średnia roczna">Śr.R</td>'
        '<td class="no-border-top" title="Ocena roczna">R</td></tr></thead>'
    )
    behaviour = (
        '<tr class="bolded line0"><td class="center micro screen-only"></td>'
        '<td>Zachowanie</td><td colspan="2"></td><td class="center">-</td>'
        '<td colspan="2"></td><td class="center" colspan="3">-</td></tr>'
    )
    rows = (
        _observed_subject_row("Fixture Biology", "10001", 0, ORDINARY_GRADE)
        + _observed_subject_row("Zachowanie", "10002", 1, "Brak ocen")
        + _observed_subject_row("Fixture Zoology", "10003", 0, "Brak ocen")
        + behaviour
    )
    return (
        '<!doctype html><html><body><table class="decorated stretch">'
        f"{head}{rows}</table></body></html>"
    ).encode()


ENTRY_11 = behaviour_box("+5", "11")
ENTRY_12 = behaviour_box("-2", "12")
ORDINARY_GRADE = grade_box("5", extra="", href=GRADE_LINK.format(1001))


def test_the_observed_repeated_behaviour_row_is_one_subject_in_grade_records() -> None:
    # Why: librus-mcp#187, the second Zachowanie row failed the whole read.
    records = parse_grade_records(_observed_repeated_behaviour_page())
    assert [(g.subject, g.raw) for g in records.numeric] == [("Fixture Biology", "5")]
    assert records.behaviour_points == ()
    assert [
        (a.semester, a.value.availability, a.value.raw)
        for a in records.averages
        if a.subject == "Zachowanie"
    ] == [
        (1, Availability.AVAILABLE, ""),
        (2, Availability.AVAILABLE, ""),
        (0, Availability.AVAILABLE, ""),
    ]


def test_the_observed_repeated_behaviour_row_is_one_subject_in_final_grades() -> None:
    summaries = parse_final_grades(_observed_repeated_behaviour_page())
    assert [(s.subject, s.midterm.raw, s.annual.raw) for s in summaries] == [
        ("Fixture Biology", "-", "-"),
        ("Zachowanie", "-", "-"),
        ("Fixture Zoology", "-", "-"),
    ]


@pytest.mark.parametrize(
    ("earlier", "grades"),
    [
        (_plain_behaviour_row(ORDINARY_GRADE), [("Zachowanie", "5")]),
        (_standard_behaviour_row(), []),
    ],
    ids=["plain-with-grade", "standard"],
)
def test_a_repeated_behaviour_row_is_one_subject_counted_once(
    earlier: str, grades: list[tuple[str, str]]
) -> None:
    later = _standard_behaviour_row(behaviour_points("50", ENTRY_11 + ENTRY_12))
    body = _without_predicted(earlier + later)
    records = parse_grade_records(body)
    assert [(g.subject, g.raw) for g in records.numeric] == [
        ("Fixture Language", "4+"),
        *grades,
    ]
    (item,) = records.behaviour_points
    assert (item.semester, item.tally) == (1, 50)
    assert [entry.detail_id for entry in item.entries] == ["11", "12"]
    summaries = parse_final_grades(body)
    assert [s.subject for s in summaries] == ["Fixture Language", "Zachowanie"]
    assert (summaries[1].midterm.raw, summaries[1].annual.raw) == ("good", "-")


def test_a_repeated_behaviour_row_keeps_the_assigned_average() -> None:
    later = _standard_behaviour_row()
    records = parse_grade_records(
        _without_predicted(
            _plain_behaviour_row().replace("<td>-</td>", "<td>5,00</td>", 1) + later
        )
    )
    assert [
        (a.semester, a.value.availability, a.value.raw)
        for a in records.averages
        if a.subject == "Zachowanie"
    ] == [
        (1, Availability.AVAILABLE, "5,00"),
        (2, Availability.AVAILABLE, "-"),
        (0, Availability.AVAILABLE, "-"),
    ]


def test_a_grade_shown_by_both_behaviour_rows_is_one_record() -> None:
    body = _without_predicted(
        _plain_behaviour_row(ORDINARY_GRADE) + _standard_behaviour_row(ORDINARY_GRADE)
    )
    records = parse_grade_records(body)
    assert [g.raw for g in records.numeric if g.subject == "Zachowanie"] == ["5"]


@pytest.mark.parametrize(
    "rows",
    [
        _standard_behaviour_row(behaviour_points("49")) + _standard_behaviour_row(),
        _standard_behaviour_row()
        + _standard_behaviour_row(behaviour_points("50", behaviour_box("+4", "11"))),
        _plain_behaviour_row(ORDINARY_GRADE)
        + _standard_behaviour_row(
            grade_box("4", extra="", href=GRADE_LINK.format(1001))
        ),
        _plain_behaviour_row().replace("<td>-</td>", "<td>5,00</td>", 1)
        + _plain_behaviour_row().replace("<td>-</td>", "<td>4,00</td>", 1),
    ],
    ids=["other-tally", "other-entry", "other-grade", "other-average"],
)
def test_repeated_behaviour_rows_that_disagree_fail(rows: str) -> None:
    with pytest.raises(ParseError):
        parse_grade_records(_without_predicted(rows))


def test_repeated_behaviour_rows_with_different_summaries_fail() -> None:
    body = _without_predicted(
        _plain_behaviour_row(midterm="fair") + _standard_behaviour_row()
    )
    parse_grade_records(body)
    with pytest.raises(ParseError):
        parse_final_grades(body)


def test_a_repeated_ordinary_subject_still_fails() -> None:
    row = (
        '<tr><td class="center micro screen-only"></td><td>Fixture Language</td>'
        "<td>Brak ocen</td><td>-</td><td>-</td><td>Brak ocen</td><td>-</td>"
        "<td>-</td><td>-</td><td>-</td></tr>"
    )
    body = _without_predicted(row)
    with pytest.raises(ParseError):
        parse_grade_records(body)
    with pytest.raises(ParseError):
        parse_final_grades(body)


def test_behaviour_grade_symbol_entries_are_grades_with_their_category() -> None:
    # Why: #114, the grade-symbol entry with no points cell failed the read.
    records = parse_grade_records(
        _with_behaviour(
            behaviour_grade_box(), behaviour_grade_box("bdb", "bardzo dobre", "904")
        )
    )
    behaviour = [g for g in records.numeric if g.subject == "Zachowanie"]
    assert [(g.raw, g.semester, g.category, g.day) for g in behaviour] == [
        ("wz", 1, "wzorowe", date(2026, 10, 16)),
        ("bdb", 2, "bardzo dobre", date(2026, 10, 16)),
    ]
    assert behaviour[0].teacher is None
    assert behaviour[0].counts_toward_average is None
    assert behaviour[0].weight is None
    assert behaviour[0].href == "/przegladaj_oceny/zachowanie_szczegoly/903"
    assert behaviour[0].metadata == (
        ("Data wystawienia", "2026-10-16"),
        ("Dodał", "Teacher Fixture"),
    )
    assert [g.subject for g in records.numeric if g.subject != "Zachowanie"] == [
        "Fixture Language"
    ]
    # Why: the reporter's reproduction, in an ordinary-width row.
    alone = parse_grade_records(
        grades_html(first=behaviour_grade_box(), subject="Zachowanie").encode()
    )
    assert [(g.raw, g.category) for g in alone.numeric] == [("wz", "wzorowe")]


@pytest.mark.parametrize(
    "first",
    [
        behaviour_grade_box("3"),
        behaviour_grade_box("+2"),
        behaviour_grade_box("1.5"),
        behaviour_grade_box("+ 3"),
        behaviour_grade_box(""),
        behaviour_grade_box().replace("Data wystawienia", "Data"),
        behaviour_grade_box().replace("Dodał:", "Dodał"),
        # Why: a labelled first line means the heading is missing.
        behaviour_grade_box(heading="Dodał: Teacher Fixture").replace(
            "&lt;br /&gt;Dodał: Teacher Fixture", ""
        ),
        behaviour_grade_box(heading="Komentarz: Fixture remark"),
        behaviour_grade_box(heading="Data wystawienia: 2026-10-01"),
        behaviour_grade_box().replace('title="', 'data-x="'),
        behaviour_box("wz"),
        behaviour_points(boxes=behaviour_grade_box()),
    ],
)
def test_behaviour_grade_entry_layout_fails_closed(first: str) -> None:
    with pytest.raises(ParseError):
        parse_grade_records(_with_behaviour(first, "-"))


def test_an_unlabelled_tooltip_line_still_fails_outside_behaviour_entries() -> None:
    entry = behaviour_grade_box()
    with pytest.raises(ParseError):
        parse_grade_records(grades_html(first=entry).encode())
    ordinary = entry.replace("zachowanie_szczegoly", "szczegoly")
    with pytest.raises(ParseError):
        parse_grade_records(grades_html(first=ordinary, subject="Zachowanie").encode())
    # Why: a descriptive row has no category to keep the first line in.
    row = (
        '<tr><td class="micro center screen-only"></td><td>Zachowanie</td>'
        f"<td>{entry}</td><td></td></tr>"
    )
    with pytest.raises(ParseError):
        parse_grade_records(
            f'<html><body><table class="decorated">{row}</table></body></html>'.encode()
        )


@pytest.mark.parametrize(
    "first",
    [
        behaviour_points("many"),
        behaviour_points("1.5"),
        behaviour_points("<b>50</b>"),
        '<span class="fixture">50</span>',
        behaviour_points() + behaviour_points(),
        behaviour_points() + "Fixture text",
        behaviour_points(boxes="<b>Fixture</b>"),
        behaviour_points(boxes=grade_box()),
        behaviour_points(boxes=behaviour_box(href="fixture-link")),
        behaviour_points(boxes=behaviour_box("many")),
        behaviour_points(boxes=behaviour_box().replace("</a>", "</a><a>1</a>")),
    ],
)
def test_behaviour_points_layout_fails_closed(first: str) -> None:
    with pytest.raises(ParseError):
        parse_grade_records(_with_behaviour(first))


def test_starting_points_outside_the_behaviour_row_fail() -> None:
    body = grades_html(first=behaviour_points(boxes=behaviour_box()))
    with pytest.raises(ParseError):
        parse_grade_records(body.encode())
    body = grades_html(first=behaviour_points())
    with pytest.raises(ParseError):
        parse_grade_records(body.encode())


def test_point_table_beside_the_ordinary_table_adds_percentage_scores() -> None:
    # Why: point-grade schools add an "Oceny punktowe" table with grade columns.
    rows = point_row(second=point_box("100", "7003", "2027-02-01")) + point_row(
        point_box("100", "7004"), subject="Fixture Language", node="72"
    )
    records = parse_grade_records(grades_html(extra=point_table(rows)).encode())
    symbol, first, low, later, same_subject = records.numeric
    assert symbol.point_grade_id is None
    assert [(g.subject, g.raw, g.semester) for g in (first, low, later)] == [
        ("Fixture Science", "90", 1),
        ("Fixture Science", "44", 1),
        ("Fixture Science", "100", 2),
    ]
    assert [g.point_grade_id for g in (first, low, later)] == ["7001", "7002", "7003"]
    assert first.category == "Fixture essay (0-100)"
    assert first.day == date(2026, 10, 5)
    assert first.counts_toward_average is None
    assert ("Licz do wyniku", "TAK") in first.metadata
    assert (same_subject.subject, same_subject.raw) == ("Fixture Language", "100")
    # Why: "Wyn." results are on the score scale, not ordinary averages.
    assert [(a.subject, a.semester, a.value.raw) for a in records.averages] == [
        ("Fixture Language", 1, "4,25"),
        ("Fixture Language", 2, ""),
        ("Fixture Language", 0, "-"),
    ]
    assert [(a.subject, a.semester, a.value.raw) for a in records.point_results] == [
        ("Fixture Science", 1, "67"),
        ("Fixture Science", 2, "-"),
        ("Fixture Science", 0, "-"),
        ("Fixture Language", 1, "67"),
        ("Fixture Language", 2, "-"),
        ("Fixture Language", 0, "-"),
    ]


def test_point_grade_date_with_another_days_weekday_label_fails() -> None:
    # Why: 2026-10-05 is a Monday; the tooltip label names Tuesday.
    rows = point_row(point_box(day="2026-10-05 (wt.)"))
    with pytest.raises(ParseError):
        parse_grade_records(grades_html(extra=point_table(rows)).encode())


@pytest.mark.parametrize("label", ["Wyn.I", "Wyn. I"])
def test_point_table_alone_is_a_complete_grade_page(label: str) -> None:
    table = point_table(annual=False).replace("Wyn.I", label)
    records = parse_grade_records(f"<html><body>{table}</body></html>".encode())
    assert [g.raw for g in records.numeric] == ["90", "44"]
    assert records.averages == ()
    assert records.point_results[0].value.raw == "67"


def test_observed_point_page_reads_scores_results_and_formative_mirror() -> None:
    # Why: a formative entry among point entries and a wide empty footer.
    records = parse_grade_records(observed_point_page().encode())
    first, low, mirror = records.numeric
    assert [(g.raw, g.point_grade_id) for g in (first, low)] == [
        ("90", "7001"),
        ("44", "7002"),
    ]
    assert (mirror.raw, mirror.point_grade_id, mirror.formative_id) == (
        "T",
        None,
        "951",
    )
    (assessment,) = records.formative
    assert (assessment.detail_id, assessment.text) == ("951", "+ Fixture text")
    assert [(a.subject, a.semester, a.value.raw) for a in records.point_results] == [
        ("Fixture Science", 1, "67"),
        ("Fixture Science", 2, "-"),
        ("Fixture Science", 0, "67.00"),
        ("Fixture Workshop", 1, "-"),
        ("Fixture Workshop", 2, "-"),
        ("Fixture Workshop", 0, "0.00"),
        ("Zachowanie", 1, None),
        ("Zachowanie", 2, None),
        ("Zachowanie", 0, None),
    ]
    # Why: the midterm title breaks its own label yet names the period column.
    box = grade_box("5", extra="")
    (period,) = [
        g
        for g in parse_grade_records(observed_point_page(box).encode()).numeric
        if g.kind == GradeKind.PERIOD
    ]
    assert (period.raw, period.semester) == ("5", 1)


def test_a_period_grade_shown_by_both_tables_is_one_record() -> None:
    box = grade_box("5", extra="")
    ordinary = grades_html().replace(
        "<td>4,25</td><td>-</td>", f"<td>4,25</td><td>{box}</td>"
    )
    row = point_row(subject="Fixture Language").replace(
        '<td class="center"> - </td>', f"<td>{box}</td>", 1
    )
    records = parse_grade_records(
        ordinary.replace("</body>", point_table(row) + "</body>").encode()
    )
    assert [g.raw for g in records.numeric if g.kind == GradeKind.PERIOD] == ["5"]


@pytest.mark.parametrize(
    "extra",
    [
        point_table() + point_table(point_row(subject="Fixture Other", node="73")),
        point_table(point_row() + point_row(node="73")),
        point_table().replace('<td class="center">67</td>', ""),
        point_table().replace("<td>Wyn.I</td>", "<td>Oceny bieżące</td>"),
        point_table().replace(
            "/przegladaj_oceny_punktowe/szczegoly/7001", "fixture-link"
        ),
    ],
    ids=[
        "two-point-tables",
        "duplicate-subject",
        "short-row",
        "third-current",
        "entry-without-point-link",
    ],
)
def test_ambiguous_point_table_fails_closed(extra: str) -> None:
    with pytest.raises(ParseError):
        parse_grade_records(grades_html(extra=extra).encode())


def test_numeric_symbols_descriptive_entries_and_school_averages_are_lossless() -> None:
    body = grades_html(
        first=grade_box("np", extra=""),
        second=grade_box("making progress", "2027-01-12", descriptive=True),
    )
    records = parse_grade_records(body.encode())
    (numeric,) = records.numeric
    assert numeric.raw == "np"
    assert numeric.counts_toward_average is None
    assert numeric.weight is None
    assert numeric.semester == 1
    assert numeric.teacher == "Fixture Teacher"
    assert numeric.category == "Fixture quiz"
    assert numeric.href == "fixture-link"
    (descriptive,) = records.descriptive
    assert descriptive.raw == "making progress"
    assert descriptive.semester == 2
    assert descriptive.day == date(2027, 1, 12)
    assert descriptive.comment == "Synthetic: note"
    assert [(a.semester, a.value.raw) for a in records.averages] == [
        (1, "4,25"),
        (2, ""),
        (0, "-"),
    ]
    assert all(a.value.availability == Availability.AVAILABLE for a in records.averages)
    for item in (records, numeric, descriptive, *records.averages):
        assert "Fixture" not in repr(item)
        assert "progress" not in repr(item)
        assert "2027" not in repr(item)


def test_optional_average_column_is_unavailable_not_zero() -> None:
    body = grades_html().replace('<th title="Średnia roczna">Average</th>', "")
    body = body.replace("<td>-</td><td>-</td></tr></tbody>", "<td>-</td></tr></tbody>")
    records = parse_grade_records(body.encode())
    annual = next(a for a in records.averages if a.semester == 0)
    assert annual.value.raw is None
    assert annual.value.availability == Availability.UNAVAILABLE


def test_inline_revised_grades_are_preserved_without_expanded_detail_duplicates() -> (
    None
):
    inline = "<span>" + grade_box("3") + grade_box("5") + "</span>"
    body = grades_html(first=inline).replace(
        "</tbody>",
        '<tr><td colspan="10"><table><tr><td>'
        + grade_box("5")
        + "</td></tr></table></td></tr></tbody>",
    )
    records = parse_grade_records(body.encode())
    assert [g.raw for g in records.numeric] == ["3", "5"]


@pytest.mark.parametrize("empty_marker", ["", "Brak ocen"])
def test_valid_subject_table_without_grade_entries_is_empty_not_wrong_page(
    empty_marker: str,
) -> None:
    records = parse_grade_records(grades_html(first=empty_marker).encode())
    assert records.numeric == ()
    assert records.descriptive == ()
    assert len(records.averages) == 3
    with pytest.raises(ParseError):
        parse_grade_records(b"<html>No grade contract</html>")


def test_html_comments_are_not_grade_markers() -> None:
    body = grades_html(first=grade_box("4<!-- invisible -->+")).replace(
        "<body>", "<body><!-- Original display comment -->"
    )
    records = parse_grade_records(body.encode())
    assert records.numeric[0].raw == "4+"


@pytest.mark.parametrize("count", [GRADE_MAX_RECORDS, GRADE_MAX_RECORDS + 1])
def test_grade_record_bound_is_not_partial_success(count: int) -> None:
    body = grades_html(first=grade_box(extra="") * count).encode()
    if count == GRADE_MAX_RECORDS:
        assert len(parse_grade_records(body).numeric) == count
    else:
        with pytest.raises(LimitError):
            parse_grade_records(body)


def test_unrecognized_current_grade_markup_does_not_mean_empty_success() -> None:
    with pytest.raises(ParseError):
        parse_grade_records(grades_html(first="<span>4+</span>").encode())


@pytest.mark.parametrize(
    "extra",
    [
        "Data: 2026-09-30",
        "Licz do średniej: unknown",
        "Waga: -1",
        "Waga: 1.5",
        "Waga: 10000",
        "Malformed field",
        "Waga: 2\nMalformed field",
    ],
)
def test_malformed_metadata_fails_the_whole_collection(extra: str) -> None:
    with pytest.raises(ParseError) as caught:
        parse_grade_records(grades_html(first=grade_box(extra=extra)).encode())
    assert caught.value.__context__ is None
    assert "Fixture" not in str(caught.value)


def test_a_multi_line_comment_continues_on_unlabelled_lines() -> None:
    # Why: live comments hold line breaks, blank and unlabelled short lines.
    extra = "Waga: 2<br>Komentarz: first part<br><br>\n\nsecond part\n<br>"
    (grade,) = parse_grade_records(
        grades_html(first=grade_box(extra=extra)).encode()
    ).numeric
    assert grade.comment == "first part\nsecond part"
    assert grade.weight == 2


def test_a_comment_line_holding_a_colon_stays_comment_text() -> None:
    # Why: librus-mcp#136, teacher comments may hold `Word: text` lines.
    extra = (
        "Komentarz: first part<br>Fixture aspect: what went well<br>last part"
        "<br>Fixture note: closing<br>Waga: 2"
    )
    (grade,) = parse_grade_records(
        grades_html(first=grade_box(extra=extra)).encode()
    ).numeric
    assert grade.comment == (
        "first part\nFixture aspect: what went well\nlast part\nFixture note: closing"
    )
    assert grade.weight == 2
    assert [key for key, _ in grade.metadata] == [
        "Data",
        "Kategoria",
        "Nauczyciel",
        "Komentarz",
        "Waga",
    ]


@pytest.mark.parametrize("counts", ["tak", "nie", "TAK"])
def test_count_and_weight_are_taken_only_from_explicit_metadata(counts: str) -> None:
    records = parse_grade_records(
        grades_html(
            first=grade_box(
                extra=f"Licz do średniej: {counts}<br/>Waga: 0<br/>Extra: Preserved",
            )
        ).encode()
    )
    (grade,) = records.numeric
    assert grade.counts_toward_average == (counts.casefold() == "tak")
    assert grade.weight == 0
    assert dict(grade.metadata)["Extra"] == "Preserved"


def test_metadata_length_bound_is_enforced_without_value_disclosure() -> None:
    with pytest.raises(LimitError):
        parse_grade_records(
            grades_html(
                first=grade_box(
                    extra="Comment: " + "x" * GRADE_MAX_METADATA_LENGTH,
                )
            ).encode()
        )


@pytest.mark.parametrize(
    "outside,expected",
    [
        (
            "<table><tr><td>" + grade_box() + "</td></tr></table>",
            UnsupportedCapabilityError,
        ),
        (
            "<table><tr><th><strong>Fixture semester report</strong> "
            "opublikowano: Fixture publication metadata</th></tr></table>",
            ParseError,
        ),
    ],
)
def test_unsupported_extra_grade_layouts_do_not_return_partial_success(
    outside: str,
    expected: type[Exception],
) -> None:
    with pytest.raises(expected):
        parse_grade_records(
            grades_html().replace("</body>", outside + "</body>").encode()
        )


def test_public_grade_read_and_windows_share_one_account_scoped_collection() -> None:
    async def scenario() -> None:
        fixture = GradeRecordsFixture()
        fixture.grade_body = grades_html(
            first=grade_box(day="2026-09-29") + grade_box(day="2026-09-30"),
            second=grade_box("good progress", "2026-10-01", descriptive=True),
        )
        async with serve(fixture.app()) as origin:
            fixture.origin = origin
            async with fixture.service() as service:
                client = service.account("student")
                result = await client.grades()
                window = await client.grades_window(
                    date(2026, 9, 30), date(2026, 10, 1), max_age_seconds=60
                )
                assert [g.day for g in window.numeric] == [date(2026, 9, 30)]
                assert [g.day for g in window.descriptive] == [date(2026, 10, 1)]
                assert window.observation is result.observation
                assert result.observation.source == "grades"
                assert result.identity.owner.id == "student"
                assert await client.grades(max_age_seconds=60) is result
                assert len(fixture.view_posts) == 1
                assert len(fixture.calls) == service.snapshot().requests_dispatched == 6
                assert await client.grades() is not result
                assert len(fixture.view_posts) == 2
                last = await client.grades_window(
                    end=date(2026, 9, 29), view=GradeView.LAST_LOGIN
                )
                assert last.view is GradeView.LAST_LOGIN and last.start is None
                assert [g.day for g in last.numeric] == [date(2026, 9, 29)]
                assert last.descriptive == ()
                assert fixture.view_posts[-1][1] == {"zmiany_logowanie": "1"}
                unfiltered = await client.grades_window(
                    view=GradeView.LAST_LOGIN, max_age_seconds=60
                )
                assert len(unfiltered.numeric) == 2
                assert len(unfiltered.descriptive) == 1
                assert unfiltered.observation == last.observation
                assert len(fixture.view_posts) == 3
                # Why: the MCP accepts a 370-day range, which must also stay cache-only.
                wide = await client.grades_window(
                    date(2026, 1, 1), date(2027, 1, 6), max_age_seconds=60
                )
                assert len(wide.numeric) == 2 and len(wide.descriptive) == 1
                assert len(fixture.view_posts) == 3

    asyncio.run(scenario())


def test_a_window_keeps_behaviour_points_with_an_entry_inside_it() -> None:
    later = BEHAVIOUR_TOOLTIP.replace("2026-09-21", "2026-10-05")
    boxes = behaviour_box("+5", "11") + behaviour_box("-3", "12", tooltip=later)
    total = '<span class="tooltip" title="Fixture points history"> 80 </span>'

    async def scenario() -> None:
        fixture = GradeRecordsFixture()
        fixture.grade_body = grades_html(
            rows=behaviour_row(behaviour_points("50", boxes), total)
        )
        async with serve(fixture.app()) as origin:
            fixture.origin = origin
            async with fixture.service() as service:
                client = service.account("student")
                result = await client.grades()
                whole = await client.grades_window(max_age_seconds=60)
                late = await client.grades_window(
                    date(2026, 10, 1), date(2026, 10, 31), max_age_seconds=60
                )
                none = await client.grades_window(
                    date(2026, 11, 1), date(2026, 11, 30), max_age_seconds=60
                )
        assert [(p.semester, p.tally) for p in result.records.behaviour_points] == [
            (1, 50),
            (2, 80),
        ]
        # Why: the undated tally stays outside every window, like averages.
        assert whole.behaviour_points == result.records.behaviour_points[:1]
        (item,) = late.behaviour_points
        assert (item.semester, item.tally) == (1, 50)
        assert [(e.points, e.detail_id) for e in item.entries] == [(-3, "12")]
        assert none.behaviour_points == ()

    asyncio.run(scenario())


def test_a_logged_out_grade_page_is_posted_again_in_a_fresh_session() -> None:
    # Why: a view POST answered logged out was not applied to the account.
    async def scenario() -> None:
        fixture = GradeRecordsFixture()
        async with serve(fixture.app()) as origin:
            fixture.origin = origin
            async with fixture.service() as service:
                await service.account("student").grades()
                fixture.logged_out["student"] = 1
                grades = await service.account("student").grades()
        assert grades.records.numeric
        assert len(fixture.view_posts) == 3 and fixture.logins == {"student": 2}

    asyncio.run(scenario())


def _formative_mirror(lines: str, href: str = FORMATIVE_LINK.format(961)) -> str:
    title = escape(
        f"Ocena: +<br/>{lines}Kategoria: Fixture task<br/>Data: 2026-11-07"
        "<br/>Nauczyciel: Fixture Teacher<br/>Dodał: Fixture Teacher<br/>",
        quote=True,
    )
    return f'<span class="grade-box"><a href="{href}" title="{title}">T</a></span>'


# Why: live assessment text spans blank-separated lines, one with a colon.
MULTILINE_ASSESSMENT = (
    "<br/>Fixture line one<br/><br/>Fixture line two<br/><br/>Fixture line three"
    "<br/><br/>Fixture aspect: what went well<br/><br/>Short<br/><br/>Fixture line six"
    "<br/><br/><br/><br/>Fixture closing line<br/>"
)


def test_a_formative_grid_entry_keeps_its_multiline_assessment_text() -> None:
    (grade,) = parse_grade_records(
        grades_html(first=_formative_mirror(MULTILINE_ASSESSMENT)).encode()
    ).numeric
    assert grade.formative_id == "961"
    assert grade.raw == "T" and grade.day == date(2026, 11, 7)
    assert grade.category == "Fixture task"
    assert grade.metadata == (
        ("Ocena", "+\nFixture line one\nFixture line two\nFixture line three"),
        (
            "Fixture aspect",
            "what went well\nShort\nFixture line six\nFixture closing line",
        ),
        ("Kategoria", "Fixture task"),
        ("Data", "2026-11-07"),
        ("Nauczyciel", "Fixture Teacher"),
        ("Dodał", "Fixture Teacher"),
    )


def test_known_labels_inside_formative_assessment_text_stay_text() -> None:
    lines = (
        "<br/>Fixture line one<br/>Komentarz: fixture remark<br/>Data: next week"
        "<br/>Waga: fixture<br/>Fixture last line<br/>"
    )
    (grade,) = parse_grade_records(
        grades_html(first=_formative_mirror(lines)).encode()
    ).numeric
    assert grade.comment is None and grade.weight is None
    assert grade.day == date(2026, 11, 7)
    assert dict(grade.metadata)["Ocena"] == (
        "+\nFixture line one\nKomentarz: fixture remark\nData: next week"
        "\nWaga: fixture\nFixture last line"
    )
    assert list(dict(grade.metadata))[1:] == [
        "Kategoria",
        "Data",
        "Nauczyciel",
        "Dodał",
    ]


@pytest.mark.parametrize(
    "first",
    [
        _formative_mirror(MULTILINE_ASSESSMENT, href="/przegladaj_oceny/szczegoly/971"),
        _formative_mirror("<br/>").replace(
            escape("Data: 2026-11-07<br/>"),
            escape("Data: 2026-11-07<br/>Fixture stray<br/>"),
        ),
    ],
    ids=["ordinary-entry", "after-known-label"],
)
def test_other_unlabelled_tooltip_lines_still_fail(first: str) -> None:
    with pytest.raises(ParseError):
        parse_grade_records(grades_html(first=first).encode())


def test_a_repeated_correction_line_keeps_both_values() -> None:
    # Why: the week view repeats a `Poprawa oceny` line; the first ends in ",".
    extra = (
        "Licz do średniej: tak<br/>Dodał: Fixture Teacher<br/><br/>"
        "Poprawa oceny: 1 (Fixture quiz),<br/>Poprawa oceny: 1 (Fixture quiz)"
    )
    (grade,) = parse_grade_records(
        grades_html(first=grade_box("4", extra=extra)).encode()
    ).numeric
    assert dict(grade.metadata)["Poprawa oceny"] == (
        "1 (Fixture quiz),\n1 (Fixture quiz)"
    )
    single = extra.replace(",<br/>Poprawa oceny: 1 (Fixture quiz)", "")
    (grade,) = parse_grade_records(
        grades_html(first=grade_box("4", extra=single)).encode()
    ).numeric
    assert dict(grade.metadata)["Poprawa oceny"] == "1 (Fixture quiz)"
    with pytest.raises(ParseError):
        parse_grade_records(
            grades_html(
                first=grade_box("4", extra="Dodał: Fixture A<br/>Dodał: Fixture B")
            ).encode()
        )
