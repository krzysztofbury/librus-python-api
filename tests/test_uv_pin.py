"""Every CI uv install pins one version, at or above the pyproject.toml floor."""

import re
import tomllib
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def parse(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def setup_uv_steps() -> dict[str, dict[str, str]]:
    found: dict[str, dict[str, str]] = {}
    for path in sorted((ROOT / ".github/workflows").glob("*.y*ml")):
        workflow = yaml.load(path.read_text(), Loader=yaml.BaseLoader)
        for job_name, job in workflow["jobs"].items():
            for index, step in enumerate(job.get("steps", [])):
                if step.get("uses", "").startswith("astral-sh/setup-uv@"):
                    found[f"{path.name} {job_name} step {index}"] = step.get("with", {})
    return found


def test_every_setup_uv_step_installs_one_uv_with_a_checksum() -> None:
    steps = setup_uv_steps()
    assert steps
    versions = {where: inputs.get("version") for where, inputs in steps.items()}
    assert len(set(versions.values())) == 1, versions
    unchecked = [where for where, step in steps.items() if not step.get("checksum")]
    assert unchecked == []


def test_the_installed_uv_meets_the_required_floor() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())
    required = project["tool"]["uv"]["required-version"]
    assert re.fullmatch(r">=\d+\.\d+\.\d+", required)
    floor = parse(required.removeprefix(">="))
    below = {
        where: inputs["version"]
        for where, inputs in setup_uv_steps().items()
        if parse(inputs["version"]) < floor
    }
    assert below == {}
