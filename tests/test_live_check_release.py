"""The release profile keeps the pre-publication check's reads and verdicts."""

import asyncio
from dataclasses import replace
from datetime import date
from functools import wraps
from typing import Any

import pytest
from aiohttp import web

from librus_python_api import (
    AccountClient,
    AccountCredentials,
    MessageFolder,
    ModernCorrespondentReference,
    ModernMessagesPage,
    RequestBudget,
)
from librus_python_api.exceptions import ErrorKind, LibrusError
from scripts.live_check.checks import Check, Context, Observed, check
from scripts.live_check.expectations import Expected, compare
from scripts.live_check.profiles import RELEASE, WEEKLY
from scripts.live_check.report import (
    Coverage,
    Report,
    SlotReport,
    Status,
    StepResult,
    render_json,
)
from scripts.live_check.runner import (
    Profile,
    release_problems,
    run_profile,
    run_slot,
)
from tests.live_check_support import TODAY, run_fixture
from tests.test_modern_communication import CommunicationFixture

# Why: all but dated_page came from the retired single-purpose script.
RELEASE_STEPS = [
    "identity",
    "notification_counts",
    "modern_identity",
    "modern_unread_counts",
    "modern_page received",
    "modern_archive_page received",
    "modern_page sent",
    "modern_archive_page sent",
    "modern_correspondents received",
    "filtered_page received",
    "modern_correspondents sent",
    "filtered_page sent",
    "unread_only_page",
    "modern_teacher_subjects",
    "dated_page",
    "session_alive",
]


def run_release(
    fixture: CommunicationFixture,
    identities: dict[str, str] | None = None,
    profile: Profile = RELEASE,
    first_slot: int = 0,
) -> Report:
    report = run_fixture(profile, fixture, identities=identities, first_slot=first_slot)
    report.problems = release_problems(report)
    return report


def test_release_profile_passes_without_opening_sending_or_consuming() -> None:
    fixture = CommunicationFixture()
    report = run_release(fixture)
    assert report.passed, report.problems
    for slot in report.slots:
        assert [s.step for s in slot.steps] == RELEASE_STEPS
        assert {s.status for s in slot.steps} == {Status.OK}
        assert 0 < slot.requests <= RELEASE.max_requests
    stages = {stage for stage, _, _ in fixture.modern_calls}
    assert not any(stage.rstrip("/").split("/")[-1].isdigit() for stage in stages)
    assert not fixture.sends
    assert all(path != "/uczen/index" for path, _ in fixture.calls)
    assert "Fixture" not in render_json(report)


def test_a_failed_check_fails_the_release_run() -> None:
    fixture = CommunicationFixture()
    fixture.message_count = 0  # Why: a sender filter can then never narrow.
    report = run_release(fixture)
    assert not report.passed
    failed = [
        s for slot in report.slots for s in slot.steps if s.status is Status.FAILED
    ]
    assert failed and all(s.step.startswith("filtered_page") for s in failed)
    assert {s.kind for s in failed} == {"filter_not_narrowed"}


class DatedInbox(CommunicationFixture):
    """A newest-first inbox that applies only the date parameters it honours."""

    def __init__(self, days: list[str], honoured: set[str]) -> None:
        super().__init__()
        self.days, self.honoured = days, honoured

    async def communication(self, request: web.Request) -> web.Response:
        if request.path != "/api/inbox/messages":
            return await super().communication(request)
        self.record_modern(request, request.path)
        query = {k: v for k, v in request.query.items() if k in self.honoured}
        kept = [
            self.message(19001 + index) | {"sendDate": f"{day}T23:59:59+01:00"}
            for index, day in enumerate(self.days)
            if query.get("sDate", day) <= day <= query.get("eDate", day)
        ]
        if {"senderId", "unreadOnly"} & set(request.query):
            kept = kept[:1]
        size = int(request.query["limit"])
        return web.json_response({"data": kept[:size], "total": len(kept)})

    def ranges(self) -> list[tuple[str, str]]:
        return [
            (query["sDate"], query["eDate"])
            for _, _, query in self.modern_calls
            if "sDate" in query
        ]


BOTH_DATES = {"sDate", "eDate"}
SEVERAL_DAYS = ["2026-10-06", "2026-10-05", "2026-10-05", "2026-10-02", "2026-09-30"]


def dated_step(report: Report) -> StepResult:
    return next(s for s in report.slots[0].steps if s.step == "dated_page")


@pytest.mark.parametrize(
    "days,expected_range,listed",
    [
        (SEVERAL_DAYS, ("2026-10-02", "2026-10-05"), 3),
        (["2026-10-06", "2026-10-05", "2026-09-30"], ("2026-10-05",) * 2, 1),
        (["2026-10-06", "2026-09-30"], ("2026-09-30",) * 2, 1),
        (["2026-10-06"], ("2026-10-06",) * 2, 1),
    ],
)
def test_the_date_check_passes_on_a_filtered_list_and_reports_counts_only(
    days: list[str], expected_range: tuple[str, str], listed: int
) -> None:
    fixture = DatedInbox(days, BOTH_DATES)
    report = run_release(fixture)
    assert report.passed, report.problems
    assert fixture.ranges() == [expected_range] * len(report.slots)
    step = dated_step(report)
    assert step.coverage is Coverage.POPULATED
    assert dict(step.facts) == {"total": listed, "items": listed}
    assert not any(day in render_json(report) for day in days)


@pytest.mark.parametrize(
    "days,honoured",
    [
        (SEVERAL_DAYS, set()),
        (SEVERAL_DAYS, {"sDate"}),
        (SEVERAL_DAYS, {"eDate"}),
        (["2026-10-06", "2026-09-30"], set()),
        # Why: the first page then shows one day only.
        (["2026-10-06"] * 10 + ["2026-09-30"], set()),
    ],
)
def test_the_date_check_fails_on_a_list_that_ignores_a_date(
    days: list[str], honoured: set[str]
) -> None:
    report = run_release(DatedInbox(days, honoured))
    step = dated_step(report)
    assert (step.status, step.kind) == (Status.FAILED, "message_outside_range")
    assert "slot 0 dated_page: message_outside_range" in report.problems


def test_no_message_in_the_range_is_empty_and_not_a_failure() -> None:
    fixture = DatedInbox([], BOTH_DATES)
    report = run_release(fixture)
    step = dated_step(report)
    assert (step.status, step.coverage) == (Status.OK, Coverage.EMPTY)
    assert dict(step.facts) == {"total": 0, "items": 0}
    assert fixture.ranges()[0] == (TODAY.isoformat(), TODAY.isoformat())


@pytest.mark.parametrize("lost", [{"start": None}, {"end": None}], ids=["start", "end"])
def test_the_date_check_fails_when_the_page_does_not_record_the_range(
    monkeypatch: pytest.MonkeyPatch, lost: dict[str, Any]
) -> None:
    read = AccountClient.modern_messages_page

    @wraps(read)
    async def forgetful(*args: Any, **kwargs: Any) -> Any:
        return replace(await read(*args, **kwargs), **lost)

    monkeypatch.setattr(AccountClient, "modern_messages_page", forgetful)
    report = run_release(DatedInbox(SEVERAL_DAYS, BOTH_DATES))
    assert dated_step(report).kind == "range_not_recorded"


def test_the_date_check_is_skipped_when_an_older_library_lacks_dates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    read = AccountClient.modern_messages_page

    async def undated(
        client: AccountClient,
        folder: MessageFolder,
        *,
        page_size: int = 10,
        archived: bool = False,
        correspondent: ModernCorrespondentReference | None = None,
        unread_only: bool = False,
        budget: RequestBudget | None = None,
    ) -> ModernMessagesPage:
        return await read(
            client,
            folder,
            page_size=page_size,
            archived=archived,
            correspondent=correspondent,
            unread_only=unread_only,
            budget=budget,
        )

    monkeypatch.setattr(AccountClient, "modern_messages_page", undated)
    fixture = DatedInbox(SEVERAL_DAYS, BOTH_DATES)
    report = run_release(fixture)
    assert report.passed, report.problems
    assert dated_step(report).status is Status.SKIPPED
    assert fixture.ranges() == []


def test_a_wrong_identity_stops_the_slot_before_any_other_read() -> None:
    report = run_release(
        CommunicationFixture(), identities={"slot-0": "999:someone-else"}
    )
    first = report.slots[0].steps
    assert (first[0].status, first[0].kind) == (Status.FAILED, "identity_mismatch")
    assert {s.status for s in first[1:]} == {Status.NOT_RUN}
    assert not report.passed


def test_the_expected_identity_is_accepted() -> None:
    # Why: ModernFixture serves account id 301 + login index; one student id.
    report = run_release(
        CommunicationFixture(),
        identities={"slot-0": "301:student-shared", "slot-1": "302:student-shared"},
    )
    assert report.passed, report.problems


class SessionLost:
    """Stub client: identity works, then the session is gone mid-run."""

    def __init__(self) -> None:
        self.later_calls = 0

    async def identity(self, **_: Any) -> Any:
        return object()

    async def notification_counts(self, **_: Any) -> Any:
        raise LibrusError(ErrorKind.SESSION_EXPIRED)

    async def modern_identity(self, **_: Any) -> Any:
        self.later_calls += 1


def test_a_lost_session_marks_every_later_check_not_run_without_calling_it() -> None:
    client = SessionLost()
    context = Context(client, RequestBudget(max_requests=5), date(2026, 10, 7))
    steps = asyncio.run(run_slot(RELEASE.checks, context))
    assert steps[0].status is Status.OK
    assert (steps[1].status, steps[1].kind) == (Status.ERROR, "session_expired")
    # Why: the not-run steps include session_alive.
    assert {s.status for s in steps[2:]} == {Status.NOT_RUN}
    assert client.later_calls == 0


def stub_profile(kind: ErrorKind) -> tuple[Check, ...]:
    @check("parent_view")
    async def parent(_: Context) -> Observed:
        raise LibrusError(kind)

    @check("child_view", after="parent_view")
    async def child(_: Context) -> Observed:
        raise AssertionError("a dependent of a failed check must not run")

    return (parent, child)


def run_stub(checks: tuple[Check, ...]) -> list[StepResult]:
    context = Context(object(), RequestBudget(max_requests=5), date(2026, 10, 7))
    return asyncio.run(run_slot(checks, context))


def test_dependents_of_an_unavailable_view_share_its_expected_coverage() -> None:
    steps = run_stub(stub_profile(ErrorKind.VIEW_DISABLED))
    assert [(s.step, s.status, s.kind) for s in steps] == [
        ("parent_view", Status.ERROR, "view_disabled"),
        ("child_view", Status.ERROR, "view_disabled"),
    ]
    report = Report("weekly", "1.2.1", "installed", "unknown", "now")
    report.slots.append(SlotReport(0, 1, 0.0, steps))
    expected = {0: {"parent_view": Expected.DISABLED, "child_view": Expected.DISABLED}}
    assert compare(report, expected) == []


@pytest.mark.parametrize(
    "kind,later",
    [
        (ErrorKind.TEMPORARILY_UNAVAILABLE, Status.OK),
        (ErrorKind.MAINTENANCE, Status.NOT_RUN),
    ],
)
def test_only_a_temporarily_unavailable_view_lets_the_login_continue(
    kind: ErrorKind, later: Status
) -> None:
    # Why: 1.11.0: the archive's loading notice ended every login as MAINTENANCE.
    @check("archive_view")
    async def archive(_: Context) -> Observed:
        raise LibrusError(kind)

    @check("other_view")
    async def other(_: Context) -> Observed:
        return Observed(Coverage.POPULATED)

    steps = run_stub((archive, other))
    assert [(s.status, s.kind) for s in steps] == [
        (Status.ERROR, kind.value),
        (later, None),
    ]
    report = Report("weekly", "1.2.1", "installed", "unknown", "now")
    report.slots.append(SlotReport(0, 1, 0.0, steps))
    expected = {0: dict.fromkeys(("archive_view", "other_view"), Expected.POPULATED)}
    # Why: the release gate fails on both; weekly runs only warn on the notice.
    assert f"slot 0 archive_view: {kind.value}" in release_problems(report)
    assert (compare(report, expected) == []) is (
        kind is ErrorKind.TEMPORARILY_UNAVAILABLE
    )


def test_dependents_of_a_broken_check_are_not_run() -> None:
    steps = run_stub(stub_profile(ErrorKind.PARSE))
    assert [(s.status, s.kind) for s in steps] == [
        (Status.ERROR, "parse"),
        (Status.NOT_RUN, None),
    ]


def test_more_accounts_than_the_profile_allows_are_refused_before_any_request() -> None:
    accounts = {
        f"slot-{index}": AccountCredentials(login=f"login-{index}", password="x")
        for index in range(WEEKLY.max_accounts + 1)
    }
    with pytest.raises(ValueError):
        asyncio.run(run_profile(WEEKLY, accounts, today=date(2026, 10, 7)))


def test_an_exhausted_run_deadline_leaves_logins_not_run_without_requests() -> None:
    fixture = CommunicationFixture()
    expired = replace(RELEASE, deadline_seconds=0)
    report = run_release(fixture, profile=expired, first_slot=2)
    assert fixture.logins == {}
    assert [slot.slot for slot in report.slots] == [2, 3]
    for slot in report.slots:
        assert slot.requests == 0
        assert {s.status for s in slot.steps} == {Status.NOT_RUN}
    assert not report.passed
