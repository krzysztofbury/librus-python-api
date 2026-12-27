"""Attendance business contracts at parser and real loopback service boundaries."""

import asyncio
from datetime import date

import pytest

from librus_python_api import AttendanceView
from librus_python_api.attendance import parse_attendance
from librus_python_api.exceptions import (
    LimitError,
    ParseError,
    UnsupportedCapabilityError,
)
from tests.attendance_support import AttendanceFixture, attendance_box, attendance_html
from tests.http_support import serve


@pytest.mark.parametrize("reverse", [False, True])
def test_attendance_preserves_explicit_semesters_and_civil_metadata(
    reverse: bool,
) -> None:
    result = parse_attendance(
        attendance_html(
            second=attendance_box("sp", "2027-02-03 (śr.)"), reverse=reverse
        ).encode()
    )
    assert result.semesters == ((2, 1) if reverse else (1, 2))
    rows = sorted(result.items, key=lambda r: r.semester)
    assert [(r.symbol, r.semester, r.day) for r in rows] == [
        ("nb", 1, date(2026, 10, 1)),
        ("sp", 2, date(2027, 2, 3)),
    ]
    assert rows[0].period == 3
    assert rows[0].excursion is False
    assert rows[0].detail_id == "2468"
    assert rows[0].subject == "Fixture Biology"
    assert rows[0].attendance_type == "Fixture absence"
    assert "Fixture" not in repr(rows[0])


def test_one_displayed_second_semester_is_not_invented_as_first() -> None:
    body = attendance_html().replace("I okres", "II okres", 1)
    body = (
        body[: body.index('<tr class="line0"><td class="center bolded">II okres')]
        + "</tbody></table></body></html>"
    )
    result = parse_attendance(body.encode())
    assert result.semesters == (2,)
    assert result.items[0].semester == 2


def test_numeric_period_headings_with_full_width_cells_preserve_semesters() -> None:
    body = attendance_html(second=attendance_box(day="2027-02-03"), reverse=True)
    body = body.replace(
        'class="bolded center">I okres', 'class="bolded center" colspan="7">Okres 1'
    )
    body = body.replace(
        'class="center bolded">II okres', 'class="center bolded" colspan="7">Okres 2'
    )
    result = parse_attendance(body.encode())
    assert result.semesters == (2, 1)
    assert [row.semester for row in result.items] == [2, 1]


def test_empty_is_only_success_with_a_valid_semester_grid() -> None:
    result = parse_attendance(attendance_html(first="", second="-").encode())
    assert result.items == ()
    assert result.semesters == (1, 2)
    with pytest.raises(ParseError):
        parse_attendance(
            b'<table class="big center decorated"><tr><td></td></tr></table>'
        )


def test_missing_optional_metadata_stays_unknown_and_custom_types_are_raw() -> None:
    body = attendance_html(first=attendance_box(extra="")).replace(
        "Fixture absence", "Fixture custom type"
    )
    (row,) = parse_attendance(body.encode()).items
    assert row.attendance_type == "Fixture custom type"
    assert row.period is None
    assert row.excursion is None
    assert row.subject is None
    assert row.topic is None


E_EXCUSE = (
    "<span class='blue'>Usprawiedliwienie dodane za pomocą modułu "
    "<nobr>e-Usprawiedliwienia</nobr></span>"
)


def test_an_e_excuse_notice_is_kept_as_metadata() -> None:
    # Why: a module-excused absence adds this fixed line after Dodał.
    extra = "Lekcja: Fixture Biology<br>Dodał: Fixture Parent<br>" + E_EXCUSE
    (row,) = parse_attendance(
        attendance_html(first=attendance_box(extra=extra)).encode()
    ).items
    assert row.subject == "Fixture Biology"
    assert row.metadata[-2:] == (
        ("Dodał", "Fixture Parent"),
        ("Usprawiedliwienie", "dodane za pomocą modułu e-Usprawiedliwienia"),
    )


OTHER_NOTICE = E_EXCUSE.replace("e-Usprawiedliwienia", "fixture module")
NOTICE_TEXT = "Usprawiedliwienie dodane za pomocą modułu"


@pytest.mark.parametrize(
    ("extra", "topic", "kept"),
    [
        (
            "Temat zajęć: Fixture topic<br>second line\nthird: line<br>Dodał: Fixture",
            "Fixture topic\nsecond line\nthird: line",
            (("Dodał", "Fixture"),),
        ),
        (
            "Temat zajęć: Fixture topic<br>Dodał: Fixture<br>" + OTHER_NOTICE,
            "Fixture topic",
            (("Dodał", "Fixture"), ("", NOTICE_TEXT + " fixture module")),
        ),
        (
            "Temat zajęć: Fixture topic<br>Dodał: Fixture<br>one<br><b></b><br>: two",
            "Fixture topic",
            (("Dodał", "Fixture"), ("", "one"), ("", ": two")),
        ),
        (
            "Temat zajęć: Fixture topic<br>Temat zajęć: Two<br>after<br>Dodał: Fixture",
            "Fixture topic",
            (("Dodał", "Fixture"), ("Temat zajęć", "Two"), ("", "after")),
        ),
        (
            "Temat zajęć: Fixture topic<br>Rodzaj: Fixture excuse",
            "Fixture topic",
            (("Rodzaj", "Fixture excuse"),),
        ),
        (
            f"Temat zajęć: Fixture topic<br>{E_EXCUSE}<br>{E_EXCUSE}",
            "Fixture topic",
            (("Usprawiedliwienie", "dodane za pomocą modułu e-Usprawiedliwienia"),) * 2,
        ),
    ],
    ids=[
        "wrapped-topic",
        "other-notice",
        "two-unlabelled",
        "repeated-topic",
        "repeated-type",
        "notice-twice",
    ],
)
def test_an_unexpected_tooltip_line_is_kept_and_the_entry_still_reads(
    extra: str, topic: str, kept: tuple[tuple[str, str], ...]
) -> None:
    # Why: librus-mcp#222, one such line failed every attendance read of a login.
    first = attendance_box(extra=extra) + attendance_box("sp", "2026-10-02")
    row, other = parse_attendance(attendance_html(first=first).encode()).items
    assert (row.symbol, row.day, other.day) == (
        "nb",
        date(2026, 10, 1),
        date(2026, 10, 2),
    )
    assert (row.attendance_type, row.teacher) == ("Fixture absence", "Fixture Teacher")
    assert row.topic == topic
    assert row.metadata == (
        ("Data", "2026-10-01"),
        ("Rodzaj", "Fixture absence"),
        ("Nauczyciel", "Fixture Teacher"),
        ("Temat zajęć", topic),
        *kept,
    )


@pytest.mark.parametrize(
    "line", ["Data: 2026-10-01", "Godzina lekcyjna: 3", "Czy wycieczka: Nie"]
)
def test_a_repeated_date_period_or_excursion_flag_fails(line: str) -> None:
    extra = f"Godzina lekcyjna: 3<br>Czy wycieczka: Nie<br>{line}"
    with pytest.raises(ParseError):
        parse_attendance(attendance_html(first=attendance_box(extra=extra)).encode())


@pytest.mark.parametrize(
    ("last_line", "fails"),
    [
        ("Fixture line", False),
        (E_EXCUSE, False),
        ("Fixture line<br>one more", True),
        (E_EXCUSE + "<br>" + E_EXCUSE, True),
    ],
    ids=["line", "notice", "line-over", "notice-over"],
)
def test_kept_lines_count_against_the_metadata_field_bound(
    last_line: str, fails: bool
) -> None:
    extra = "<br>".join(["Fixture line"] * 28 + [last_line])
    body = attendance_html(first=attendance_box(extra=extra)).encode()
    if fails:
        with pytest.raises(LimitError):
            parse_attendance(body)
    else:
        assert len(parse_attendance(body).items[0].metadata) == 32


def test_the_rendered_value_bound_applies_to_each_line() -> None:
    line = "x" * 1024
    extra = f"Temat zajęć: {line}<br>{line}"
    (row,) = parse_attendance(
        attendance_html(first=attendance_box(extra=extra)).encode()
    ).items
    assert row.topic == f"{line}\n{line}"
    for longer in (f"{extra}x", f"{line}x", f"{line}x: label"):
        with pytest.raises(LimitError):
            parse_attendance(
                attendance_html(first=attendance_box(extra=longer)).encode()
            )


def test_bold_tooltip_blocks_and_colons_in_topics_are_preserved() -> None:
    from html import escape

    title = (
        "<b>Data: 2026-10-01</b><b>Rodzaj: Fixture custom type</b>"
        "<b>Temat zajęć: Topic: detail</b>"
    )
    first = '<a title="' + escape(title, quote=True) + '">nb</a>'
    row = parse_attendance(attendance_html(first=first).encode()).items[0]
    assert row.topic == "Topic: detail"
    assert row.detail_id is None


def test_unrecognized_dated_entries_outside_the_grid_are_not_omitted() -> None:
    body = attendance_html().replace(
        "</body>", "<div>" + attendance_box() + "</div></body>"
    )
    with pytest.raises(UnsupportedCapabilityError):
        parse_attendance(body.encode())


def test_nested_detail_tables_cannot_double_count_inline_attendance() -> None:
    body = attendance_html(
        first="<table><tr><td>" + attendance_box() + "</td></tr></table>"
    )
    with pytest.raises(UnsupportedCapabilityError):
        parse_attendance(body.encode())


def test_collection_limit_stops_without_partial_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("librus_python_api.attendance.ATTENDANCE_MAX_RECORDS", 1)
    with pytest.raises(LimitError):
        parse_attendance(attendance_html(second=attendance_box()).encode())


@pytest.mark.parametrize(
    "onclick",
    [
        "otworz_w_nowym_oknie('https://example.invalid/przegladaj_nb/szczegoly/2468','x')",
        "otworz_w_nowym_oknie('/przegladaj_nb/szczegoly/../2468','x')",
        "otworz_w_nowym_oknie('/przegladaj_nb/szczegoly/2468?token=fixture','x')",
        "alert('fixture')",
        "otworz_w_nowym_oknie('/przegladaj_nb/szczegoly/2468', evil())",
        "otworz_w_nowym_oknie('/przegladaj_nb/szczegoly/24\t68', 'x')",
        "",
    ],
)
def test_unknown_or_foreign_script_links_are_never_transport_references(
    onclick: str,
) -> None:
    row = parse_attendance(
        attendance_html(first=attendance_box(onclick=onclick)).encode()
    ).items[0]
    assert row.detail_id is None


def test_plain_tooltip_values_obey_the_rendered_value_bound() -> None:
    body = attendance_html(first=attendance_box(extra="Temat zajęć: " + "x" * 1025))
    with pytest.raises(LimitError):
        parse_attendance(body.encode())


@pytest.mark.parametrize(
    "change",
    [
        "invalid_date",
        "invalid_period",
        "invalid_boolean",
        "duplicate_key",
        "unknown_section",
        "duplicate_section",
        "missing_title",
        "nonempty_unknown_cell",
        "duplicate_table",
    ],
)
def test_malformed_attendance_never_returns_partial_success(change: str) -> None:
    body = attendance_html()
    replacements = {
        "invalid_date": ("2026-10-01", "2026-02-30"),
        "invalid_period": ("Godzina lekcyjna: 3", "Godzina lekcyjna: 3.5"),
        "invalid_boolean": ("Czy wycieczka: Nie", "Czy wycieczka: Maybe"),
        "duplicate_key": ("Rodzaj: Fixture absence", "Data: 2026-10-01"),
        "unknown_section": ("I okres", "Fixture unknown period"),
        "duplicate_section": ("II okres", "I okres"),
        "missing_title": ("title=", "fixture-title="),
        "nonempty_unknown_cell": (
            '<td class="center"></td>',
            '<td class="center">unparsed absence</td>',
        ),
    }
    if change == "duplicate_table":
        body = body.replace(
            "</body>",
            attendance_html().split("<body>")[1].split("</body>")[0] + "</body>",
        )
    else:
        body = body.replace(*replacements[change])
    with pytest.raises(ParseError):
        parse_attendance(body.encode())


def test_attendance_views_cache_and_windows_use_one_all_collection() -> None:
    async def scenario() -> None:
        fixture = AttendanceFixture()
        async with serve(fixture.app()) as origin:
            fixture.origin = origin
            async with fixture.service() as service:
                client = service.account("student")
                all_rows, week, last = await asyncio.gather(
                    client.attendance(),
                    client.attendance(view=AttendanceView.WEEK),
                    client.attendance(view=AttendanceView.LAST_LOGIN),
                )
                assert [r.view for r in (all_rows, week, last)] == list(AttendanceView)
                assert [r.items[0].day for r in (all_rows, week, last)] == [
                    date(2026, 10, 1),
                    date(2026, 10, 2),
                    date(2026, 10, 3),
                ]
                assert len(fixture.view_posts) == 3
                for result in (all_rows, week, last):
                    assert (
                        await client.attendance(view=result.view, max_age_seconds=60)
                        is result
                    )
                window = await client.attendance_window(
                    date(2026, 10, 1), date(2026, 10, 1), max_age_seconds=60
                )
                assert window.items == (all_rows.items[0],)
                assert len(all_rows.items) == 2
                assert window.observation == all_rows.observation
                empty = await client.attendance_window(
                    date(2026, 10, 4), date(2026, 10, 4), max_age_seconds=60
                )
                assert empty.items == ()
                selected = await client.attendance_window(
                    start=date(2026, 10, 2),
                    view=AttendanceView.WEEK,
                    max_age_seconds=60,
                )
                assert selected.view is AttendanceView.WEEK and selected.end is None
                assert selected.items == week.items
                assert selected.observation == week.observation
                before = await client.attendance_window(
                    end=date(2026, 10, 2),
                    view=AttendanceView.LAST_LOGIN,
                    max_age_seconds=60,
                )
                assert before.items == () and before.start is None
                unfiltered = await client.attendance_window(
                    view=AttendanceView.LAST_LOGIN, max_age_seconds=60
                )
                assert unfiltered.items == last.items
                assert len(fixture.view_posts) == 3
                assert len(fixture.logins) == 1

    asyncio.run(scenario())
