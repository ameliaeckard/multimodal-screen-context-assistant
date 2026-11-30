# -------------------------
# Last Edited by: Amelia on 11/30/2026
# Fixes Python syntax errors from the editor's EXACT text. Iris copies the code (using the caret already in the editor, a planner-marked spot, or one click from the user), proves by keyboard that it is in the right editor, lets Python's parser decide the edits, checks each line by copying it before pasting, and confirms the final text exactly. Anything unexpected is undone.
# -------------------------
from __future__ import annotations

from difflib import SequenceMatcher
import re

from src.computer_use import PointerTaken, Stopped
from src.task_plan import format_plan, python_fixes

NOT_PYTHON = re.compile(r"(;|\{|\})\s*$|^\s*(//|#include\b|function\b|var\b|let\b|const\b|public\b|private\b|using\b|<\w+)")


def _compact(text):
    return "".join(text.split())


def looks_like_python(lines):
    """False for code that is clearly another language, so Python rules are not applied to it."""
    code = [line for line in lines if line.strip()]
    foreign = sum(1 for line in code if NOT_PYTHON.search(line))
    return foreign < 2 and (not code or foreign / len(code) < .2)


def aligned(lines, transcribed, need=.6):
    """True when the copied text contains the code seen on screen, in the same order.

    With no usable transcription this returns None (unknown).
    """
    rows = [_compact(r["text"]) for r in sorted(transcribed, key=lambda r: r["line"])
            if r["text"].strip() and "[unclear]" not in r["text"].lower()]
    if not rows:
        return None
    copied = [_compact(line) for line in lines]
    position = hits = 0
    for row in rows:
        for index in range(position, len(copied)):
            if copied[index] and SequenceMatcher(None, copied[index], row).ratio() >= .8:
                hits += 1
                position = index + 1
                break
    return hits >= max(1, min(len(rows), 2), round(len(rows) * need))


def select_and_copy(line_number, backend, accept, tries=3):
    """Go to a line, select it and copy it. Retries, because a keystroke is occasionally dropped."""
    selected = None
    for _ in range(tries):
        backend.goto_line(line_number)
        backend.select_line()
        selected = backend.copy_text()
        if accept(selected):
            break
    return selected


def _variants(line):
    """A line as copied when Home stops at column 0, or after the indentation."""
    return (line, line.lstrip()) if line.strip() else (line,)


def probe(lines, backend):
    """Prove the keyboard reaches the right line of the right editor.

    Iris moves to the first non-empty line, selects it and copies it. It must be
    exactly that line, which a web page or the wrong text box cannot produce.
    """
    index = next((i for i, line in enumerate(lines) if line.strip()), None)
    if index is None:
        return False
    return select_and_copy(index + 1, backend, lambda text: text in _variants(lines[index])) in _variants(lines[index])


NOTHING_COPIED = "nothing could be copied there"


def _try_copy(plan, backend, *, need=.6, trusted=False):
    """Copy everything where the caret is and accept it only with proof."""
    text = backend.copy_text(select_all=True, collapse=False)
    if text is None:
        return None, NOTHING_COPIED
    lines = text.split("\n")
    match = aligned(lines, plan.get("code_lines") or [], need)
    if match is False or (match is None and not trusted):
        return None, "the text copied there was not the code on screen"
    if not probe(lines, backend):
        return None, "the keyboard could not reach the code lines there"
    backend.collapse()
    return lines, ""


def read_code(plan, capture, backend, stop, ask_user=None):
    """Get the editor's exact text. Returns (lines, notes).

    1. Use the editor as it is, if the caret is already in the code.
    2. Otherwise click a spot the planner marked inside the editor.
    3. Otherwise ask the user to click inside their code once.
    Every route is accepted only after the copy-and-probe proof.
    """
    lines, note = _try_copy(plan, backend, trusted=True)
    if lines is not None:
        return lines, []
    notes = ["the caret was not in the code (" + note + ")"]
    for point in (plan.get("editor_points") or [])[:4]:
        if stop.is_set():
            raise Stopped()
        frame = capture()
        if not (0 <= point["x"] < frame.width and 0 <= point["y"] < frame.height):
            continue
        kind = getattr(backend, "hover_kind", lambda *a: None)(point, frame)
        if kind not in (None, "text"):
            # On Windows Iris clicks only where the mouse shows a text cursor, never links or buttons.
            notes.append("a marked spot was not a text area, so Iris did not click it")
            continue
        for attempt in range(2):
            backend.click_at(point, frame)
            if stop.wait(.3):
                raise Stopped()
            lines, note = _try_copy(plan, backend)
            if lines is not None:
                return lines, notes
            if note != NOTHING_COPIED:
                break
            # The first click can be swallowed by a popup left over from an earlier spot. Click once more.
        backend.press("escape")  # closes a menu or popup if that click opened one
        if stop.wait(.2):
            raise Stopped()
        notes.append("Iris clicked a marked spot, but " + note)
    for _ in range(2 if ask_user else 0):
        if not ask_user():
            notes.append("no click inside the code was received")
            break
        lines, note = _try_copy(plan, backend, need=.25, trusted=True)
        if lines is not None:
            return lines, notes
        notes.append("after your click, " + note)
    return None, notes


def code_plan(edits, problems, remaining):
    problem = " ".join(problems)
    if remaining:
        problem += (" " if problem else "") + f"Python reports: {remaining}."
    if not problem:
        problem = "Python finds no syntax errors in this code."
    steps = ["Copy the exact code from the editor (no changes)"]
    steps += [f"Go to line {e['line']}, select it, and replace `{e['old_text']}` with `{e['text']}`" for e in edits]
    if edits:
        steps.append("Copy the code again and confirm it matches exactly")
    return {"problem": problem, "steps": steps, "edits": edits, "remaining": remaining}


def replace_line(edit, backend):
    """Replace one line and prove it. Returns (status, detail).

    status is "done", "untouched" (nothing was pasted) or "wrong" (the line
    changed, but not to the intended text).
    """
    old, new, number = edit["old_text"], edit["text"], edit["line"]
    indent = old[:len(old) - len(old.lstrip())]
    selected = select_and_copy(number, backend, lambda text: text in _variants(old))
    if selected == old:
        paste = new
    elif indent and selected == old.lstrip() and new.startswith(indent):
        paste = new[len(indent):]  # this editor's Home key stopped after the indentation
    else:
        return "untouched", f"line {number} selected `{(selected or '')[:80]}` instead of `{old.strip()[:80]}`"
    for _ in range(2):
        backend.execute({"action": "replace_line", "old_text": old, "text": paste, "risk": "normal",
                         "reason": f"Fix line {number}", "target": f"line {number}", "expected": new}, None)
        after = select_and_copy(number, backend, lambda text: text in _variants(new))
        if after in _variants(new):
            return "done", ""
        if after != selected:
            return "wrong", f"line {number} became `{(after or '')[:80]}` instead of `{new[:80]}`"
        # Still the old text and still selected: the paste keystroke was dropped. Try once more.
    return "untouched", f"line {number} could not be pasted into"


def _changed(edits):
    return " ".join(f"Line {e['line']} is now `{e['text']}`." for e in edits)


def run_code_fix(plan, capture, backend, stop, *, announce=lambda text: None, ask_user=None):
    """Fix parser-found syntax errors; never types guesses into code."""
    applied, editing = [], False
    try:
        lines, notes = read_code(plan, capture, backend, stop, ask_user)
        if lines is None:
            return ("Nothing changed. Iris could not read the code from the editor: " + "; ".join(notes[-3:]) +
                    ". Click inside your code first, then ask again.")
        if not looks_like_python(lines):
            return "Nothing changed. This does not look like Python, and Iris's automatic code fixes are Python-only."
        edits, problems, remaining = python_fixes([{"line": i + 1, "text": t} for i, t in enumerate(lines)])
        announce(format_plan(code_plan(edits, problems, remaining)))
        if stop.is_set():
            raise Stopped()
        if not edits:
            if remaining:
                return ("Nothing changed. Iris only fixes missing colons and missing indentation automatically, "
                        "so it did not guess at this error.")
            return "Nothing changed. Python finds no syntax errors in this code."
        problem, editing = "", True
        for edit in edits:
            status, problem = replace_line(edit, backend)
            if status != "untouched":
                applied.append(edit)
            if status != "done":
                break
        expected = list(lines)
        for edit in applied:
            expected[edit["line"] - 1] = edit["text"]
        final = backend.copy_text(select_all=True)
        if final is None or final.split("\n") != expected:
            final = backend.copy_text(select_all=True)  # one more look, in case the copy lagged
        if not problem and final is not None and final.split("\n") == expected:
            tail = f" Python still reports: {remaining}." if remaining else " Python now finds no syntax errors."
            return "Fixed and confirmed by copying the code back. " + _changed(edits) + tail
        why = problem or "the editor's text did not match the intended result"
        if final is None or SequenceMatcher(None, final, "\n".join(expected)).ratio() < .9:
            # The keyboard is no longer in the code editor, so an undo could hit something else.
            done = (" " + _changed(applied) + " Press Ctrl+Z in the editor to undo that.") if applied else ""
            return f"Stopped: Iris lost the code editor ({why}).{done}"
        for _ in applied:
            backend.undo()
        restored = backend.copy_text(select_all=True)
        if restored is not None and restored.split("\n") == lines:
            return f"Nothing kept: {why}, so Iris undid its edits and your code is back to how it was."
        return f"Stopped: {why}. Iris tried to undo its edits; check the editor and use Ctrl+Z if needed."
    except Stopped as exc:
        start = ("Stopped: you moved the mouse, so Iris released control." if isinstance(exc, PointerTaken)
                 else "Stopped.")
        if not editing:
            return start + " Nothing was changed."
        return start + (" Already changed: " + _changed(applied) if applied else "") + \
            " Check the editor; a line may have been changed just as Iris stopped."
