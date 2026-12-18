"""A behaviour row whose period cell also covers that period's predicted column."""

import pytest

from librus_python_api.exceptions import ParseError
from librus_python_api.grade_parsers import parse_final_grades
from librus_python_api.grade_records import parse_grade_records
from librus_python_api.models import GradeKind
from tests.grade_records_support import (
    behaviour_box,
    behaviour_grade_box,
    behaviour_points,
    grade_box,
)

PREDICTED = '<th title="Przewidywana ocena śródroczna">(P)</th>'


def _page(rows: str, *, predicted: int | None = 1) -> bytes:
    """A grade table with a midterm column per period and no predicted annual.

    `predicted` is the period whose average the predicted column follows.
    """
    first = PREDICTED if predicted == 1 else ""
    second = PREDICTED if predicted == 2 else ""
    return (
        '<!doctype html><html><body><table class="stretch decorated"><thead><tr>'
        '<th>Oceny bieżące</th><th title="Średnia ocen<br/>Fixture period">Average</th>'
        f'{first}<th title="Ocena śródroczna z pierwszego okresu">Midterm</th>'
        '<th>Oceny bieżące</th><th title="Średnia ocen z drugiego okresu">Average</th>'
        f'{second}<th title="Ocena śródroczna z drugiego okresu">Midterm</th>'
        '<th title="Średnia roczna">Average</th><th title="Ocena roczna">Annual</th>'
        f"</tr></thead><tbody>{rows}</tbody></table></body></html>"
    ).encode()


def _subject_row(predicted: int | None = 1, span: int = 1) -> str:
    cell = f'<td colspan="{span}">{grade_box("5", extra="")}</td>' if predicted else ""
    first, second = (cell, "") if predicted == 1 else ("", cell)
    return (
        "<tr><td></td><td>Fixture Language</td>"
        f"<td>{grade_box()}</td><td>4,25</td>{first}<td>-</td><td></td>"
        f"<td>-</td>{second}<td>-</td><td>-</td><td>-</td></tr>"
    )


def _behaviour_row(*spans: int) -> str:
    """Cells with the given colspans after the two prefix cells."""
    values = [
        behaviour_points(boxes=behaviour_box()),
        "good",
        behaviour_points(boxes=behaviour_box("-2", "902")),
        "very good",
    ]
    cells = "".join(
        f'<td colspan="{span}">{value}</td>'
        for span, value in zip(spans, values, strict=False)
    )
    return (
        '<tr class="bolded line0"><td class="center micro screen-only"></td>'
        f"<td>Zachowanie</td>{cells}</tr>"
    )


@pytest.mark.parametrize(
    ("period", "spans"), [(1, (3, 1, 2, 3)), (2, (2, 1, 3, 3))], ids=["first", "second"]
)
def test_a_behaviour_cell_covering_the_predicted_column_reads_as_without_it(
    period: int, spans: tuple[int, ...]
) -> None:
    plain = _page(_subject_row(None) + _behaviour_row(2, 1, 2, 3), predicted=None)
    wide = _page(_subject_row(period) + _behaviour_row(*spans), predicted=period)
    expected = parse_grade_records(plain)
    records = parse_grade_records(wide)
    assert expected.behaviour_points
    assert records.behaviour_points == expected.behaviour_points
    assert records.averages == expected.averages
    assert records.descriptive == expected.descriptive
    predicted = [g for g in records.numeric if g.kind is GradeKind.PREDICTED_PERIOD]
    assert [(g.raw, g.semester) for g in predicted] == [("5", period)]
    assert [g for g in records.numeric if g not in predicted] == list(expected.numeric)
    final = {s.subject: s for s in parse_final_grades(wide)}["Zachowanie"]
    assert (final.midterm.raw, final.annual.raw) == ("good", "very good")


def test_a_behaviour_cell_covering_the_midterm_column_too_still_fails() -> None:
    page = _page(_subject_row() + _behaviour_row(4, 2, 3))
    with pytest.raises(ParseError):
        parse_grade_records(page)
    with pytest.raises(ParseError):
        parse_final_grades(page)


def test_an_ordinary_subject_cell_covering_the_predicted_column_still_fails() -> None:
    page = _page(_subject_row(span=2) + _behaviour_row(3, 1, 2, 3))
    with pytest.raises(ParseError):
        parse_grade_records(page)


def test_a_behaviour_predicted_grade_in_its_own_cell_is_still_read() -> None:
    points = behaviour_points(boxes=behaviour_box())
    row = (
        '<tr class="bolded line0"><td class="center micro screen-only"></td>'
        f'<td>Zachowanie</td><td colspan="2">{points}</td>'
        f"<td>{behaviour_grade_box()}</td><td>good</td>"
        f'<td colspan="2">{behaviour_points()}</td>'
        '<td colspan="3">very good</td></tr>'
    )
    records = parse_grade_records(_page(_subject_row() + row))
    predicted = GradeKind.PREDICTED_PERIOD
    assert [
        (g.raw, g.semester)
        for g in records.numeric
        if g.subject == "Zachowanie" and g.kind is predicted
    ] == [("wz", 1)]
