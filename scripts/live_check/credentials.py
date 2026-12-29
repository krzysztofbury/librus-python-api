"""Credential sources for live checks. Values are never printed or logged."""

import json
import re
from collections.abc import Mapping
from pathlib import Path

from librus_python_api import AccountCredentials

MAX_SLOTS = 2
FIELDS = ("LOGIN", "PASSWORD", "IDENTITY")
POSITIONS = re.compile(r"\s*[0-9]+\s*(,\s*[0-9]+\s*)*")


class MissingSecrets(Exception):
    """Configuration is incomplete. Carries secret names, never values."""

    def __init__(self, names: tuple[str, ...]) -> None:
        super().__init__("missing secrets")
        self.names = names


class SelectionRefused(Exception):
    """The account selection is unusable. Carries fixed text, never values."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def slot_alias(position: int) -> str:
    return f"slot-{position}"


def slot_position(alias: str) -> int:
    return int(alias.removeprefix("slot-"))


def from_environment(
    environ: Mapping[str, str],
) -> tuple[dict[str, AccountCredentials], dict[str, str]]:
    accounts: dict[str, AccountCredentials] = {}
    identities: dict[str, str] = {}
    missing: list[str] = []
    for slot in range(MAX_SLOTS):
        names = [f"LIBRUS_LIVE_{field}_{slot}" for field in FIELDS]
        values = [environ.get(name, "") for name in names]
        if slot > 0 and not any(values):
            continue
        missing += [
            name for name, value in zip(names, values, strict=True) if not value
        ]
        if all(values):
            alias = slot_alias(slot)
            accounts[alias] = AccountCredentials(login=values[0], password=values[1])
            identities[alias] = values[2]
    if missing:
        raise MissingSecrets(tuple(missing))
    return accounts, identities


def from_file(path: Path) -> dict[str, AccountCredentials]:
    status = path.stat()
    if status.st_mode & 0o077 or status.st_size > 1048576:
        raise SystemExit("Private credentials rejected")
    records = json.loads(path.read_text())["accounts"]
    return {
        slot_alias(index): AccountCredentials(
            login=record["username"], password=record["password"]
        )
        for index, record in enumerate(records)
    }


def pick(
    accounts: Mapping[str, AccountCredentials], selection: str, *, limit: int
) -> dict[str, AccountCredentials]:
    """The accounts at the comma-separated positions, under their file aliases."""
    if not POSITIONS.fullmatch(selection):
        raise SelectionRefused(
            "--accounts needs file positions from 0, separated by commas"
        )
    positions = [int(position) for position in selection.split(",")]
    picked = {slot_alias(position) for position in positions}
    if len(picked) < len(positions):
        raise SelectionRefused("--accounts repeats a position")
    if not picked <= accounts.keys():
        raise SelectionRefused("--accounts names a position the file does not have")
    if len(picked) > limit:
        raise SelectionRefused("--accounts picks more accounts than the profile allows")
    return {alias: account for alias, account in accounts.items() if alias in picked}
