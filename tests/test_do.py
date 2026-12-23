"""Exercise lab initialization without Docker or real account data."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.fixture
def runner(tmp_path: Path) -> tuple[Path, dict[str, str]]:
    root = tmp_path / "checkout with spaces"
    (root / "development").mkdir(parents=True)
    shutil.copyfile(Path(__file__).resolve().parents[1] / "do", root / "do")
    (root / "development/configuration.yaml").write_text("homeassistant:\n")
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    docker = fake_bin / "docker"
    docker.write_text(
        '#!/usr/bin/env bash\nprintf "%s\\n" "$*" >> "$DO_DOCKER_LOG"\n'
        'if [[ "$*" == *"up -d"* ]]; then exit "${DO_UP_EXIT:-0}"; fi\n'
    )
    docker.chmod(0o755)
    env = {
        **os.environ,
        "PATH": f"{fake_bin}:{os.environ['PATH']}",
        "DO_DOCKER_LOG": str(tmp_path / "docker.log"),
    }
    return root, env


def invoke(runner: tuple[Path, dict[str, str]], *args: str) -> subprocess.CompletedProcess:
    root, env = runner
    return subprocess.run(
        ["bash", str(root / "do"), *args],
        cwd=root.parent,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_dev_initializes_once_and_preserves_existing_config(runner) -> None:
    root, env = runner
    assert invoke(runner, "dev").returncode == 0
    config = root / "development/private/config/configuration.yaml"
    assert config.read_text() == "homeassistant:\n"
    assert config.stat().st_mode & 0o077 == 0
    config.write_text("existing custom configuration\n")
    assert invoke(runner, "dev").returncode == 0
    assert config.read_text() == "existing custom configuration\n"
    assert "up -d" in Path(env["DO_DOCKER_LOG"]).read_text()


def test_failed_container_start_returns_failure(runner) -> None:
    runner[1]["DO_UP_EXIT"] = "7"
    result = invoke(runner, "dev")
    assert result.returncode == 7
    assert "Home Assistant lab:" not in result.stdout


def test_stop_keeps_private_state(runner) -> None:
    root, env = runner
    state = root / "development/private/config/state"
    state.parent.mkdir(parents=True)
    state.write_text("preserve me")
    assert invoke(runner, "stop").returncode == 0
    assert state.read_text() == "preserve me"
    assert " stop" in Path(env["DO_DOCKER_LOG"]).read_text()


def test_help_and_unknown_command_do_not_call_docker(runner) -> None:
    assert invoke(runner, "help").returncode == 0
    assert invoke(runner, "unknown").returncode == 2
    assert not Path(runner[1]["DO_DOCKER_LOG"]).exists()
