import ssl

import pytest

from librus_python_api.budget import RequestBudget
from librus_python_api.config import (
    ConnectionSettings,
    Endpoint,
    Evidence,
    SchedulerLimits,
    SideEffect,
)
from librus_python_api.exceptions import ErrorKind, LibrusError


@pytest.mark.parametrize(
    "path",
    [
        "https://example.invalid/private",
        "//foreign/path",
        "/../private",
        "/%2f",
        "/a?b",
    ],
)
def test_endpoint_rejects_url_and_path_injection(path: str) -> None:
    with pytest.raises(LibrusError, match="^invalid_input$"):
        Endpoint("fixture", "GET", path, SideEffect.NONE, True, Evidence.SYNTHETIC_ONLY)


@pytest.mark.parametrize(
    "effect", [SideEffect.CONSUME_EVENTS, SideEffect.SEND_MESSAGE, SideEffect.MARK_READ]
)
def test_side_effecting_get_is_not_retry_safe(effect: SideEffect) -> None:
    with pytest.raises(LibrusError, match="^invalid_input$"):
        Endpoint("fixture", "GET", "/fixture", effect, True, Evidence.SYNTHETIC_ONLY)


def test_error_does_not_accept_arbitrary_upstream_messages() -> None:
    with pytest.raises(TypeError, match="^kind must be an ErrorKind$"):
        LibrusError("untrusted fixture response")  # type: ignore[arg-type]
    error = LibrusError(ErrorKind.PARSE)
    assert str(error) == "parse"
    assert repr(error) == "ParseError('parse')"


@pytest.mark.parametrize(
    "values",
    [
        {"requests_per_second": float("nan")},
        {"burst": True},
        {"burst": 0},
        {"active_requests": "2"},
        {"queued_requests": -1},
        {"active_requests_per_account": 5},  # Why: 5 exceeds the global default of 4.
        {"queued_requests_per_account": 33},
        {"unexpected": "synthetic private value"},
    ],
)
def test_scheduler_config_is_strict_and_errors_are_redacted(
    values: dict[str, object],
) -> None:
    with pytest.raises(LibrusError, match="^invalid_input$") as caught:
        SchedulerLimits(**values)  # type: ignore[arg-type]
    assert caught.value.__context__ is None


@pytest.mark.parametrize(
    "url",
    [
        "http://synergia.librus.pl",
        "https://example.invalid",
        "https://synergia.librus.pl:444",
        "https://user:secret@synergia.librus.pl",
        "https://synergia.librus.pl/path",
        "https://api.librus.pl",
    ],
)
def test_origin_settings_cannot_expand_authenticated_destination_scope(
    url: str,
) -> None:
    with pytest.raises(LibrusError, match="^invalid_input$") as caught:
        ConnectionSettings(synergia_origin=url)
    assert caught.value.__context__ is None


def test_insecure_tls_context_is_rejected() -> None:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    with pytest.raises(LibrusError, match="^invalid_input$"):
        ConnectionSettings(ssl_context=context)


@pytest.mark.parametrize(
    "values",
    [
        {"max_requests": True},
        {"max_requests": 0},
        {"max_requests": 1.5},
        {"timeout_seconds": 0},
        {"timeout_seconds": float("inf")},
        {"timeout_seconds": 10**400},
        {"timeout_seconds": "synthetic private value"},
    ],
)
def test_operation_budget_rejects_invalid_or_overflowing_limits(
    values: dict[str, object],
) -> None:
    with pytest.raises(LibrusError, match="^invalid_input$") as caught:
        RequestBudget(**values)  # type: ignore[arg-type]
    assert caught.value.__context__ is None
