# -------------------------
# Last Edited by: Amelia on 11/30/2026
# Fixes Python syntax errors from the editor's EXACT text. Iris clicks once into the editor, copies the code (no changes), lets Python's parser decide the edits, checks each line by copying it before pasting, and confirms the final text exactly. Anything unexpected is undone.
# -------------------------
from __future__ import annotations

import math
from difflib import SequenceMatcher

from src.computer_use import PointerTaken, Stopped, big_change, settle
from src.task_plan import format_plan, python_fixes


def _compact(text):
    return "".join(text.split())


def aligned(lines, transcribed):
    """True when copied text matches the visible code at the same line numbers.

    This proves the copy came from the code editor, not the whole web page.
    """
    rows = [r for r in transcribed if r["text"].strip() and "[unclear]" not in r["text"].lower()]
    if not rows:
        return False
    hits = sum(1 for r in rows if 0 <= r["line"] - 1 < len(lines) and
               SequenceMatcher(None, _compact(lines[r["line"] - 1]), _compact(r["text"])).ratio() >= .75)
    return hits >= max(1, math.ceil(len(rows) * .5))


def _focus_action(point):
    return {"action": "click", "x": point["x"], "y": point["y"], "reason": "Put the caret inside the code editor",
            "risk": "normal", "expected": "Text caret inside the code editor; no menu opens",
            "target": ("Blank space inside the code editor's text area, to the right of the end of a code line. "
                       "Not the line-number gutter, toolbar, Run button, output console or a menu.")}


def read_code(plan, capture, backend, review, stop):
    """Click into the editor once and copy its exact text. Returns (lines, notes)."""
    notes = []
    for point in plan.get("editor_points") or []:
        frame = capture()
        click = _focus_action(point)
        grounding = review("ground", click, frame, None)
        if stop.is_set():
            raise Stopped()
        if grounding["status"] != "ready" or grounding["risk"] == "irreversible":
            notes.append("target check: " + grounding["reason"])
            continue
        click["x"], click["y"] = grounding["x"], grounding["y"]
        backend.click_at(click, frame)
        focused = settle(capture, stop)
        if big_change(frame, focused):
            backend.press("escape")
            settle(capture, stop)
            notes.append("the click opened something other than the editor, so Iris pressed Escape")
            continue
        text = backend.copy_text(select_all=True)
        settle(capture, stop)
        if text is None:
            notes.append("copying from the editor did not work")
            continue
        lines = text.split("\n")
        if not aligned(lines, plan.get("code_lines") or []):
            notes.append("the copied text did not match the code on screen, so the click probably missed the editor")
            continue
        return lines, notes
    return None, notes or ["no spot inside the editor was found"]


def code_plan(edits, problems, remaining):
    problem = " ".join(problems)
    if remaining:
        problem += (" " if problem else "") + f"Python reports: {remaining}."
    if not problem:
        problem = "Python finds no syntax errors in this code."
    steps = ["Copy the exact code from the editor (no changes)"]
    steps += [f"Go to line {e['line']}, select it, and replace `{e['old_text'].strip()}` with `{e['text']}`" for e in edits]
    if edits:
        steps.append("Copy the code again and confirm it matches exactly")
    return {"problem": problem, "steps": steps, "edits": edits, "remaining": remaining}


def replace_line(edit, backend):
    """Select a line with the keyboard, prove the selection by copying it, then paste."""
    backend.goto_line(edit["line"])
    backend.select_line()
    selected = backend.copy_text()
    old, new = edit["old_text"], edit["text"]
    indent = old[:len(old) - len(old.lstrip())]
    if selected == old:
        paste = new
    elif indent and selected == old.lstrip() and new.startswith(indent):
        paste = new[len(indent):]  # this editor's Home key stopped after the indentation
    else:
        return False, f"line {edit['line']} selected `{(selected or '')[:80]}` instead of `{old.strip()[:80]}`"
    backend.execute({"action": "replace_line", "old_text": old, "text": paste, "risk": "normal",
                     "reason": f"Fix line {edit['line']}", "target": f"line {edit['line']}", "expected": new}, None)
    return True, ""


def run_code_fix(plan, capture, backend, review, stop, *, announce=lambda text: None):
    """Fix parser-found syntax errors; never types guesses into code."""
    try:
        lines, notes = read_code(plan, capture, backend, review, stop)
        if lines is None:
            return "Nothing changed. Iris could not read the code from the editor: " + "; ".join(notes[-3:]) + "."
        edits, problems, remaining = python_fixes([{"line": i + 1, "text": t} for i, t in enumerate(lines)])
        exact = code_plan(edits, problems, remaining)
        announce(format_plan(exact))
        if stop.is_set():
            raise Stopped()
        if not edits:
            if remaining:
                return ("Nothing changed. Iris only fixes missing colons and missing indentation automatically, "
                        "so it did not guess at this error.")
            return "Nothing changed. Python finds no syntax errors in this code."
        pastes, problem = 0, ""
        for edit in edits:
            ok, problem = replace_line(edit, backend)
            if not ok:
                break
            pastes += 1
        expected = list(lines)
        for edit in edits[:pastes]:
            expected[edit["line"] - 1] = edit["text"]
        final = backend.copy_text(select_all=True)
        if not problem and final is not None and final.split("\n") == expected:
            done = " ".join(f"Line {e['line']} is now `{e['text']}`." for e in edits)
            tail = f" Python still reports: {remaining}." if remaining else " Python now finds no syntax errors."
            return "Fixed and confirmed by copying the code back. " + done + tail
        # Something differs from what Iris intended: undo its own pastes.
        for _ in range(pastes):
            backend.undo()
        restored = backend.copy_text(select_all=True)
        why = problem or "the editor's text did not match the intended result"
        if restored is not None and restored.split("\n") == lines:
            return f"Nothing kept. {why}, so Iris undid its edits and your code is back to how it was."
        return f"Stopped: {why}. Iris tried to undo its edits; check the editor and use Ctrl+Z if needed."
    except PointerTaken:
        return "Stopped: you moved the mouse. Iris released control; start the task again when ready."
    except Stopped:
        return "Stopped."
