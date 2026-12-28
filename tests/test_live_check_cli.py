"""The CLI fails loudly on missing configuration and prints nothing sensitive."""

import json
import logging
import sys
import warnings
from collections.abc import Awaitable, Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from aiohttp import web

import scripts.live_check.__main__ as cli
import scripts.live_check.runner as runner
from librus_python_api import ConnectionSettings
from scripts.live_check.credentials import (
    MissingSecrets,
    from_environment,
    from_file,
)
from tests.http_support import FIXTURE_SECRET, serve
from tests.live_check_support import TODAY, WeeklyFixture
from tests.school_reads_support import ARCHIVE_LOADING, warning_html

CANARY = "canary-password-value-7f3a"


@pytest.fixture(autouse=True)
def process_state(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """main() silences logging and warnings process-wide; undo that per test."""
    monkeypatch.setattr(sys, "unraisablehook", sys.unraisablehook)
    level = logging.root.manager.disable
    with warnings.catch_warnings():
        yield
    logging.disable(level)


def env(**values: str) -> dict[str, str]:
    return {f"LIBRUS_LIVE_{key}": value for key, value in values.items()}


def test_two_complete_slots_are_loaded() -> None:
    accounts, identities = from_environment(
        env(
            LOGIN_0="a",
            PASSWORD_0=CANARY,
            IDENTITY_0="1:2",
            LOGIN_1="b",
            PASSWORD_1=CANARY,
            IDENTITY_1="3:4",
        )
    )
    assert list(accounts) == ["slot-0", "slot-1"]
    assert identities == {"slot-0": "1:2", "slot-1": "3:4"}


@pytest.mark.parametrize(
    "values,missing",
    [
        (
            {},
            (
                "LIBRUS_LIVE_LOGIN_0",
                "LIBRUS_LIVE_PASSWORD_0",
                "LIBRUS_LIVE_IDENTITY_0",
            ),
        ),
        # Why: GitHub passes an unset secret as an empty string.
        (
            env(LOGIN_0="a", PASSWORD_0="", IDENTITY_0="1:2"),
            ("LIBRUS_LIVE_PASSWORD_0",),
        ),
        (
            env(LOGIN_0="a", PASSWORD_0=CANARY, IDENTITY_0="1:2", LOGIN_1="b"),
            ("LIBRUS_LIVE_PASSWORD_1", "LIBRUS_LIVE_IDENTITY_1"),
        ),
        (
            env(LOGIN_1="b", PASSWORD_1=CANARY, IDENTITY_1="3:4"),
            (
                "LIBRUS_LIVE_LOGIN_0",
                "LIBRUS_LIVE_PASSWORD_0",
                "LIBRUS_LIVE_IDENTITY_0",
            ),
        ),
    ],
)
def test_missing_or_partial_slots_name_only_the_missing_secrets(
    values: dict[str, str], missing: tuple[str, ...]
) -> None:
    with pytest.raises(MissingSecrets) as error:
        from_environment(values)
    assert error.value.names == missing


def test_missing_secrets_fail_the_cli_without_values(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = cli.main(
        ["run", "--profile", "weekly", "--from-env", "--record"],
        env(LOGIN_0="canary-login", PASSWORD_0=CANARY),
    )
    out, err = capsys.readouterr()
    assert code == 1
    assert json.loads(out) == {
        "passed": False,
        "missing_secrets": ["LIBRUS_LIVE_IDENTITY_0"],
    }
    assert CANARY not in out + err and "canary-login" not in out + err


def test_an_unexpected_crash_prints_only_its_class_name(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    async def explode(*_: object, **__: object) -> None:
        raise RuntimeError(f"connect failed for canary-login:{CANARY} Fixture Student")

    monkeypatch.setattr(cli, "run_profile", explode)
    code = cli.main(
        ["run", "--profile", "weekly", "--from-env", "--record"],
        env(LOGIN_0="canary-login", PASSWORD_0=CANARY, IDENTITY_0="1:2"),
    )
    out, err = capsys.readouterr()
    assert code == 1
    assert json.loads(out) == {"passed": False, "crash": "RuntimeError"}
    for canary in (CANARY, "canary-login", "Fixture"):
        assert canary not in out + err


def test_identity_printing_is_refused_in_ci(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    secrets_file = tmp_path / "secrets.json"
    secrets_file.write_text(
        json.dumps({"accounts": [{"username": "a", "password": CANARY}]})
    )
    secrets_file.chmod(0o600)
    code = cli.main(
        ["identity", "--secrets", str(secrets_file)], {"GITHUB_ACTIONS": "true"}
    )
    out, _ = capsys.readouterr()
    assert code == 1 and CANARY not in out


def test_weekly_needs_expectations_or_record_mode() -> None:
    with pytest.raises(SystemExit):
        cli.main(["run", "--profile", "weekly", "--from-env"], {})


def test_a_world_readable_secrets_file_is_rejected(tmp_path: Path) -> None:
    secrets_file = tmp_path / "secrets.json"
    secrets_file.write_text(json.dumps({"accounts": []}))
    secrets_file.chmod(0o644)
    with pytest.raises(SystemExit):
        from_file(secrets_file)


def loopback(fixture: WeeklyFixture, logins: tuple[str, ...]) -> object:
    """The real runner, pointed at the loopback fixture instead of Librus."""

    async def run(*args: Any, **kwargs: Any) -> Any:
        fixture.aliases = logins
        async with (
            serve(fixture.app()) as native,
            serve(fixture.modern_app()) as modern,
        ):
            fixture.origin, fixture.modern_origin = native, modern
            kwargs["connection"] = ConnectionSettings(
                synergia_origin=native,
                api_origin=native,
                messages_origin=modern,
                download_origin=fixture.download_origin,
            )
            # Why: the fixture's lessons are dated; the CLI passes the real today.
            assert "today" in kwargs
            kwargs["today"] = TODAY
            return await runner.run_profile(*args, **kwargs)

    return run


def broken_grades(fixture: WeeklyFixture) -> None:
    fixture.bodies["grades"] = (b"<html>Fixture broken page</html>", "text/html")


OUTCOMES: list[tuple[str, str, Callable[[WeeklyFixture], None], str]] = [
    ("success", "canary-login-a", lambda _: None, ""),
    ("rejected", "rejected", lambda _: None, "credentials_rejected"),
    (
        "throttled",
        "canary-login-a",
        lambda f: f.failures.update(student_information=[429]),
        "throttled",
    ),
    (
        "maintenance",
        "canary-login-a",
        lambda f: f.failures.update(student_information=[503]),
        "maintenance",
    ),
    ("parse", "canary-login-a", broken_grades, "parse"),
]


@pytest.mark.parametrize(
    "login,arrange,kind",
    [case[1:] for case in OUTCOMES],
    ids=[case[0] for case in OUTCOMES],
)
def test_every_outcome_is_classified_without_leaking(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    login: str,
    arrange: Callable[[WeeklyFixture], None],
    kind: str,
) -> None:
    fixture = WeeklyFixture()
    arrange(fixture)
    monkeypatch.setattr(cli, "run_profile", loopback(fixture, (login,)))
    summary = tmp_path / "summary.md"
    code = cli.main(
        ["run", "--profile", "weekly", "--from-env", "--record"]
        + ["--summary", str(summary)],
        env(LOGIN_0=login, PASSWORD_0=CANARY, IDENTITY_0="301:student-shared"),
    )
    out, err = capsys.readouterr()
    written = summary.read_text()
    assert code == (1 if kind else 0)
    assert written.startswith("## Live check: weekly")
    if kind:
        assert f'"kind": "{kind}"' in out
    for canary in (CANARY, "canary-login", "Fixture", "Synthetic", "student-shared"):
        assert canary not in out + err + written


def test_recorded_expectations_pass_and_drift_fails(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    secrets = env(
        LOGIN_0="canary-login-a", PASSWORD_0=CANARY, IDENTITY_0="301:student-shared"
    )
    weekly = ["run", "--profile", "weekly", "--from-env"]
    monkeypatch.setattr(
        cli, "run_profile", loopback(WeeklyFixture(), ("canary-login-a",))
    )
    assert cli.main([*weekly, "--record"], secrets) == 0
    recorded = json.loads(capsys.readouterr().out.split("\n}\n", 1)[1])
    recorded["slots"]["0"]["role"] = "student"
    expectations = tmp_path / "expectations.json"
    expectations.write_text(json.dumps(recorded))
    compare = [*weekly, "--expectations", str(expectations)]

    monkeypatch.setattr(
        cli, "run_profile", loopback(WeeklyFixture(), ("canary-login-a",))
    )
    assert cli.main(compare, secrets) == 0
    assert json.loads(capsys.readouterr().out)["passed"] is True

    drifted = WeeklyFixture()
    broken_grades(drifted)
    monkeypatch.setattr(cli, "run_profile", loopback(drifted, ("canary-login-a",)))
    assert cli.main(compare, secrets) == 1
    assert "slot 0 grades: parse" in json.loads(capsys.readouterr().out)["problems"]


def test_a_view_synergia_marks_unavailable_for_now_warns_without_failing(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    # Why: the archive loading notice can stay up for days without drift.
    secrets = env(
        LOGIN_0="canary-login-a", PASSWORD_0=CANARY, IDENTITY_0="301:student-shared"
    )
    weekly = ["run", "--profile", "weekly", "--from-env"]
    monkeypatch.setattr(
        cli, "run_profile", loopback(WeeklyFixture(), ("canary-login-a",))
    )
    assert cli.main([*weekly, "--record"], secrets) == 0
    recorded = json.loads(capsys.readouterr().out.split("\n}\n", 1)[1])
    recorded["slots"]["0"]["role"] = "student"
    expectations = tmp_path / "expectations.json"
    expectations.write_text(json.dumps(recorded))

    loading = WeeklyFixture()
    loading.bodies["school_year_archive"] = (
        warning_html(ARCHIVE_LOADING).encode(),
        "text/html",
    )
    monkeypatch.setattr(cli, "run_profile", loopback(loading, ("canary-login-a",)))
    summary = tmp_path / "summary.md"
    code = cli.main(
        [*weekly, "--expectations", str(expectations), "--summary", str(summary)],
        secrets,
    )
    report = json.loads(capsys.readouterr().out)
    assert code == 0
    assert report["passed"] is True
    assert report["problems"] == []
    assert report["warnings"] == ["slot 0 school_year_archive: temporarily_unavailable"]
    written = summary.read_text()
    assert written.startswith("## Live check: weekly passed")
    assert "### Warnings\n\n- slot 0 school_year_archive: temporarily_unavailable" in (
        written
    )

    monkeypatch.setattr(cli, "run_profile", loopback(loading, ("canary-login-a",)))
    assert cli.main([*weekly, "--record"], secrets) == 0
    assert json.loads(capsys.readouterr().out.split("\n}\n", 1)[0] + "\n}")[
        "warnings"
    ] == ["slot 0 school_year_archive: temporarily_unavailable"]


def test_early_exits_still_write_a_redacted_summary(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    summary = tmp_path / "summary.md"
    weekly = ["run", "--profile", "weekly", "--from-env", "--record"]
    weekly += ["--summary", str(summary)]
    assert cli.main(weekly, env(LOGIN_0="canary-login", PASSWORD_0=CANARY)) == 1
    missing = summary.read_text()
    assert missing.startswith("## Live check: weekly failed")
    assert "LIBRUS_LIVE_IDENTITY_0" in missing and "UTC" in missing

    async def explode(*_: object, **__: object) -> None:
        raise RuntimeError(f"canary-login:{CANARY} Fixture Student")

    monkeypatch.setattr(cli, "run_profile", explode)
    summary.unlink()
    secrets = env(LOGIN_0="canary-login", PASSWORD_0=CANARY, IDENTITY_0="1:2")
    assert cli.main(weekly, secrets) == 1
    crashed = summary.read_text()
    assert "RuntimeError" in crashed
    for canary in (CANARY, "canary-login", "Fixture"):
        assert canary not in missing + crashed


TWO_LOGINS = ("canary-login-a", "canary-login-b")


class DeniedSecondLogin(WeeklyFixture):
    """The second login submits its password, then identity answers 403."""

    async def identity(self, request: web.Request) -> web.Response:
        if request.cookies.get("oauth_token") == TWO_LOGINS[1]:
            self.record(request)
            return web.Response(status=403)
        return await super().identity(request)


class SecondLoginSeesLess(WeeklyFixture):
    """Both logins sign in; one view is closed to the second."""

    def handler(self, operation: str) -> Callable[[web.Request], Awaitable[Any]]:
        served = super().handler(operation)

        async def handle(request: web.Request) -> Any:
            login = request.cookies.get("oauth_token")
            if operation == "announcements" and login == TWO_LOGINS[1]:
                self.record(request)
                return web.Response(status=403)
            return await served(request)

        return handle


def record_two_logins(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    fixture: WeeklyFixture,
    summary: Path,
) -> tuple[int, dict[str, Any], dict[str, Any]]:
    """A record run of two slots: exit code, report and recorded expectations."""
    monkeypatch.setattr(cli, "run_profile", loopback(fixture, TWO_LOGINS))
    code = cli.main(
        ["run", "--profile", "weekly", "--from-env", "--record"]
        + ["--summary", str(summary)],
        env(
            LOGIN_0=TWO_LOGINS[0],
            PASSWORD_0=CANARY,
            IDENTITY_0="301:student-shared",
            LOGIN_1=TWO_LOGINS[1],
            PASSWORD_1=CANARY,
            IDENTITY_1="302:student-shared",
        ),
    )
    report, recorded = capsys.readouterr().out.split("\n}\n", 1)
    return code, json.loads(report + "\n}"), json.loads(recorded)


def test_record_fails_when_one_login_does_not_sign_in(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    summary = tmp_path / "summary.md"
    code, report, _ = record_two_logins(
        monkeypatch, capsys, DeniedSecondLogin(), summary
    )
    assert code == 1
    assert report["passed"] is False
    assert "slot 1 identity: access_denied" in report["problems"]
    assert not any(item.startswith("slot 0 ") for item in report["problems"])
    written = summary.read_text()
    assert written.startswith("## Live check: weekly failed")
    assert "- slot 1 identity: access_denied" in written.split("### Problems")[1]


def test_record_passes_when_signed_in_logins_differ_only_in_coverage(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    code, report, recorded = record_two_logins(
        monkeypatch, capsys, SecondLoginSeesLess(), tmp_path / "summary.md"
    )
    assert code == 0
    assert report["problems"] == []
    first, second = (recorded["slots"][slot]["checks"] for slot in ("0", "1"))
    assert first["announcements"] == "populated"
    assert second["announcements"] == "unavailable"
    assert second["identity"] == "populated"


FILE_LOGINS = tuple(f"marker-login-{index}" for index in range(4))
MARKERS = ("marker-login", FIXTURE_SECRET, "marker-note")
RECORD = ["run", "--profile", "weekly", "--record"]


@pytest.fixture
def secrets_file(tmp_path: Path) -> Path:
    if sys.platform == "win32":
        pytest.skip("--secrets needs POSIX file modes")
    path = tmp_path / "secrets.json"
    records = [
        {"username": login, "password": FIXTURE_SECRET, "note": "marker-note"}
        for login in FILE_LOGINS
    ]
    path.write_text(json.dumps({"accounts": records}))
    path.chmod(0o600)
    return path


def run_cli(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    argv: list[str],
    summary: Path,
) -> tuple[int, str, str, dict[str, int]]:
    """Exit code, stdout, summary and logins the server saw; checks the markers."""
    fixture = WeeklyFixture()
    monkeypatch.setattr(cli, "run_profile", loopback(fixture, FILE_LOGINS))
    code = cli.main([*argv, "--summary", str(summary)], {})
    out, err = capsys.readouterr()
    written = summary.read_text()
    summary.unlink()
    assert not [m for m in MARKERS if m in out + err + written]
    return code, out, written, dict(fixture.logins)


def slots_of(out: str) -> tuple[list[int], list[str]]:
    report, recorded = out.split("\n}\n", 1)
    slots: list[dict[str, Any]] = json.loads(report + "\n}")["slots"]
    return [slot["slot"] for slot in slots], list(json.loads(recorded)["slots"])


@pytest.mark.parametrize(
    "selection,positions",
    [("0,1", [0, 1]), ("2,3", [2, 3]), (" 3 , 1 ", [1, 3]), ("2", [2])],
)
def test_only_the_picked_accounts_run_and_keep_their_file_position(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    secrets_file: Path,
    tmp_path: Path,
    selection: str,
    positions: list[int],
) -> None:
    code, out, written, logins = run_cli(
        monkeypatch,
        capsys,
        [*RECORD, "--secrets", str(secrets_file), "--accounts", selection],
        tmp_path / "summary.md",
    )
    assert code == 0
    assert logins == {FILE_LOGINS[position]: 1 for position in positions}
    assert slots_of(out) == (positions, [str(position) for position in positions])
    rows = {line.split("|")[1].strip() for line in written.splitlines()[6:] if line}
    assert rows == {str(position) for position in positions}


def test_the_release_profile_takes_picked_accounts_up_to_its_own_limit(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    secrets_file: Path,
    tmp_path: Path,
) -> None:
    release = ["run", "--profile", "release", "--secrets", str(secrets_file)]
    code, out, _, logins = run_cli(
        monkeypatch,
        capsys,
        [*release, "--accounts", "1,2,3"],
        tmp_path / "summary.md",
    )
    assert code == 0
    assert logins == dict.fromkeys(FILE_LOGINS[1:], 1)
    assert [slot["slot"] for slot in json.loads(out)["slots"]] == [1, 2, 3]


MALFORMED = "--accounts needs file positions from 0, separated by commas"


@pytest.mark.parametrize(
    "selection,refusal",
    [
        ("4", "--accounts names a position the file does not have"),
        ("0,4", "--accounts names a position the file does not have"),
        ("1,1", "--accounts repeats a position"),
        ("1,01", "--accounts repeats a position"),
        ("0,1,2", "--accounts picks more accounts than the profile allows"),
        ("", MALFORMED),
        (" ", MALFORMED),
        (",", MALFORMED),
        ("0,", MALFORMED),
        ("-1", MALFORMED),
        ("0-1", MALFORMED),
        ("\u00b2", MALFORMED),
        ("marker-login-0", MALFORMED),
    ],
)
def test_a_bad_selection_stops_before_any_request_with_fixed_text(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    secrets_file: Path,
    tmp_path: Path,
    selection: str,
    refusal: str,
) -> None:
    code, out, written, logins = run_cli(
        monkeypatch,
        capsys,
        [*RECORD, "--secrets", str(secrets_file), "--accounts", selection],
        tmp_path / "summary.md",
    )
    assert code == 1
    assert json.loads(out) == {"passed": False, "refused": refusal}
    assert written.startswith("## Live check: weekly failed")
    assert refusal in written
    assert logins == {}


@pytest.mark.parametrize(
    "content,crash",
    [
        ('{"accounts": [{"username": "marker-login-0"}]}', "KeyError"),
        ('{"accounts": [{"username": "marker-login-0"', "JSONDecodeError"),
    ],
)
def test_a_broken_secrets_file_shows_no_value_with_a_selection(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    secrets_file: Path,
    tmp_path: Path,
    content: str,
    crash: str,
) -> None:
    secrets_file.write_text(content)
    code, out, _, logins = run_cli(
        monkeypatch,
        capsys,
        [*RECORD, "--secrets", str(secrets_file), "--accounts", "0"],
        tmp_path / "summary.md",
    )
    assert (code, logins) == (1, {})
    assert json.loads(out) == {"passed": False, "crash": crash}


def test_accounts_are_refused_with_environment_credentials(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as stopped:
        cli.main([*RECORD, "--from-env", "--accounts", "0"], {})
    assert stopped.value.code == 2
    assert "--accounts needs --secrets" in capsys.readouterr().err


def test_a_readable_secrets_file_is_rejected_with_a_selection_too(
    secrets_file: Path,
) -> None:
    secrets_file.chmod(0o640)
    with pytest.raises(SystemExit, match="^Private credentials rejected$"):
        cli.main([*RECORD, "--secrets", str(secrets_file), "--accounts", "0"], {})


def test_without_a_selection_every_account_counts_against_the_limit(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    secrets_file: Path,
    tmp_path: Path,
) -> None:
    summary = tmp_path / "summary.md"
    all_accounts = ["--secrets", str(secrets_file)]
    code, out, _, logins = run_cli(
        monkeypatch, capsys, [*RECORD, *all_accounts], summary
    )
    assert (code, logins) == (1, {})
    assert json.loads(out) == {"passed": False, "crash": "ValueError"}

    release = ["run", "--profile", "release", *all_accounts]
    code, out, _, logins = run_cli(monkeypatch, capsys, release, summary)
    assert code == 0
    assert logins == dict.fromkeys(FILE_LOGINS, 1)
    assert [slot["slot"] for slot in json.loads(out)["slots"]] == [0, 1, 2, 3]
