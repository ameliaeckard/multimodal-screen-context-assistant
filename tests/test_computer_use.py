import pytest
from src.computer_use import validate_plan, describe_step
from src.context_memory import SessionMemory


def test_plan_restricts_actions_and_bounds():
    good = validate_plan({"summary":"Inspect settings","steps":[
        {"kind":"click","x":100,"y":50},{"kind":"key","key":"ctrl+s"},
        {"kind":"wait","seconds":0.2}]},1920,1080)
    assert len(good["steps"]) == 3
    assert "100" in describe_step(good["steps"][0])
    with pytest.raises(ValueError):
        validate_plan({"steps":[{"kind":"click","x":4000,"y":22}]},1920,1080)
    with pytest.raises(ValueError):
        validate_plan({"steps":[{"kind":"key","key":"ctrl+alt+delete"}]},1920,1080)
    with pytest.raises(ValueError):
        validate_plan({"steps":[{"kind":"type","text":"hello\nworld"}]},1920,1080)
    with pytest.raises(ValueError):
        validate_plan({"steps":[{"kind":"shell","command":"del /s *"}]},1920,1080)
    with pytest.raises(ValueError):
        validate_plan({"steps":[{"kind":"wait","seconds":40}]},1920,1080)
    with pytest.raises(ValueError):
        validate_plan({"steps":[{"kind":"scroll","amount":True}]},1920,1080)


def test_memory_does_not_save_screen_transcript():
    memory = SessionMemory(max_events=2)
    memory.record({"status":"issue","task":"Edit report",
                   "evidence":"Validation error",
                   "screen_text":"PRIVATE FULL SCREEN CONTENT"})
    assert "Validation error" in memory.context("report")
    assert "PRIVATE FULL SCREEN CONTENT" not in str(memory.graph())

def test_normalized_shortcuts_stay_allowlisted():
    from src.computer_use import normalize_shortcut
    assert normalize_shortcut("CONTROL + S") == "ctrl+s"
    assert normalize_shortcut("Escape") == "esc"
    assert normalize_shortcut("Ctrl + F") == "ctrl+f"
    with pytest.raises(ValueError, match="Unsupported"):
        normalize_shortcut("ctrl+alt+delete")


def test_plan_repairs_unsupported_model_shortcut_without_executing():
    import json
    from types import SimpleNamespace
    from src.computer_use import request_plan
    class FakeModel:
        def __init__(self):
            self.calls = []
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))
        def create(self, **kwargs):
            self.calls.append(kwargs)
            key = "ctrl+shift+z" if len(self.calls) == 1 else "control + s"
            plan = {"summary": "Navigate safely", "steps": [{"kind": "key", "key": key}]}
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(
                content=json.dumps(plan)))])
    client = FakeModel()
    result = request_plan(b"fake png", client, model="fake", issue="edit field",
                          context="mock", width=640, height=480)
    assert result["steps"] == [{"kind": "key", "key": "ctrl+s"}]
    assert len(client.calls) == 2
    assert "REJECTED" in str(client.calls[1]["messages"])


def test_plan_returns_non_executable_fallback_after_repeated_bad_actions():
    import json
    from types import SimpleNamespace
    from src.computer_use import request_plan
    class FakeModel:
        def __init__(self):
            self.calls = 0
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))
        def create(self, **kwargs):
            self.calls += 1
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(
                content=json.dumps({"summary": "bad", "steps": [
                    {"kind": "key", "key": "ctrl+alt+delete"}]})))])
    client = FakeModel()
    result = request_plan(b"fake png", client, model="fake", issue="edit field",
                          context="mock", width=640, height=480)
    assert client.calls == 2
    assert result["steps"] == []
    assert "rejected" in result["uncertainty"].lower()

def test_multi_action_plan_no_longer_six_step_limited():
    from src.computer_use import MAX_REVIEWED_STEPS
    steps = [{"kind": "scroll", "amount": 1} for _ in range(30)]
    plan = validate_plan({"summary": "Move through document", "steps": steps}, 1600, 900)
    assert len(plan["steps"]) == 30
    with pytest.raises(ValueError, match="at most"):
        validate_plan({"steps": steps * 5}, 1600, 900)
    assert MAX_REVIEWED_STEPS >= 30


def test_execution_converts_screenshot_pixels_to_logical_mouse_coordinates(monkeypatch):
    import threading
    import sys
    from types import SimpleNamespace
    from src.computer_use import execute
    captured = []
    fake = SimpleNamespace(
        size=lambda: (1000, 500),
        moveTo=lambda x, y, duration: captured.append(("move", x, y)),
        click=lambda: captured.append(("click",)),
        write=lambda text, interval: captured.append(("type", text)),
        hotkey=lambda *args: captured.append(("key", args)),
        scroll=lambda amount: captured.append(("scroll", amount)),
        FAILSAFE=False, PAUSE=0,
    )
    monkeypatch.setitem(sys.modules, "pyautogui", fake)
    result = execute([{"kind": "click", "x": 1000, "y": 500}],
                     stop=threading.Event(), source_size=(2000, 1000))
    assert result == 1
    assert captured == [("move", 500, 250), ("click",)]
    assert fake.FAILSAFE is True
