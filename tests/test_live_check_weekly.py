"""The weekly profile reaches every safe read and nothing else."""

from datetime import date

import pytest

from librus_python_api import AccountClient
from scripts.live_check.profiles import RELEASE, WEEKLY
from scripts.live_check.report import Coverage, Status, render_json, render_summary
from scripts.live_check.runner import Profile
from tests.completed_lessons_support import lesson_row, lessons_html
from tests.grade_records_support import (
    FORMATIVE_LINK,
    detail_rows,
    formative_table,
    grade_box,
    grade_detail_html,
    grades_html,
)
from tests.http_support import FIXTURE_SECRET
from tests.live_check_support import WeeklyFixture, run_fixture
from tests.school_year_archive_support import CANARY_NAME

CANARY_LOGINS = ("canary-login-a", "canary-login-b")
WEEKLY_ONLY = [
    "class_free_days",
    "justifications",
    "student_information",
    "grades_week",
    "grades_last_login",
    "grades",
    "grade_detail",
    "grades_window",
    "final_grades",
    "school_year_archive",
    "attendance",
    "attendance_window",
    "attendance_detail",
    "attendance_frequency",
    "subject_frequency",
    "timetable",
    "agenda",
    "agenda_detail",
    "homework",
    "homework_detail",
    "announcements",
    "completed_lessons",
    "legacy_messages received",
    "legacy_messages sent",
    "legacy_sent_content",
    "recipient_groups",
    "recipients",
    "modern_recipient_types",
    "modern_recipients",
    "modern_sent_content",
]


@pytest.mark.parametrize(
    "today,homework,lessons",
    [
        (
            date(2026, 12, 15),
            ("2026-12-01", "2026-12-31"),
            ("2026-12-01", "2026-12-15"),
        ),
        (
            date(2028, 2, 29),
            ("2028-02-01", "2028-02-29"),
            ("2028-02-01", "2028-02-29"),
        ),
        (
            date(2027, 4, 1),
            ("2027-04-01", "2027-04-30"),
            ("2027-04-01", "2027-04-01"),
        ),
    ],
)
def test_weekly_reads_the_calendar_month_of_the_run_day(
    today: date, homework: tuple[str, str], lessons: tuple[str, str]
) -> None:
    fixture = WeeklyFixture()
    row = lesson_row().replace("2026-10-02", lessons[0])
    fixture.bodies["completed_lessons"] = (lessons_html(rows=row).encode(), "text/html")
    report = run_fixture(WEEKLY, fixture, ("student",), today=today)
    steps = {s.step: s.status for s in report.slots[0].steps}
    assert steps["homework"] is Status.OK
    assert steps["completed_lessons"] is Status.OK
    homework_form = fixture.wire["homework"][0]
    lessons_form = fixture.wire["completed_lessons"][0]
    assert (homework_form["dataOd"], homework_form["dataDo"]) == homework
    assert (lessons_form["data1"], lessons_form["data2"]) == lessons


def test_weekly_extends_release_without_dates_and_ends_with_session_alive() -> None:
    names = [c.name for c in WEEKLY.checks]
    shared = [c.name for c in RELEASE.checks if c.name != "dated_page"][:-1]
    assert names[: len(shared)] == shared
    assert names[len(shared) : -1] == WEEKLY_ONLY
    assert names[-1] == "session_alive"


def test_weekly_profile_runs_every_check_without_side_effects() -> None:
    fixture = WeeklyFixture()
    report = run_fixture(WEEKLY, fixture, CANARY_LOGINS)
    assert report.violations == []
    for slot in report.slots:
        bad = [
            (s.step, s.status, s.kind) for s in slot.steps if s.status is not Status.OK
        ]
        assert bad == []
        assert slot.requests <= WEEKLY.max_requests
    # Why: detail and sent-content reads use items from this run's lists.
    for operation in (
        "grade_detail",
        "attendance_detail",
        "agenda_detail",
        "homework_detail",
        "message_content_sent",
        "school_year_archive",
    ):
        assert fixture.count(operation) == len(CANARY_LOGINS), operation
    assert fixture.count("message_content_received") == 0
    stages = [stage for stage, _, _ in fixture.modern_calls]
    assert any(
        s.startswith("/api/outbox/messages/") and s.split("/")[-1].isdigit()
        for s in stages
    )
    assert not any(
        s.startswith("/api/inbox/messages/") and s.split("/")[-1].isdigit()
        for s in stages
    )
    assert not fixture.sends


def test_weekly_skips_archive_when_an_older_library_lacks_the_method(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delattr(AccountClient, "school_year_archive")
    fixture = WeeklyFixture()
    report = run_fixture(WEEKLY, fixture, ("student",))
    steps = report.slots[0].steps
    archive = next(step for step in steps if step.step == "school_year_archive")
    assert archive.status is Status.SKIPPED
    assert fixture.count("school_year_archive") == 0
    assert steps[-1].status is Status.OK
    assert report.violations == []


def test_weekly_output_carries_no_credentials_or_school_text() -> None:
    report = run_fixture(WEEKLY, WeeklyFixture(), CANARY_LOGINS)
    output = render_json(report) + render_summary(report)
    for canary in (
        *CANARY_LOGINS,
        FIXTURE_SECRET,
        "Fixture",
        "Synthetic",
        "student-shared",
        CANARY_NAME,
    ):
        assert canary not in output


@pytest.mark.parametrize("profile", [RELEASE, WEEKLY], ids=lambda p: p.name)
def test_a_lost_session_is_never_repaired_by_logging_in_again(
    profile: Profile,
) -> None:
    fixture = WeeklyFixture()
    # Why: the counter page redirects to login, as after an upstream logout.
    fixture.failures["student_information"] = [302]
    report = run_fixture(profile, fixture, ("student",))
    assert fixture.logins == {"student": 1}
    assert report.violations == ["login_submit"]
    steps = report.slots[0].steps
    assert steps[0].status is Status.OK
    assert (steps[1].step, steps[1].status) == ("notification_counts", Status.ERROR)
    assert {s.status for s in steps[2:]} == {Status.NOT_RUN}
    assert not report.passed


def test_weekly_grades_step_reports_formative_counts_only() -> None:
    fixture = WeeklyFixture()
    box = grade_box("T", "2041-09-15", href=FORMATIVE_LINK.format("901"))
    body = grades_html(box, subject="KARTA SPOSTRZEŻEŃ", extra=formative_table())
    fixture.bodies["grades"] = (body.encode(), "text/html")
    report = run_fixture(WEEKLY, fixture, ("student",))
    step = next(s for s in report.slots[0].steps if s.step == "grades")
    assert step.status is Status.OK
    assert dict(step.facts)["formative"] == 2
    assert dict(step.facts)["formative_in_grid"] == 1


def test_weekly_grade_detail_fails_when_the_full_comment_is_another_text() -> None:
    fixture = WeeklyFixture()
    rows = detail_rows((("Ocena", "5"), ("Komentarz", "Fixture other words")))
    fixture.bodies["grade_detail"] = (grade_detail_html(rows).encode(), "text/html")
    report = run_fixture(WEEKLY, fixture, ("student",))
    step = next(s for s in report.slots[0].steps if s.step == "grade_detail")
    assert (step.status, step.kind) == (Status.FAILED, "detail_comment_mismatch")


def test_weekly_grade_detail_is_empty_without_a_grade_link() -> None:
    fixture = WeeklyFixture()
    fixture.bodies["grades"] = (grades_html().encode(), "text/html")
    report = run_fixture(WEEKLY, fixture, ("student",))
    step = next(s for s in report.slots[0].steps if s.step == "grade_detail")
    assert (step.status, step.coverage) == (Status.OK, Coverage.EMPTY)
    assert fixture.count("grade_detail") == 0
