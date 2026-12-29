"""Checkpoint budget and failure evidence shared by every test."""

import logging
import time
from collections.abc import Awaitable, Callable

import pytest

from librus_python_api import transport
from librus_python_api.checkpoint import CheckpointState
from librus_python_api.checkpoint import handoff as original
from librus_python_api.config import (
    CHECKPOINT_MAX_TIMEOUT_SECONDS,
    CHECKPOINT_TIMEOUT_SECONDS,
)

_LOGGER = logging.getLogger("tests.checkpoint")


@pytest.fixture(autouse=True)
def patient_checkpoints_that_log_their_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    async def handoff(
        callback: Callable[[], Awaitable[None]], seconds: float, state: CheckpointState
    ) -> None:
        # Why: a commit can take over 5 s on a busy CI disk; tests of time set their own.
        if seconds == CHECKPOINT_TIMEOUT_SECONDS:
            seconds = CHECKPOINT_MAX_TIMEOUT_SECONDS
        ended = "returned"

        async def observed() -> None:
            nonlocal ended
            try:
                await callback()
            except BaseException as error:
                ended = type(error).__name__
                raise

        started = time.monotonic()
        try:
            await original(observed, seconds, state)
        finally:
            if state.failed:
                _LOGGER.warning(
                    "checkpoint failed: callback ended with %s after %.2f s of %.2f s",
                    ended,
                    time.monotonic() - started,
                    seconds,
                )

    monkeypatch.setattr(transport, "handoff", handoff)
