from __future__ import annotations

import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest
from app.core import watchdog

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _spawn_sleeper(seconds: float) -> subprocess.Popen[bytes]:
    return subprocess.Popen(  # noqa: S603 - fixed argv, no shell
        [sys.executable, "-c", f"import time; time.sleep({seconds})"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def test_process_exists_for_current_process() -> None:
    assert watchdog.process_exists(os.getpid()) is True


def test_process_exists_is_false_for_unknown_pid() -> None:
    child = _spawn_sleeper(30)
    try:
        pid = child.pid
    finally:
        child.kill()
        child.wait(timeout=10)
    assert watchdog.process_exists(pid) is False


def test_watchdog_is_disabled_without_parent_pid() -> None:
    assert watchdog.start_parent_watchdog(None) is None
    assert watchdog.start_parent_watchdog(0) is None


def test_watchdog_calls_exit_when_parent_disappears(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(watchdog, "process_exists", lambda _pid: False)
    fired = threading.Event()

    watchdog.start_parent_watchdog(
        12345, interval_seconds=0.01, exit_process=lambda code: fired.set()
    )

    assert fired.wait(timeout=5) is True


def test_watchdog_exits_the_real_process_when_parent_dies() -> None:
    parent = _spawn_sleeper(30)
    script = (
        "import sys, time\n"
        "from app.core.watchdog import start_parent_watchdog\n"
        "start_parent_watchdog(int(sys.argv[1]), interval_seconds=0.1)\n"
        "time.sleep(60)\n"
    )
    child = subprocess.Popen(  # noqa: S603 - fixed argv, no shell
        [sys.executable, "-c", script, str(parent.pid)],
        cwd=BACKEND_DIR,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        parent.kill()
        parent.wait(timeout=10)
        assert child.wait(timeout=15) == 0
    finally:
        if child.poll() is None:
            child.kill()
            child.wait(timeout=10)
        if parent.poll() is None:
            parent.kill()
            parent.wait(timeout=10)
