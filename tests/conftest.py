"""Shared failure evidence: a public CHECKPOINT error hides why the save failed."""

import logging
import time
from collections.abc import Awaitable, Callable

import pytest

from librus_python_api import transport
from librus_python_api.checkpoint import CheckpointState
from librus_python_api.checkpoint import handoff as original

_LOGGER = logging.getLogger("tests.checkpoint")


@pytest.fixture(autouse=True)
def log_why_a_checkpoint_failed(monkeypatch: pytest.MonkeyPatch) -> None:
    async def handoff(
        callback: Callable[[], Awaitable[None]], seconds: float, state: CheckpointState
    ) -> None:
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
