# -------------------------
# Last Edited by: Amelia on 11/30/2026
# Tests the keyboard-based code fixer: caret-first reading, marked-spot clicks, user-click fallback, per-line proof, retries and undo. No network or real input.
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
    """A fake screen with a code editor that copies, pastes and undoes like a real one."""
    def __init__(self, lines, *, focus=None, spots=None, home_stops_at_indent=False, auto_indent=False,
                 lose_focus_after_paste=False):
        self.lines, self.focus = list(lines), focus
        self.spots = spots or {}          # (x, y) -> "editor" | "page" | "menu" | "link"
        self.home_stops, self.auto_indent = home_stops_at_indent, auto_indent
        self.lose_focus = lose_focus_after_paste
        self.caret, self.partial, self.history, self.calls = 0, False, [], []
    def hover_kind(self, a, f):
        kind = self.spots.get((a["x"], a["y"]))
        return {"editor": "text", "link": "hand"}.get(kind, "other") if self.spots.get("windows") else None
    def click_at(self, a, f):
        self.calls.append(("click", a["x"], a["y"]))
        self.focus = self.spots.get((a["x"], a["y"]), "page")
    def press(self, key):
        self.calls.append(("press", key))
    def collapse(self):
        self.caret = 0
    def copy_text(self, select_all=False, collapse=True):
        self.calls.append("copy_all" if select_all else "copy_line")
        if self.focus == "page":
            return "Run  Share  Settings\n1\n2\n3\n" + "\n".join(self.lines) + "\nOutput" if select_all else None
        if self.focus != "editor":
            return None
        if select_all:
            return "\n".join(self.lines)
        line = self.lines[self.caret]
        return (line.lstrip() if self.partial else line) or None
    def goto_line(self, n):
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
        if self.lose_focus:
            self.focus = None
    def undo(self):
        self.calls.append("undo")
        if self.history:
            self.lines = self.history.pop()


def run(editor, points=(), code_lines=MISREAD, ask_user=None):
    said = []
    plan = {"editor_points": list(points), "code_lines": code_lines}
    result = run_code_fix(plan, frame, editor, threading.Event(), announce=said.append, ask_user=ask_user)
    return result, said


def pastes(editor):
    return [c[1] for c in editor.calls if isinstance(c, tuple) and c[0] == "paste"]


def clicks(editor):
    return [c[1:] for c in editor.calls if isinstance(c, tuple) and c[0] == "click"]


def test_caret_already_in_code_needs_no_click_and_ignores_the_models_misread():
    editor = Editor(DAMAGED, focus="editor")
    result, said = run(editor)
    assert clicks(editor) == []
    assert pastes(editor) == ["def sum(a, b):", "    return (a + b)"]
    assert editor.lines[6:8] == DAMAGED[6:8]  # lines 7 and 8 were never touched
    assert "Line 4 is missing a colon" in said[0] and "line 7" not in said[0].lower()
    assert result.startswith("Fixed and confirmed") and "Python still reports" in result and "line 10" in result


def test_a_click_swallowed_by_a_leftover_popup_is_repeated_on_the_same_spot():
    class Swallows(Editor):
        swallowed = False
        def click_at(self, a, f):
            if not self.swallowed:
                self.swallowed = True
                self.calls.append(("click", a["x"], a["y"]))
                self.focus = None  # this click only closed the popup
                return
            super().click_at(a, f)
    editor = Swallows(DAMAGED, focus="page", spots={(300, 80): "editor"})
    result, _ = run(editor, points=[{"x": 300, "y": 80}])
    assert clicks(editor) == [(300, 80), (300, 80)]
    assert result.startswith("Fixed and confirmed") and editor.lines[3] == "def sum(a, b):"


def test_marked_spot_is_clicked_only_when_caret_is_elsewhere_and_bad_spots_are_survived():
    spots = {(150, 60): "menu", (200, 90): "page", (300, 80): "editor"}
    editor = Editor(DAMAGED, focus="page", spots=spots)
    result, _ = run(editor, points=[{"x": 150, "y": 60}, {"x": 200, "y": 90}, {"x": 300, "y": 80}])
    # A spot where nothing can be copied gets one more click, in case a popup swallowed the first.
    assert clicks(editor) == [(150, 60), (150, 60), (200, 90), (300, 80)]
    assert editor.calls.count(("press", "escape")) == 2
    assert result.startswith("Fixed and confirmed") and editor.lines[3] == "def sum(a, b):"


def test_on_windows_only_text_cursor_spots_are_clicked():
    spots = {"windows": True, (150, 60): "link", (200, 90): "page", (300, 80): "editor"}
    editor = Editor(DAMAGED, focus=None, spots=spots)
    result, _ = run(editor, points=[{"x": 150, "y": 60}, {"x": 200, "y": 90}, {"x": 300, "y": 80}])
    assert clicks(editor) == [(300, 80)] and result.startswith("Fixed and confirmed")


def test_user_click_fallback_works_without_any_marks_or_transcription():
    editor = Editor(DAMAGED, focus="page")
    asked = []
    def ask_user():
        asked.append(1)
        editor.focus = "editor"
        return True
    result, _ = run(editor, code_lines=[], ask_user=ask_user)
    assert asked == [1] and clicks(editor) == [] and result.startswith("Fixed and confirmed")


def test_page_text_is_never_accepted_and_nothing_changes():
    editor = Editor(DAMAGED, focus="page", spots={(300, 80): "page"})
    result, said = run(editor, points=[{"x": 300, "y": 80}], ask_user=lambda: False)
    assert pastes(editor) == [] and editor.lines == DAMAGED and not said
    assert result.startswith("Nothing changed") and "Click inside your code first" in result


def test_unexpected_editor_change_is_undone():
    editor = Editor(DAMAGED, focus="editor", auto_indent=True)
    result, _ = run(editor)
    assert editor.calls.count("undo") == 1 and editor.lines == DAMAGED
    assert result.startswith("Nothing kept") and "back to how it was" in result


def test_losing_the_editor_never_sends_undo_elsewhere():
    editor = Editor(DAMAGED, focus="editor", lose_focus_after_paste=True)
    result, _ = run(editor)
    assert "undo" not in editor.calls and len(pastes(editor)) == 1
    assert result.startswith("Stopped: Iris lost the code editor") and "Line 4 is now" in result


def test_home_key_that_stops_at_indentation_is_handled():
    code = ["class A:", "    def f(self)", "        return 1"]
    editor = Editor(code, focus="editor", home_stops_at_indent=True)
    result, _ = run(editor, code_lines=[{"line": i + 1, "text": t} for i, t in enumerate(code)])
    assert editor.lines == ["class A:", "    def f(self):", "        return 1"]
    assert result.startswith("Fixed and confirmed")


def test_clean_code_unsupported_errors_and_other_languages_change_nothing():
    clean = ["def f(a):", "    return a"]
    editor = Editor(clean, focus="editor")
    result, said = run(editor, code_lines=[{"line": 1, "text": clean[0]}, {"line": 2, "text": clean[1]}])
    assert pastes(editor) == [] and "no syntax errors" in result
    editor = Editor(["x = (1"], focus="editor")
    result, said = run(editor, code_lines=[{"line": 1, "text": "x = (1"}])
    assert pastes(editor) == [] and "did not guess" in result and "Python reports" in said[0]
    js = ["function f(x) {", "  if (x)", "    return 1;", "}"]
    editor = Editor(js, focus="editor")
    result, said = run(editor, code_lines=[{"line": i + 1, "text": t} for i, t in enumerate(js)])
    assert pastes(editor) == [] and "Python-only" in result


def test_stop_reports_what_was_already_changed():
    from src.computer_use import PointerTaken
    editor = Editor(DAMAGED, focus="editor")
    real = editor.execute
    def execute(a, f):
        real(a, f)
        raise PointerTaken()
    editor.execute = execute
    result, _ = run(editor)
    assert result.startswith("Stopped: you moved the mouse") and "Check the editor" in result
    assert editor.lines[3] == "def sum(a, b):" and editor.lines[4] == "return (a + b)"


def test_dropped_keystrokes_are_retried_instead_of_failing():
    editor = Editor(DAMAGED, focus="editor")
    real_copy, real_execute = editor.copy_text, editor.execute
    state = {"copies": 0, "pastes": 0}
    def copy_text(select_all=False, collapse=True):
        if not select_all:
            state["copies"] += 1
            if state["copies"] in (2, 5):  # a selection keystroke was lost: nothing selected
                return None
        return real_copy(select_all, collapse)
    def execute(a, f):
        state["pastes"] += 1
        if state["pastes"] == 1:  # the first paste keystroke was lost
            editor.calls.append("dropped paste")
            return
        real_execute(a, f)
    editor.copy_text, editor.execute = copy_text, execute
    result, _ = run(editor)
    assert result.startswith("Fixed and confirmed") and "undo" not in editor.calls
    assert editor.lines[3:5] == ["def sum(a, b):", "    return (a + b)"]


def test_backend_copy_restores_clipboard_and_detects_failed_copy(monkeypatch):
    monkeypatch.setattr("src.computer_use.sys.platform", "win32")
    store = {"v": "user clipboard"}
    keys = []
    clip = SimpleNamespace(paste=lambda: store["v"], copy=lambda v: store.update(v=v))
    def hotkey(*k):
        keys.append(k)
        if k == ("ctrl", "c"):
            store["v"] = "line1\r\nline2"
    stop = threading.Event()
    backend = InputBackend(stop, gui=SimpleNamespace(hotkey=hotkey), clipboard=clip)
    backend.wait = lambda seconds: None
    assert backend.copy_text(select_all=True) == "line1\nline2"
    assert keys == [("ctrl", "a"), ("ctrl", "c"), ("ctrl", "home")] and store["v"] == "user clipboard"
    keys.clear()
    assert backend.copy_text(select_all=True, collapse=False) == "line1\nline2" and ("ctrl", "home") not in keys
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
