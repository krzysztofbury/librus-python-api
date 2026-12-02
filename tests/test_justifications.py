"""e-Justifications semantics and the account-group gate.

Shared read guarantees (coalescing, budgets, expiry by status, notices) are
owned by tests/test_account_reads.py; this module owns what is specific here.
"""

import asyncio
from datetime import date, datetime
from typing import Any

import pytest
from aiohttp import web

from librus_python_api import JustificationStatus
from librus_python_api.exceptions import (
    LimitError,
    ParseError,
    UnsupportedCapabilityError,
    ViewDisabledError,
)
from librus_python_api.justifications import parse_justifications
from tests.http_support import LOGGED_OUT_PAGE, SchoolFixture, serve
from tests.justifications_support import (
    EMPTY_ROW,
    HEADERS,
    entry,
    justifications_html,
)

LIST = "/eusprawiedliwienia"


def parse(html: str) -> Any:
    result = parse_justifications(html.encode())
    assert result is not None
    return result


def test_default_window_entries_are_typed() -> None:
    start, end, (ranged, one_day) = parse(justifications_html())
    assert (start, end) == (date(2026, 10, 13), date(2026, 11, 13))
    assert (ranged.start, ranged.end, ranged.lessons) == (
        date(2026, 10, 1),
        date(2026, 10, 3),
        (),
    )
    assert ranged.absence_count == 4
    assert ranged.status is JustificationStatus.JUSTIFIED
    assert ranged.decided_by == "A. Fixture"
    assert ranged.sent_at == datetime(2026, 10, 4, 8, 15, 30)
    assert ranged.teachers == (
        "Fixture Teacher One",
        "Fixture Teacher Two",
        "Fixture Teacher Three",
    )
    assert ranged.content == "Fixture reason for the absence."
    assert ranged.has_attachment is False
    assert (one_day.start, one_day.end, one_day.lessons) == (
        date(2026, 10, 7),
        date(2026, 10, 7),
        (2, 3),
    )
    assert one_day.status is JustificationStatus.SENT and one_day.decided_by is None
    assert repr(ranged) == (
        "Justification(status=<JustificationStatus.JUSTIFIED: 'justified'>, "
        "has_attachment=False)"
    )


@pytest.mark.parametrize(
    "word,status",
    [
        ("wysłane", JustificationStatus.SENT),
        ("usprawiedliwione", JustificationStatus.JUSTIFIED),
        ("odrzucone (B. Fixture)", JustificationStatus.REJECTED),
    ],
)
def test_every_status_option_maps_to_a_member(
    word: str, status: JustificationStatus
) -> None:
    (item,) = parse(justifications_html(entry(status=word)))[2]
    assert item.status is status


@pytest.mark.parametrize(
    "period,lessons",
    [("2026-10-07, lekcja: 4", (4,)), ("2026-10-07, lekcje: 0, 1, 2", (0, 1, 2))],
)
def test_one_day_lesson_lists(period: str, lessons: tuple[int, ...]) -> None:
    (item,) = parse(justifications_html(entry(period=period)))[2]
    assert item.lessons == lessons and item.start == item.end


def test_a_bare_date_is_one_day_without_lessons() -> None:
    # Why: both parent logins showed this shape on 2026-12-01 and failed with PARSE.
    (item,) = parse(justifications_html(entry(period="2026-10-07")))[2]
    assert (item.start, item.end, item.lessons) == (
        date(2026, 10, 7),
        date(2026, 10, 7),
        (),
    )


def test_explicit_empty_row_and_no_rows_are_empty_results() -> None:
    assert parse(justifications_html(EMPTY_ROW))[2] == ()
    assert parse(justifications_html(""))[2] == ()


def test_filled_attachment_cell_is_only_flagged() -> None:
    (item,) = parse(justifications_html(entry(attachment='<a href="#">x</a>')))[2]
    assert item.has_attachment is True


@pytest.mark.parametrize(
    "html",
    [
        justifications_html(entry(status="zaakceptowane")),
        justifications_html(entry(status="usprawiedliwione ()")),
        justifications_html(headers=(*HEADERS[:-1], "Stan")),
        justifications_html(headers=HEADERS[:-1]),
        justifications_html(entry().replace("<td></td>", "", 1)),
        justifications_html(entry(period="2026-10-07, lekcje:")),
        justifications_html(entry(period="od 2026-10-03 do 2026-10-01")),
        justifications_html(entry(period="od 2026-02-30 do 2026-03-01")),
        justifications_html(entry(period="2026-10-07, lekcje: 2, 2")),
        justifications_html(entry(count="cztery")),
        justifications_html(entry(sent="2026-10-04")),
        justifications_html(start="2026-11-14"),
        justifications_html(start=""),
        '<html><body><div id="graphic-menu"></div></body></html>',
        # A second list table: which one holds the entries is unknown.
        justifications_html().replace(
            "</body>", '<table class="decorated stretch center"></table></body>'
        ),
        justifications_html(entry().replace("<td></td>", '<td colspan="2"></td>', 1)),
        justifications_html(entry().replace("<td></td>", '<td rowspan="2"></td>', 1)),
        justifications_html().replace(
            '<td colspan="7"></td>', '<td colspan="7">Fixture footer</td>'
        ),
    ],
)
def test_unknown_layouts_fail_as_parse(html: str) -> None:
    with pytest.raises(ParseError):
        parse_justifications(html.encode())


def test_a_list_narrowed_to_one_status_is_refused() -> None:
    with pytest.raises(UnsupportedCapabilityError):
        parse_justifications(justifications_html(status_option="2").encode())


def test_entries_and_text_are_bounded() -> None:
    with pytest.raises(LimitError):
        parse_justifications(
            justifications_html(*(entry() for _ in range(513))).encode()
        )
    with pytest.raises(LimitError):
        parse_justifications(justifications_html(entry(content="x" * 8193)).encode())
    teachers = ", ".join(f"T{number}" for number in range(65))
    with pytest.raises(LimitError):
        parse_justifications(justifications_html(entry(teachers=teachers)).encode())
    # Each entry stays under its own limit; together they pass the total.
    rows = (entry(content="x" * 8000) for _ in range(33))
    with pytest.raises(LimitError):
        parse_justifications(justifications_html(*rows).encode())


def test_the_denied_page_fails_as_parse() -> None:
    with pytest.raises(ParseError):
        parse_justifications(LOGGED_OUT_PAGE.encode())


class JustificationsFixture(SchoolFixture):
    """Parent logins have `GroupId` 5; opening the list ends any other session."""

    def __init__(self) -> None:
        super().__init__()
        self.default_account_group = 5

    def app(self) -> web.Application:
        app = super().app()
        app.router.add_get(LIST, self.justifications)
        return app

    async def justifications(self, request: web.Request) -> web.Response:
        login = self.record(request)
        if self.account_groups.get(login, self.default_account_group) != 5:
            # Live on a student login: this page and the next are logged out.
            self.logged_out[login] = 1
            return web.Response(text=LOGGED_OUT_PAGE, content_type="text/html")
        if self.logged_out_page(login):
            return web.Response(text=LOGGED_OUT_PAGE, content_type="text/html")
        return web.Response(text=justifications_html(), content_type="text/html")

    def count(self, path: str) -> int:
        return sum(called == path for called, _ in self.calls)


def run(scenario: Any) -> None:
    async def main() -> None:
        fixture = JustificationsFixture()
        async with serve(fixture.app()) as origin:
            fixture.origin = origin
            async with fixture.service(("student", "parent", "login")) as service:
                await asyncio.wait_for(scenario(fixture, service), timeout=10)

    asyncio.run(main())


def test_a_parent_group_login_reads_the_list() -> None:
    async def scenario(fixture: JustificationsFixture, service: Any) -> None:
        result = await service.account("parent").justifications()
        assert len(result.items) == 2
        assert (fixture.count(LIST), fixture.logins) == (1, {"parent": 1})

    run(scenario)


@pytest.mark.parametrize("group", [8, 0, 6, "5", True, None])
@pytest.mark.parametrize("signed_in_first", [True, False])
def test_any_other_or_missing_group_is_refused_without_a_request(
    group: object, signed_in_first: bool
) -> None:
    async def scenario(fixture: JustificationsFixture, service: Any) -> None:
        client = service.account("student")
        fixture.account_groups["student"] = group
        if signed_in_first:
            await client.identity()
        for _ in range(2):
            with pytest.raises(UnsupportedCapabilityError):
                await client.justifications()
        # The session the list would have ended is still the first one.
        await client.student_information()
        assert fixture.count(LIST) == 0
        assert fixture.logins == {"student": 1}

    run(scenario)


def test_a_group_learned_by_a_new_sign_in_applies_to_that_session() -> None:
    async def scenario(fixture: JustificationsFixture, service: Any) -> None:
        client = service.account("login")
        fixture.account_groups["login"] = None
        with pytest.raises(UnsupportedCapabilityError):
            await client.justifications()
        # The session ends upstream; the next sign-in reports the parent group.
        fixture.account_groups["login"] = 5
        fixture.logged_out["login"] = 1
        await client.student_information()
        result = await client.justifications()
        assert len(result.items) == 2
        assert (fixture.count(LIST), fixture.logins) == (1, {"login": 2})

    run(scenario)


def test_a_dead_parent_session_signs_in_again_once() -> None:
    async def scenario(fixture: JustificationsFixture, service: Any) -> None:
        client = service.account("parent")
        await client.identity()
        fixture.logged_out["parent"] = 1
        result = await client.justifications()
        assert len(result.items) == 2
        assert (fixture.count(LIST), fixture.logins) == (2, {"parent": 2})

    run(scenario)


@pytest.mark.parametrize("signed_in_first", [True, False])
def test_a_parent_login_still_logged_out_after_sign_in_is_view_disabled(
    signed_in_first: bool,
) -> None:
    # librus-mcp#136: a parent login whose school has the module off gets the
    # logged-out page after a fresh sign-in too, and the request ends the
    # session, so the next read must sign in again.
    async def scenario(fixture: JustificationsFixture, service: Any) -> None:
        client = service.account("parent")
        if signed_in_first:
            await client.identity()
        # One logged-out page per request to the list.
        fixture.logged_out["parent"] = 2 if signed_in_first else 1
        with pytest.raises(ViewDisabledError):
            await client.justifications()
        lists, logins = (2, 2) if signed_in_first else (1, 1)
        assert (fixture.count(LIST), fixture.logins) == (lists, {"parent": logins})
        with pytest.raises(ViewDisabledError):
            await client.justifications()
        assert (fixture.count(LIST), fixture.logins) == (lists, {"parent": logins})
        await client.student_information()
        assert fixture.logins == {"parent": logins + 1}

    run(scenario)
