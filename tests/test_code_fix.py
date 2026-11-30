# -------------------------
# Last Edited by: Amelia on 11/30/2026
# Tests the keyboard-based code fixer: one zoom-checked editor click, line navigation, selection check, menu recovery and re-check. No network or real input.
# -------------------------
import threading
from io import BytesIO
from types import SimpleNamespace
from PIL import Image, ImageDraw
from src.computer_use import InputBackend, ScreenFrame, run_agent
from src.code_fix import run_code_fix

EDITS = [{"line": 4, "old_text": "def sum(a, b)", "text": "def sum(a, b):"},
         {"line": 5, "old_text": "return (a + b)", "text": "    return (a + b)"}]


def frame(menu=False):
    image = Image.new("RGB", (400, 300), "white")
    if menu:
        ImageDraw.Draw(image).rectangle((100, 100, 300, 260), fill="black")
    buf = BytesIO()
    image.save(buf, format="PNG")
    return ScreenFrame(buf.getvalue(), 400, 300, 800, 600)


class Backend:
    def __init__(self, calls, screen):
        self.calls, self.screen = calls, screen
    def click_at(self, a, f):
        self.calls.append(("click", a["x"], a["y"]))
        if self.screen.get("menu_on_click") == (a["x"], a["y"]):
            self.screen["menu"] = True
    def press(self, key):
        self.calls.append(("press", key))
        self.screen["menu"] = False
    def goto_line(self, n):
        self.calls.append(("goto", n))
    def select_line(self):
        self.calls.append("select")
    def execute(self, a, f):
        self.calls.append(("paste", a["text"]))


def review_factory(calls, selection=lambda a: "ready"):
    def review(stage, a, before, after):
        calls.append(stage)
        if stage == "ground":
            return {"status": "ready", "risk": "normal", "reason": "Editor text area", "x": a["x"] + 2, "y": a["y"]}
        if stage == "selection":
            return {"status": selection(a), "risk": "normal", "reason": "Exactly the line is selected"}
        return {"status": "verified", "reason": "Line now reads " + a["text"]}
    return review


def run(plan, calls, screen, review=None, replan=None):
    backend = Backend(calls, screen)
    capture = lambda: frame(screen.get("menu", False))
    return run_code_fix(plan, capture, backend, review or review_factory(calls), threading.Event(),
                        replan=replan)


def test_fix_uses_one_click_then_keyboard_line_navigation_and_rechecks():
    calls, checks = [], []
    def replan(f):
        checks.append(f)
        return {"edits": [], "remaining": ""}
    plan = {"edits": EDITS, "editor_points": [{"x": 200, "y": 80}]}
    result = run(plan, calls, {}, replan=replan)
    assert calls[:8] == ["ground", ("click", 202, 80), ("goto", 4), "select", "selection",
                         ("paste", "def sum(a, b):"), "verify", "ground"]
    assert ("goto", 5) in calls and ("paste", "    return (a + b)") in calls
    assert len(checks) == 1 and "no syntax errors" in result


def test_menu_opened_by_click_is_closed_and_next_point_is_used():
    calls = []
    screen = {"menu_on_click": (152, 60)}
    plan = {"edits": EDITS[:1], "editor_points": [{"x": 150, "y": 60}, {"x": 250, "y": 120}]}
    result = run(plan, calls, screen)
    assert calls[:4] == ["ground", ("click", 152, 60), ("press", "escape"), "ground"]
    assert ("click", 252, 120) in calls and ("paste", "def sum(a, b):") in calls
    assert result.startswith("Line 4")


def test_wrong_selection_never_pastes_and_explains():
    calls = []
    plan = {"edits": EDITS[:1], "editor_points": [{"x": 150, "y": 60}, {"x": 250, "y": 120}]}
    result = run(plan, calls, {}, review=review_factory(calls, selection=lambda a: "blocked"))
    assert not any(isinstance(c, tuple) and c[0] == "paste" for c in calls)
    assert "Stopped on line 4" in result and "selection check" in result


def test_recheck_finds_error_revealed_by_first_fix():
    calls, rounds = [], iter([{"edits": [EDITS[1]], "remaining": "", "editor_points": []},
                              {"edits": [], "remaining": ""}])
    result = run({"edits": EDITS[:1], "editor_points": [{"x": 200, "y": 80}]}, calls, {},
                 replan=lambda f: next(rounds))
    assert [c for c in calls if isinstance(c, tuple) and c[0] == "paste"] == [
        ("paste", "def sum(a, b):"), ("paste", "    return (a + b)")]
    assert "Line 5" in result and "no syntax errors" in result


def test_goto_line_uses_ctrl_home_then_down(monkeypatch):
    calls = []
    gui = SimpleNamespace(hotkey=lambda *a: calls.append(a), press=lambda k, **kw: calls.append((k, kw.get("presses", 1))))
    monkeypatch.setattr("src.computer_use.sys.platform", "win32")
    InputBackend(threading.Event(), gui=gui, clipboard=SimpleNamespace()).goto_line(25)
    assert calls == [("ctrl", "home"), ("down", 20), ("down", 4)]


def test_agent_presses_escape_when_failed_click_opened_a_menu():
    screen, calls, notes = {"menu": False}, [], []
    replies = iter(['{"action":"click","x":100,"y":100,"reason":"r","risk":"normal","target":"t","expected":"e"}',
                    '{"action":"done","reason":"r","risk":"normal","target":"t","expected":"e"}'])
    def choose(f, h, c):
        notes.append(c)
        return next(replies)
    def review(stage, a, before, after):
        if stage == "ground":
            return {"status": "ready", "risk": "normal", "reason": "ok", "x": 100, "y": 100}
        return {"status": "failed" if stage == "verify" else "verified", "reason": "A menu opened"}
    class B:
        def execute(self, a, f):
            screen["menu"] = True
        def press(self, key):
            calls.append(key)
            screen["menu"] = False
    run_agent("t", lambda: frame(screen["menu"]), choose, B(), lambda a: True, threading.Event(), review=review)
    assert calls == ["escape"] and "pressed Escape" in notes[1]
