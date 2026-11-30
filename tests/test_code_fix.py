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

DAMAGED = ["", "# Online Python - IDE, Editor, Compiler, Interpreter", "", "def sum(a, b)", "return (a + b)", "",
           "a = int(input('Enter 1st number: '))", "b = int(input('Enter 2nd number: '))", "",
           "print(f'Sum of {a} and {})b} is {sum(a, b)}')", ")"]
# What gpt-4o "saw": it dropped closing parentheses on lines 7 and 8.
MISREAD = [{"line": i + 1, "text": t} for i, t in enumerate(DAMAGED)]
MISREAD[6] = {"line": 7, "text": "a = int(input('Enter 1st number: ')"}
MISREAD[7] = {"line": 8, "text": "b = int(input('Enter 2nd number: ')"}


def frame(menu=False):
    image = Image.new("RGB", (400, 300), "white")
    if menu:
        ImageDraw.Draw(image).rectangle((100, 100, 300, 260), fill="black")
    buf = BytesIO()
    image.save(buf, format="PNG")
    return ScreenFrame(buf.getvalue(), 400, 300, 800, 600)


class Editor:
    """A fake code editor with real copy, paste and undo behavior."""
    def __init__(self, lines, *, menu_at=None, page_at=None, home_stops_at_indent=False, auto_indent=False):
        self.lines, self.menu_at, self.page_at = list(lines), menu_at, page_at
        self.home_stops, self.auto_indent = home_stops_at_indent, auto_indent
        self.focus, self.menu, self.caret, self.partial = None, False, 0, False
        self.history, self.calls = [], []
    def click_at(self, a, f):
        self.calls.append(("click", a["x"], a["y"]))
        point = (a["x"], a["y"])
        self.menu = point == self.menu_at
        self.focus = None if self.menu else ("page" if point == self.page_at else "editor")
    def press(self, key):
        self.calls.append(("press", key))
        self.menu = False
    def copy_text(self, select_all=False):
        self.calls.append("copy_all" if select_all else "copy_line")
        if self.focus == "page":
            return "Run  Share  Settings\n" + "\n".join(self.lines) + "\nOutput"
        if self.focus != "editor":
            return None
        if select_all:
            self.caret = 0
            return "\n".join(self.lines)
        line = self.lines[self.caret]
        return line.lstrip() if self.partial else line
    def goto_line(self, n):
        self.calls.append(("goto", n))
        self.caret = n - 1
    def select_line(self):
        self.partial = self.home_stops and self.lines[self.caret] != self.lines[self.caret].lstrip()
    def execute(self, a, f):
        self.calls.append(("paste", a["text"]))
        self.history.append(list(self.lines))
        old = self.lines[self.caret]
        text = a["text"]
        if self.partial:
            text = old[:len(old) - len(old.lstrip())] + text
        if self.auto_indent:
            text = "  " + text
        self.lines[self.caret] = text
    def undo(self):
        self.calls.append("undo")
        if self.history:
            self.lines = self.history.pop()


def review(stage, a, before, after):
    return {"status": "ready", "risk": "normal", "reason": "Editor text area", "x": a["x"], "y": a["y"]}


def run(editor, points=({"x": 300, "y": 80},), code_lines=MISREAD):
    said = []
    plan = {"editor_points": list(points), "code_lines": code_lines}
    result = run_code_fix(plan, lambda: frame(editor.menu), editor, review, threading.Event(), announce=said.append)
    return result, said


def pastes(editor):
    return [c[1] for c in editor.calls if isinstance(c, tuple) and c[0] == "paste"]


def test_exact_copied_code_beats_misread_and_never_types_guesses():
    editor = Editor(DAMAGED)
    result, said = run(editor)
    assert pastes(editor) == ["def sum(a, b):", "    return (a + b)"]
    assert editor.lines[3:5] == ["def sum(a, b):", "    return (a + b)"]
    assert editor.lines[6:8] == DAMAGED[6:8]  # lines 7 and 8 were never touched
    assert said and "Line 4 is missing a colon" in said[0] and "line 7" not in said[0].lower()
    assert result.startswith("Fixed and confirmed") and "Python still reports" in result and "line 10" in result


def test_copy_from_the_web_page_is_rejected_and_nothing_changes():
    editor = Editor(DAMAGED, page_at=(300, 80))
    result, said = run(editor)
    assert pastes(editor) == [] and editor.lines == DAMAGED and not said
    assert result.startswith("Nothing changed") and "did not match" in result


def test_menu_opened_by_click_is_closed_and_next_spot_is_used():
    editor = Editor(DAMAGED, menu_at=(150, 60))
    result, _ = run(editor, points=({"x": 150, "y": 60}, {"x": 300, "y": 80}))
    assert editor.calls[:3] == [("click", 150, 60), ("press", "escape"), ("click", 300, 80)]
    assert result.startswith("Fixed and confirmed")


def test_unexpected_editor_change_is_undone():
    editor = Editor(DAMAGED, auto_indent=True)
    result, _ = run(editor)
    assert editor.calls.count("undo") == 2 and editor.lines == DAMAGED
    assert result.startswith("Nothing kept") and "back to how it was" in result


def test_home_key_that_stops_at_indentation_is_handled():
    code = ["class A:", "    def f(self)", "        return 1"]
    editor = Editor(code, home_stops_at_indent=True)
    result, _ = run(editor, code_lines=[{"line": i + 1, "text": t} for i, t in enumerate(code)])
    assert editor.lines == ["class A:", "    def f(self):", "        return 1"]
    assert result.startswith("Fixed and confirmed")


def test_clean_code_and_unsupported_errors_change_nothing():
    clean = ["def f(a):", "    return a"]
    editor = Editor(clean)
    result, said = run(editor, code_lines=[{"line": 1, "text": clean[0]}, {"line": 2, "text": clean[1]}])
    assert pastes(editor) == [] and "no syntax errors" in result
    broken = ["x = (1"]
    editor = Editor(broken)
    result, said = run(editor, code_lines=[{"line": 1, "text": "x = (1"}])
    assert pastes(editor) == [] and "did not guess" in result and "Python reports" in said[0]


def test_backend_copy_restores_clipboard_and_detects_failed_copy(monkeypatch):
    monkeypatch.setattr("src.computer_use.sys.platform", "win32")
    store = {"v": "user clipboard"}
    keys = []
    clip = SimpleNamespace(paste=lambda: store["v"], copy=lambda v: store.update(v=v))
    def hotkey(*k):
        keys.append(k)
        if k == ("ctrl", "c"):
            store["v"] = "line1\r\nline2"
    backend = InputBackend(threading.Event(), gui=SimpleNamespace(hotkey=hotkey), clipboard=clip)
    assert backend.copy_text(select_all=True) == "line1\nline2"
    assert keys == [("ctrl", "a"), ("ctrl", "c"), ("ctrl", "home")] and store["v"] == "user clipboard"
    backend.gui = SimpleNamespace(hotkey=lambda *k: None)
    assert backend.copy_text() is None and store["v"] == "user clipboard"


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
