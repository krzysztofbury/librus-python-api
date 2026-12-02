"""A grade's own detail page: full fields on demand, never from `grades()`."""

import asyncio
from dataclasses import replace

import pytest

from librus_python_api import GradeDetail
from librus_python_api.config import (
    GRADE_DETAIL_MAX_FIELDS,
    GRADE_DETAIL_MAX_VALUE_LENGTH,
)
from librus_python_api.exceptions import LimitError, ParseError
from librus_python_api.grade_detail import parse_grade_detail
from librus_python_api.grade_records import parse_grade_records
from tests.grade_records_support import (
    GRADE_DETAIL_FIELDS,
    detail_rows,
    grade_box,
    grade_detail_html,
    grades_html,
)
from tests.http_support import serve
from tests.reads_support import ReadsFixture

FULL_TEXT = (
    "Fixture comment opening words that go on\n"
    "past the tooltip on a second line\nand a third."
)


def test_fields_keep_page_order_line_breaks_and_an_image_only_value() -> None:
    assert parse_grade_detail(grade_detail_html().encode()) == (
        ("Ocena", "5"),
        ("Kategoria", "Fixture test"),
        ("Data", "2026-11-20 (pt.)"),
        ("Nauczyciel", "Fixture Teacher"),
        ("Przedmiot", "Fixture Language"),
        ("Licz do średniej", ""),
        ("Dodał", "Fixture Teacher"),
        ("Komentarz", FULL_TEXT),
    )


def test_heading_and_footer_rows_are_not_fields() -> None:
    body = grade_detail_html().replace(
        "<tbody>",
        '<thead><tr><td colspan="2">Fixture heading</td></tr></thead><tbody>',
    )
    body = body.replace(
        "</tbody></table></div>",
        '</tbody><tfoot><tr><td colspan="2">Fixture</td></tr></tfoot></table></div>',
    )
    assert len(parse_grade_detail(body.encode())) == len(GRADE_DETAIL_FIELDS)


def rows_with(*changes: tuple[int, tuple[str, str] | None]) -> str:
    fields: list[tuple[str, str] | None] = list(GRADE_DETAIL_FIELDS)
    for index, field in changes:
        fields[index] = field
    return detail_rows(tuple(f for f in fields if f is not None))


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(grade_detail_html(rows_with((0, None))), id="no_ocena"),
        pytest.param(
            grade_detail_html(rows_with((1, ("Ocena:", "4")))), id="duplicate_label"
        ),
        pytest.param(grade_detail_html(rows_with((1, ("", "4")))), id="empty_label"),
        pytest.param(grade_detail_html(tables=0), id="no_table"),
        pytest.param(grade_detail_html(tables=2), id="two_tables"),
        pytest.param(
            grade_detail_html().replace("decorated medium center", "decorated medium"),
            id="other_table_classes",
        ),
        pytest.param(
            grade_detail_html(
                detail_rows() + "<tr><th>Waga</th><td>2</td><td></td></tr>"
            ),
            id="extra_cell",
        ),
        pytest.param(
            grade_detail_html(detail_rows() + '<tr><th colspan="2">Fixture</th></tr>'),
            id="one_wide_cell",
        ),
        pytest.param(
            grade_detail_html(
                detail_rows() + '<tr><th>Waga</th><td rowspan="2">2</td></tr>'
            ),
            id="rowspan",
        ),
    ],
)
def test_an_ambiguous_or_partial_page_fails_the_read(body: str) -> None:
    with pytest.raises(ParseError):
        parse_grade_detail(body.encode())


def test_any_other_unique_label_is_kept() -> None:
    rows = detail_rows((*GRADE_DETAIL_FIELDS, ("Waga", "2")))
    assert parse_grade_detail(grade_detail_html(rows).encode())[-1] == ("Waga", "2")


def numbered_rows(count: int) -> str:
    return detail_rows(
        (("Ocena", "5"), *((f"Fixture {n}", "x") for n in range(count - 1)))
    )


def test_field_count_is_bounded() -> None:
    at_bound = grade_detail_html(numbered_rows(GRADE_DETAIL_MAX_FIELDS))
    assert len(parse_grade_detail(at_bound.encode())) == GRADE_DETAIL_MAX_FIELDS
    with pytest.raises(LimitError):
        parse_grade_detail(
            grade_detail_html(numbered_rows(GRADE_DETAIL_MAX_FIELDS + 1)).encode()
        )


def test_a_long_comment_is_whole_up_to_its_bound() -> None:
    def page(length: int) -> bytes:
        return grade_detail_html(rows_with((7, ("Komentarz", "x" * length)))).encode()

    fields = dict(parse_grade_detail(page(GRADE_DETAIL_MAX_VALUE_LENGTH)))
    assert len(fields["Komentarz"]) == GRADE_DETAIL_MAX_VALUE_LENGTH
    with pytest.raises(LimitError):
        parse_grade_detail(page(GRADE_DETAIL_MAX_VALUE_LENGTH + 1))


@pytest.mark.parametrize(
    "comment,expected",
    [
        pytest.param(("Komentarz", "<br>".join(FULL_TEXT.split("\n"))), FULL_TEXT),
        pytest.param(("Komentarz", ""), None, id="empty"),
        pytest.param(None, None, id="absent"),
    ],
)
def test_grade_detail_reads_the_full_comment_by_grade_id(
    comment: tuple[str, str] | None, expected: str | None
) -> None:
    async def main() -> GradeDetail:
        fixture = ReadsFixture()
        body = grade_detail_html(rows_with((7, comment)))
        fixture.bodies["grade_detail"] = (body.encode(), "text/html")
        async with serve(fixture.app()) as origin:
            fixture.origin = origin
            async with fixture.service() as service:
                detail = await service.account("student").grade_detail("1357")
                assert fixture.count("grade_detail") == 1
                return detail

    detail = asyncio.run(main())
    assert detail.grade_id == "1357"
    assert detail.comment == expected
    assert "Fixture" not in repr(detail)


ELLIPSIS = "\u2026"


@pytest.mark.parametrize(
    "comment,shortened",
    [
        ("Fixture opening words" + ELLIPSIS, True),
        ("Fixture opening words...", True),
        ("Fixture opening words" + ELLIPSIS + "  ", True),
        ("Fixture opening words", False),
        ("Fixture " + ELLIPSIS + " words", False),
        ("Fixture opening words..", False),
        (None, False),
    ],
)
def test_comment_truncated_flags_a_tooltip_comment_ending_in_an_ellipsis(
    comment: str | None, shortened: bool
) -> None:
    page = grades_html(grade_box(), grade_box(descriptive=True, raw="Fixture text"))
    records = parse_grade_records(page.encode())
    (numeric,), (descriptive,) = records.numeric, records.descriptive
    for grade in (numeric, descriptive):
        assert replace(grade, comment=comment).comment_truncated is shortened


def test_a_shortened_tooltip_comment_is_flagged_as_parsed_from_the_list() -> None:
    box = grade_box(extra="Komentarz: Fixture opening words" + ELLIPSIS)
    (grade,) = parse_grade_records(grades_html(box).encode()).numeric
    assert grade.comment_truncated


def test_a_td_label_row_such_as_a_correction_is_a_field() -> None:
    # Why: #40 recorded a correction row on this page as TD/TD, not TH/TD.
    fields = parse_grade_detail(
        grade_detail_html(
            detail_rows() + "<tr><td>Poprawa</td><td>4</td></tr>"
        ).encode()
    )
    assert fields[-1] == ("Poprawa", "4")
