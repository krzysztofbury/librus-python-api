"""Every CI uv install pins the minimum uv version pyproject.toml requires."""

import re
import tomllib
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def setup_uv_steps() -> dict[str, dict[str, str]]:
    found: dict[str, dict[str, str]] = {}
    for path in sorted((ROOT / ".github/workflows").glob("*.y*ml")):
        workflow = yaml.load(path.read_text(), Loader=yaml.BaseLoader)
        for job_name, job in workflow["jobs"].items():
            for index, step in enumerate(job.get("steps", [])):
                if step.get("uses", "").startswith("astral-sh/setup-uv@"):
                    found[f"{path.name} {job_name} step {index}"] = step.get("with", {})
    return found


def test_every_setup_uv_step_installs_the_required_uv_with_a_checksum() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())
    required = project["tool"]["uv"]["required-version"]
    assert re.fullmatch(r">=\d+\.\d+\.\d+", required)
    steps = setup_uv_steps()
    assert steps
    mismatched = {
        where: (inputs.get("version"), bool(inputs.get("checksum")))
        for where, inputs in steps.items()
        if inputs.get("version") != required.removeprefix(">=")
        or not inputs.get("checksum")
    }
    assert mismatched == {}
