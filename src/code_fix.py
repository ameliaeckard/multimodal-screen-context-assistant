# -------------------------
# Last Edited by: Amelia on 11/30/2026
# Applies parser-verified Python line fixes. Iris clicks once inside the editor (zoom-checked), then reaches each line with the keyboard and checks the selection before pasting.
# -------------------------
from __future__ import annotations

from src.computer_use import PointerTaken, Stopped, big_change, same_screen, settle


def _focus_action(edit, point):
    return {"action": "click", "x": point["x"], "y": point["y"], "reason": "Put the caret inside the code editor",
            "risk": "normal", "expected": "Text caret inside the code editor; no menu opens",
            "target": (f"Blank space inside the code editor's text area, right of the code on or near line "
                       f"{edit['line']} (`{edit['old_text'].strip()[:80]}`). Not the line-number gutter, toolbar, "
                       "Run button, output console or a menu.")}


def _line_action(edit):
    return {"action": "replace_line", "old_text": edit["old_text"], "text": edit["text"], "risk": "normal",
            "reason": f"Fix line {edit['line']}", "target": f"Line {edit['line']} of the code editor",
            "expected": f"Line {edit['line']} reads `{edit['text']}` and the lines around it are unchanged"}


def fix_line(edit, points, capture, backend, review, stop, on_step=lambda a: None):
    """Return (status, detail). status is fixed, unverified or failed."""
    notes = []
    for point in points:
        frame = capture()
        click = _focus_action(edit, point)
        grounding = review("ground", click, frame, None)
        if stop.is_set():
            raise Stopped()
        if grounding["status"] != "ready" or grounding["risk"] == "irreversible":
            notes.append("target check: " + grounding["reason"])
            continue
        click["x"], click["y"] = grounding["x"], grounding["y"]
        backend.click_at(click, frame)
        on_step(click)
        focused = settle(capture, stop)
        if big_change(frame, focused):
            # The click opened a menu or moved the page; undo it so the code is visible again.
            backend.press("escape")
            settle(capture, stop)
            notes.append("that click opened something other than the editor, so Iris pressed Escape")
            continue
        backend.goto_line(edit["line"])
        backend.select_line()
        if stop.wait(.3):
            raise Stopped()
        selected = capture()
        replace = _line_action(edit)
        selection = review("selection", replace, focused, selected)
        if stop.is_set():
            raise Stopped()
        if selection["status"] != "ready":
            notes.append("selection check: " + selection["reason"])
            continue
        fresh = capture()
        if not same_screen(selected, fresh, replace):
            notes.append("the selection changed before pasting")
            continue
        backend.execute(replace, fresh)
        on_step(replace)
        after = settle(capture, stop)
        outcome = review("verify", replace, selected, after)
        if stop.is_set():
            raise Stopped()
        if outcome["status"] == "verified":
            return "fixed", outcome["reason"]
        if outcome["status"] == "failed":
            return "failed", outcome["reason"]
        return "unverified", outcome["reason"]
    return "failed", f"could not safely select line {edit['line']}: " + "; ".join(notes[-3:] or ["no usable editor point"])


def run_code_fix(plan, capture, backend, review, stop, *, replan=None, on_step=lambda a: None, rounds=2):
    """Fix every parser-found line, then re-read the code to confirm Python accepts it."""
    done = []
    try:
        for _ in range(rounds):
            points = plan.get("editor_points") or []
            if not points:
                return "Stopped: Iris could not see where the code editor is. " + " ".join(done)
            for edit in plan["edits"]:
                status, detail = fix_line(edit, points, capture, backend, review, stop, on_step)
                if status == "failed":
                    return " ".join(done + [f"Stopped on line {edit['line']}: {detail}"])
                done.append(f"Line {edit['line']} -> `{edit['text'].strip()}`" +
                            ("" if status == "fixed" else " (could not visually confirm)") + ".")
            if replan is None:
                return " ".join(done)
            check = replan(settle(capture, stop))
            if not check["edits"]:
                if check["remaining"]:
                    return " ".join(done + [f"Python still reports: {check['remaining']}."])
                return " ".join(done + ["Re-read the code: Python now finds no syntax errors."])
            plan = {**check, "editor_points": check.get("editor_points") or points}
        return " ".join(done + ["Stopped: more syntax errors remain after two rounds; check the editor."])
    except PointerTaken:
        return "Stopped: you moved the mouse. Iris released control; start the task again when ready."
    except Stopped:
        return "Stopped."
