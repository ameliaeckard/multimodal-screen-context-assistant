"""Exercise the real WinForms fixture and production UIA backend without an API key."""
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from src.computer_use import resolve_catalog_plan
from src.execution_result import execute_reviewed, prepare_review
from src.window_actions import configure_windows_dpi, read_control_catalog


@pytest.mark.skipif(sys.platform != "win32", reason="Requires a Windows desktop and WinForms")
def test_native_directory_repair():
    configure_windows_dpi()
    import win32api
    import win32gui
    from pywinauto import Desktop

    script = Path(__file__).resolve().parents[1] / "tools" / "demo_native.ps1"
    process = subprocess.Popen(["powershell.exe", "-NoProfile", "-STA", "-File", str(script),
                                "-Scenario", "directory"])
    try:
        window = Desktop(backend="win32").window(
            process=process.pid, title="Controlled configuration demonstration")
        window.wait("visible enabled", timeout=30)
        hwnd = window.handle
        target = {"hwnd": hwnd, "pid": process.pid, "rect": win32gui.GetWindowRect(hwnd),
                  "title": window.window_text()}
        size = (win32api.GetSystemMetrics(0), win32api.GetSystemMetrics(1))

        def status_text():
            return [child.window_text() for child in window.children()]

        assert any("Invalid directory" in value for value in status_text())

        def repair():
            catalog = read_control_catalog(target, size, size)
            field, = [row for row in catalog if row["binding"]["name"] == "Output directory"
                      and row["binding"]["type"] == "Edit"]
            raw = {"steps": [{"kind": "click", "control_id": field["id"]},
                             {"kind": "key", "key": "ctrl+a"},
                             {"kind": "type", "text": "demo:/output"}]}
            plan = resolve_catalog_plan(raw, catalog, *size)
            reviewed = prepare_review(dict(plan, target=target, capture_size=size, logical_size=size))
            assert reviewed["steps"], reviewed.get("uncertainty")
            outcome = execute_reviewed(reviewed, stop=threading.Event())
            assert outcome["completed_steps"] == 3, outcome["failure_reason"]

        with ThreadPoolExecutor(max_workers=1) as pool:
            pool.submit(repair).result()
        deadline = time.monotonic() + 5
        while "READY: configuration is valid." not in status_text() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert "READY: configuration is valid." in status_text()
    finally:
        process.terminate()
        process.wait(timeout=10)
