"""Test the sealed archives in disposable environments, without rebuilding them."""

import argparse
import contextlib
import os
import subprocess
import tempfile
from pathlib import Path

# Why: wheel runs the full suite; sdist runs smoke + every disk/ReFS/persistence module.
SDIST_DISK_TESTS = (
    "tests/test_attachment_files.py",
    "tests/test_attachments.py",
    "tests/test_communication_edges.py",
    "tests/test_modern_attachments.py",
    "tests/test_notification_bootstrap.py",
    "tests/test_notification_checkpoints.py",
    "tests/test_notification_modern.py",
    "tests/test_notification_persistence.py",
    "tests/test_notification_persistence_faults.py",
    "tests/test_notification_persistence_limits.py",
    "tests/test_notification_persistence_processes.py",
    "tests/test_notification_recovery.py",
    "tests/test_persistence.py",
    "tests/test_sending.py",
    "tests/test_storage_retention.py",
    "tests/test_windows_disk.py",
)


def run(*args: str, cwd: Path, env: dict[str, str]) -> None:
    subprocess.run(args, cwd=cwd, env=env, check=True)


def scratch_parent() -> str | None:
    """The system drive on Windows, which is NTFS; `--refs` tests the sdist on ReFS."""
    return os.environ.get("SystemDrive", "C:") + "\\" if os.name == "nt" else None


def filesystem(path: Path) -> str:
    import win32api

    return str(win32api.GetVolumeInformation(path.anchor)[4]).upper()


def qualify(
    directory: Path, python: str, dependencies: str, refs: Path | None = None
) -> None:
    repo = Path(__file__).resolve().parents[1]
    if os.name == "nt" and refs is None:
        raise SystemExit("Windows qualification needs --refs, a folder on ReFS")
    refs_filesystem = None if refs is None else filesystem(refs)
    if refs_filesystem not in (None, "REFS"):
        raise SystemExit(f"{refs} is on {refs_filesystem}, not ReFS")
    wheels, sdists = list(directory.glob("*.whl")), list(directory.glob("*.tar.gz"))
    if len(wheels) != 1 or len(sdists) != 1:
        raise ValueError("Qualification requires one wheel and one sdist")
    with tempfile.TemporaryDirectory(
        prefix="release-qualify-", dir=scratch_parent()
    ) as temporary:
        root = Path(temporary)
        requirements = root / "requirements.txt"
        environment = dict(os.environ, TMPDIR=str(root), TMP=str(root), TEMP=str(root))
        run(
            "uv",
            "export",
            "--quiet",
            "--locked",
            "--no-emit-project",
            "--format",
            "requirements-txt",
            "--output-file",
            str(requirements),
            cwd=repo,
            env=environment,
        )
        if dependencies == "latest":
            # Why: test tooling stays locked; the outside install needs its own window.
            import tomllib

            project = tomllib.loads((repo / "pyproject.toml").read_text())
            runtime = project["project"]["dependencies"]
            window = ["--exclude-newer", project["tool"]["uv"]["exclude-newer"]]
        else:
            runtime, window = [], []
        for artifact in wheels + sdists:
            venv = root / ("wheel" if artifact.suffix == ".whl" else "sdist")
            run("uv", "venv", str(venv), "--python", python, cwd=root, env=environment)
            executable = str(
                venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            )
            run(
                "uv",
                "pip",
                "install",
                "--python",
                executable,
                "--require-hashes",
                "--requirements",
                str(requirements),
                cwd=root,
                env=environment,
            )
            run(
                "uv",
                "pip",
                "install",
                "--python",
                executable,
                "--no-deps",
                str(artifact.resolve()),
                cwd=root,
                env=environment,
            )
            if runtime:
                run(
                    "uv",
                    "pip",
                    "install",
                    "--python",
                    executable,
                    "--upgrade",
                    "--refresh",
                    *window,
                    *runtime,
                    cwd=root,
                    env=environment,
                )
            run("uv", "pip", "check", "--python", executable, cwd=root, env=environment)
            environment.update(PYTHONPATH=str(repo), ARTIFACT_ENV=str(venv))
            run(
                executable,
                str(repo / "scripts/installed_smoke.py"),
                cwd=root,
                env=environment,
            )
            with contextlib.ExitStack() as stack:
                tests = dict(environment)
                if refs_filesystem is not None and artifact.suffix != ".whl":
                    scratch = stack.enter_context(
                        tempfile.TemporaryDirectory(prefix="release-qualify-", dir=refs)
                    )
                    tests.update(TMPDIR=scratch, TMP=scratch, TEMP=scratch)
                    tests["LIBRUS_TEST_FILESYSTEM"] = refs_filesystem
                elif os.name == "nt":
                    tests["LIBRUS_TEST_FILESYSTEM"] = "NTFS"
                targets = (
                    [str(repo / "tests")]
                    if artifact.suffix == ".whl"
                    else [str(repo / path) for path in SDIST_DISK_TESTS]
                )
                run(
                    executable,
                    "-m",
                    "pytest",
                    "-n",
                    "auto",
                    *targets,
                    "-q",
                    cwd=root,
                    env=tests,
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--python", default="3.14")
    parser.add_argument(
        "--dependencies", choices=("locked", "latest"), default="locked"
    )
    parser.add_argument(
        "--refs",
        type=Path,
        help="Windows: run the sdist tests with temporary folders in this ReFS folder",
    )
    args = parser.parse_args()
    qualify(args.directory.resolve(), args.python, args.dependencies, args.refs)
