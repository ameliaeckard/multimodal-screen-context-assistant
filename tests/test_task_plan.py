# -------------------------
# Last Edited by: Amelia on 11/30/2026
# Tests the diagnose-first planner: parser-verified Python fixes, step cleanup, and the planning call. No network is used.
# -------------------------
import json
from io import BytesIO
from types import SimpleNamespace
from PIL import Image
from src.computer_use import ScreenFrame
from src.task_plan import build_plan, format_plan, make_plan, python_fixes

SUM_CODE = [
    {"line": 1, "text": "# Online Python compiler (interpreter) to run Python online."},
    {"line": 2, "text": "# Write Python 3 code in this online editor and run it."},
    {"line": 3, "text": ""},
    {"line": 4, "text": "def sum(a, b)"},
    {"line": 5, "text": "return (a + b)"},
    {"line": 6, "text": ""},
    {"line": 7, "text": "a = int(input('Enter 1st number: '))"},
    {"line": 8, "text": "b = int(input('Enter 2nd number: '))"},
    {"line": 9, "text": ""},
    {"line": 10, "text": "print(f'Sum of {a} and {b} is {sum(a, b)}')"},
]


def test_sum_example_gets_colon_and_indent_and_keeps_the_math():
    edits, problems, remaining = python_fixes(SUM_CODE)
    assert edits == [
        {"line": 4, "old_text": "def sum(a, b)", "text": "def sum(a, b):"},
        {"line": 5, "old_text": "return (a + b)", "text": "    return (a + b)"},
    ]
    assert "colon" in problems[0] and "indented" in problems[1]
    assert remaining == ""
    assert all("a * b" not in e["text"] for e in edits)


def test_colon_keeps_trailing_comment_and_nested_indent():
    edits, _, _ = python_fixes([{"line": 1, "text": "class A:"},
                                {"line": 2, "text": "    def f(self)  # note"},
                                {"line": 3, "text": "    pass"}])
    assert edits == [{"line": 2, "old_text": "    def f(self)  # note", "text": "    def f(self): # note"},
                     {"line": 3, "old_text": "    pass", "text": "        pass"}]


def test_unclear_or_valid_code_is_not_edited():
    assert python_fixes([{"line": 1, "text": "def f([unclear]"}]) == ([], [], "")
    assert python_fixes([{"line": 1, "text": "x = 1"}]) == ([], [], "")
    edits, _, remaining = python_fixes([{"line": 1, "text": "x = (1"}])
    assert edits == [] and remaining


def test_build_plan_overrides_model_guess_for_fix_requests():
    raw = {"problem": "The function multiplies instead of adds", "evidence": "line 5",
           "steps": ["Change a + b to a * b"], "code_lines": SUM_CODE}
    plan = build_plan(raw, "can you fix my python code")
    assert "colon" in plan["problem"] and "multipl" not in plan["problem"]
    assert len(plan["steps"]) == 4 and plan["steps"][1].startswith("Go to line 4 with the keyboard")
    assert plan["edits"][1]["text"] == "    return (a + b)"
    assert format_plan(plan).startswith("Problem: ") and "\n2. Go to line 4" in format_plan(plan)


def test_editor_points_are_validated_and_clean_code_is_reported():
    frame = SimpleNamespace(width=100, height=50)
    raw = {"problem": "", "steps": [], "code_lines": [{"line": 1, "text": "x = 1"}],
           "editor_points": [{"x": 40, "y": 20}, {"x": 42.0, "y": 21}, {"x": 400, "y": 2}, {"x": 70, "y": 30}, "bad"]}
    plan = build_plan(raw, "fix my code", frame)
    assert plan["editor_points"] == [{"x": 40, "y": 20}, {"x": 70, "y": 30}]
    assert plan["edits"] == [] and plan["problem"].startswith("Python finds no syntax error")


def test_non_fix_goal_keeps_ordered_unique_steps():
    raw = {"problem": "Need a new question", "evidence": "Blank form",
           "steps": ["Click Add question", "click add question", "Type the title", "", 5,
                     "Open the question type menu", "Choose Multiple choice"], "code_lines": SUM_CODE}
    plan = build_plan(raw, "create a question called Age")
    assert plan["edits"] == []
    assert plan["steps"] == ["Click Add question", "Type the title",
                             "Open the question type menu", "Choose Multiple choice"]


def test_make_plan_sends_screenshot_and_parses_reply():
    seen = {}
    def create(**kw):
        seen.update(kw)
        reply = json.dumps({"problem": "", "evidence": "", "steps": [], "code_lines": SUM_CODE})
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=reply))])
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    buf = BytesIO()
    Image.new("RGB", (40, 20), "white").save(buf, format="PNG")
    plan = make_plan(client, "m", "fix my code", ScreenFrame(buf.getvalue(), 40, 20, 40, 20), "old a * b note")
    assert seen["response_format"] == {"type": "json_object"}
    assert seen["messages"][1]["content"][2]["type"] == "image_url"
    assert [e["line"] for e in plan["edits"]] == [4, 5]
