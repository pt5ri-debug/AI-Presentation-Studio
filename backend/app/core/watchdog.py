"""Shut the backend down when its desktop parent process disappears.

Electron spawns this process as a child. If the shell crashes, is force-killed
or the machine logs out abruptly, ``before-quit`` never runs and the backend
would keep the port and the SQLite database open. The watchdog polls the parent
PID and terminates the process once it is gone.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from collections.abc import Callable

logger = logging.getLogger("aps.watchdog")

DEFAULT_INTERVAL_SECONDS = 2.0

STILL_ACTIVE = 259
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


def process_exists(pid: int) -> bool:
    """Return ``True`` while ``pid`` refers to a live process."""
    if pid <= 0:
        return False
    if os.name == "nt":
        return _windows_process_exists(pid)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        # The process exists but belongs to another user.
        return True
    except OSError:
        return False
    return True


def _windows_process_exists(pid: int) -> bool:
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return False
    try:
        exit_code = wintypes.DWORD()
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
            return False
        return exit_code.value == STILL_ACTIVE
    finally:
        kernel32.CloseHandle(handle)


def start_parent_watchdog(
    parent_pid: int | None,
    *,
    interval_seconds: float = DEFAULT_INTERVAL_SECONDS,
    exit_process: Callable[[int], None] | None = None,
) -> threading.Thread | None:
    """Start a daemon thread that exits the process once ``parent_pid`` is gone."""
    if not parent_pid:
        return None

    terminate = exit_process or os._exit

    def watch() -> None:
        while process_exists(parent_pid):
            time.sleep(interval_seconds)
        logger.warning(
            "desktop parent %s is gone; shutting down",
            parent_pid,
            extra={"event": "parent_exit"},
        )
        logging.shutdown()
        terminate(0)

    thread = threading.Thread(target=watch, name="aps-parent-watchdog", daemon=True)
    thread.start()
    return thread
