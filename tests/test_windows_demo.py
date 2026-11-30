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


@pytest.fixture
def native_window():
    if sys.platform != "win32":
        pytest.skip("Requires a Windows desktop and WinForms")
    configure_windows_dpi()
    from pywinauto import Desktop

    script = Path(__file__).resolve().parents[1] / "tools" / "demo_native.ps1"
    process = subprocess.Popen(["powershell.exe", "-NoProfile", "-STA", "-File", str(script),
                                "-Scenario", "directory"])
    try:
        window = Desktop(backend="win32").window(
            process=process.pid, title="Controlled configuration demonstration")
        window.wait("visible enabled", timeout=30)
        yield window
    finally:
        process.terminate()
        process.wait(timeout=10)


def test_native_directory_repair(native_window):
    import win32api
    import win32gui
    window = native_window
    hwnd = window.handle
    target = {"hwnd": hwnd, "pid": window.process_id(), "rect": win32gui.GetWindowRect(hwnd),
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


@pytest.mark.skipif(sys.platform != "win32", reason="Requires a Windows browser")
@pytest.mark.parametrize("channel", ["msedge", "chrome"])
def test_browser_form_repair(channel):
    """Browser automation supplies the fixture and an independent DOM assertion only."""
    import uuid
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright
    import win32api
    import win32gui
    import win32process

    configure_windows_dpi()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=channel, headless=False,
                                     ignore_default_args=["--force-renderer-accessibility"])
        try:
            page = browser.new_page(viewport={"width": 800, "height": 600})
            page.goto((Path(__file__).resolve().parents[1] / "tools/demo_form.html").as_uri())
            page.locator("#bad-directory").click()
            page.locator("#project").fill("")
            page.locator("#directory").scroll_into_view_if_needed()
            assert "Invalid output directory" in page.locator("#state").inner_text()
            title = "Iris form test " + uuid.uuid4().hex
            page.evaluate("title => document.title = title", title)
            from pywinauto import Desktop
            window = Desktop(backend="win32").window(title_re=title + ".*")
            window.wait("visible enabled", timeout=15)
            hwnd = window.handle
            target = {"hwnd": hwnd, "pid": win32process.GetWindowThreadProcessId(hwnd)[1],
                      "title": window.window_text(), "rect": win32gui.GetWindowRect(hwnd)}
            size = (win32api.GetSystemMetrics(0), win32api.GetSystemMetrics(1))

            def repair():
                catalog = read_control_catalog(target, size, size)
                field, = [row for row in catalog if row["binding"]["type"] == "Edit"
                          and row["binding"]["name"].startswith("Output directory")]
                project, = [row for row in catalog if row["binding"]["type"] == "Edit"
                            and row["binding"]["name"].startswith("Project name")]
                raw = {"steps": [{"kind": "click", "control_id": project["id"]},
                                 {"kind": "type", "text": "Form regression"},
                                 {"kind": "replace", "control_id": field["id"], "text": "demo:/output"}]}
                plan = resolve_catalog_plan(raw, catalog, *size)
                reviewed = prepare_review(dict(plan, target=target, capture_size=size, logical_size=size))
                assert reviewed["steps"], reviewed.get("uncertainty")
                outcome = execute_reviewed(reviewed, stop=threading.Event())
                assert outcome["completed_steps"] == 6, outcome["failure_reason"]

            with ThreadPoolExecutor(max_workers=1) as pool:
                pool.submit(repair).result()
            assert page.locator("#project").input_value() == "Form regression"
            assert page.locator("#directory").input_value() == "demo:/output"
            assert page.locator("#state").inner_text() == "READY: configuration is valid."
        finally:
            browser.close()


def test_typed_request_opens_review_and_repairs_form(native_window, monkeypatch):
    """Real Tk, screen capture and WinForms UIA, with deterministic model replies."""
    import json
    import tkinter as tk
    from types import SimpleNamespace
    import desktop
    import openai

    stages = []

    def completion(**request):
        prompt, user = request["messages"]
        assert any(item["type"] == "image_url" for item in user["content"])
        if "Verify the visible outcome" in prompt["content"]:
            stages.append("verify")
            reply = {"verdict": "confirmed", "evidence": "Synthetic verifier response"}
        elif "control_id" in prompt["content"]:
            stages.append("plan")
            inventory = next(item["text"] for item in user["content"]
                             if item.get("text", "").startswith("Read-only target control inventory"))
            rows = json.loads(inventory.split(": ", 1)[1])
            field, = [row for row in rows if row["name"] == "Output directory" and row["type"] == "Edit"]
            reply = {"summary": "Repair directory", "expected_outcome": "Valid configuration",
                     "steps": [{"kind": "replace", "control_id": field["id"], "text": "demo:/output"}]}
        else:
            stages.append("diagnose")
            reply = {"status": "issue", "evidence": "Invalid output directory",
                     "fix": "Use demo:/output", "application": "Configuration playground"}
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(reply)))])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=completion)),
                             audio=SimpleNamespace(transcriptions=None))
    monkeypatch.setattr(openai, "OpenAI", lambda **kwargs: client)
    root = tk.Tk()
    agent = desktop.DesktopAgent(root)

    def until(predicate):
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline:
            root.update()
            if predicate():
                return
            time.sleep(0.02)
        pytest.fail("Desktop transition timed out: " + agent.status.get())

    try:
        root.update()
        native_window.set_focus()
        agent.api_key.set("fixture")
        agent.consent.set(True)
        agent._consent_changed()
        agent.query_text.set("Fix the invalid output directory")
        agent.ask_at_cursor()
        until(lambda: agent.review_dialog is not None and agent.review_dialog.winfo_viewable())
        assert agent.pending_plan, agent.status.get()
        assert stages == ["diagnose", "plan"]
        assert any("Invalid directory" in child.window_text() for child in native_window.children())
        agent.approve_review()
        until(lambda: agent.last_execution is not None and not agent.execution_active)
        assert agent.last_execution["status"] == "success", agent.last_execution["failure_reason"]
        assert stages == ["diagnose", "plan", "verify"]
        assert "READY: configuration is valid." in [child.window_text() for child in native_window.children()]
    finally:
        agent.close()


@pytest.mark.skipif(sys.platform != "win32", reason="Requires Windows UI Automation and headed Edge")
def test_ace_editor_patch_through_real_controls(tmp_path):
    import os
    from playwright.sync_api import sync_playwright
    from pywinauto import Desktop
    import win32api
    import win32gui

    ace = os.getenv("IRIS_TEST_ACE_JS")
    if not ace:
        pytest.skip("Set IRIS_TEST_ACE_JS to the ace-builds src-min-noconflict/ace.js fixture")
    html = tmp_path / "editor.html"
    html.write_text('<title>Iris Ace fixture</title><div id="source" style="height:400px;width:55%"></div>')
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=False)
        try:
            page = browser.new_page()
            page.goto(html.as_uri())
            page.add_script_tag(path=ace)
            original = "def calculate(a, b):\n    return a + b\n\nprint(calculate(3, 4))"
            page.evaluate("source => ace.edit('source').setValue(source, -1)", original)
            script = Path(__file__).resolve().parents[1] / "browser/iris-editor/editor.js"
            page.evaluate(script.read_text())
            window = Desktop(backend="win32").window(title_re="Iris Ace fixture.*")
            window.wait("visible enabled", timeout=15)
            target = {"hwnd": window.handle, "pid": window.process_id(), "title": window.window_text(),
                      "rect": win32gui.GetWindowRect(window.handle)}
            size = (win32api.GetSystemMetrics(0), win32api.GetSystemMetrics(1))

            def repair():
                catalog = read_control_catalog(target, size, size)
                ids = {row["binding"]["name"]: row["id"] for row in catalog}
                raw = {"steps": [
                    {"kind": "click", "control_id": ids["Find exact code"]},
                    {"kind": "type", "text": "def calculate(a, b):\n    return a + b"},
                    {"kind": "type", "control_id": ids["Replacement code"],
                     "text": "def calculate(a, b):\n    return a * b"},
                    {"kind": "click", "control_id": ids["Apply code replacement"]}]}
                plan = resolve_catalog_plan(raw, catalog, *size)
                reviewed = prepare_review(dict(plan, target=target, capture_size=size, logical_size=size))
                assert reviewed["steps"], reviewed.get("uncertainty")
                result = execute_reviewed(reviewed, stop=threading.Event())
                assert result["completed_steps"] == 7, result["failure_reason"]

            with ThreadPoolExecutor(max_workers=1) as pool:
                pool.submit(repair).result()
            page.wait_for_function("ace.edit('source').getValue().includes('return a * b')")
            assert page.evaluate("ace.edit('source').getValue()") == original.replace("a + b", "a * b")
        finally:
            browser.close()


@pytest.mark.skipif(sys.platform != "win32", reason="Requires a Windows desktop and Chrome")
def test_form_builder_reselects_window_and_reviews_new_option(tmp_path, monkeypatch):
    import json
    import tkinter as tk
    from types import SimpleNamespace
    import openai
    import desktop
    from playwright.sync_api import sync_playwright
    from pywinauto import Desktop

    page_file = tmp_path / "builder.html"
    page_file.write_text("""<title>Iris form builder fixture</title>
    <label>Question<input></label><label>First choice<input></label>
    <button onclick="this.hidden=true;document.querySelector('#more').hidden=false">Add option</button>
    <label id="more" hidden>Second choice<input></label>""")
    request_text = "Create an age question with options Under 18 and 18 or older"
    proposals = 0

    def completion(**kwargs):
        nonlocal proposals
        system, user = kwargs["messages"]
        if "Verify the visible outcome" in system["content"]:
            response = {"verdict": "confirmed", "evidence": "Fixture confirms stage outcome"}
        else:
            assert request_text in user["content"][0]["text"]
            rows = next(item["text"].split(": ", 1)[1] for item in user["content"]
                        if item.get("text", "").startswith("Read-only target control inventory"))
            ids = {row["name"]: row["id"] for row in json.loads(rows)}
            def put(label, text):
                return {"kind": "replace", "control_id": ids[label], "text": text}
            proposals += 1
            if proposals == 1:
                actions = [put("First choice", "Under 18"), put("First choice", "18 or older")]
            elif proposals == 2:
                assert "Second choice" not in ids
                actions = [put("Question", "What is your age group?"), put("First choice", "Under 18"),
                           {"kind": "click", "control_id": ids["Add option"]}]
            else:
                actions = [put("Second choice", "18 or older")]
            response = {"summary": "Edit the form", "expected_outcome": "Second field visible" if proposals < 3 else "Options complete",
                        "remaining_work": "Fill the second choice" if proposals < 3 else "", "steps": actions}
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(response)))])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=completion)),
                             audio=SimpleNamespace(transcriptions=None))
    monkeypatch.setattr(openai, "OpenAI", lambda **kwargs: client)
    desktop.configure_windows_dpi()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=False)
        page = browser.new_page()
        page.goto(page_file.as_uri())
        window = Desktop(backend="win32").window(title_re="Iris form builder fixture.*")
        window.wait("visible enabled", timeout=15)
        root = tk.Tk()
        agent = desktop.DesktopAgent(root)
        def until(predicate):
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                root.update()
                if predicate():
                    return
                time.sleep(0.02)
            pytest.fail("Transition timed out: " + agent.status.get())
        try:
            root.update()
            agent.api_key.set("fixture")
            agent.consent.set(True)
            agent._consent_changed()
            agent.last_result = {"workspace": "0:0", "user_question": request_text}
            window.set_focus()
            agent.propose_plan()
            until(lambda: agent.review_dialog is not None)
            assert agent.pending_plan is None and proposals == 0
            agent._select_target_for_review()
            window.set_focus()
            until(lambda: agent.pending_plan is not None)
            assert proposals == 2 and page.locator("#more").is_hidden()
            agent.approve_review()
            until(lambda: agent.pending_plan is not None)
            assert proposals == 3
            assert page.get_by_label("First choice").input_value() == "Under 18"
            assert page.get_by_label("Second choice").input_value() == ""
            agent.approve_review()
            until(lambda: not agent.execution_active)
            assert agent.last_execution["status"] == "success"
            assert page.get_by_label("Question").input_value() == "What is your age group?"
            assert page.get_by_label("Second choice").input_value() == "18 or older"
        finally:
            agent.close()
            browser.close()
