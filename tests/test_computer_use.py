import pytest
from src.computer_use import validate_plan, describe_step
from src.context_memory import SessionMemory


def test_plan_restricts_actions_and_bounds():
    good = validate_plan({"summary":"Inspect settings","steps":[
        {"kind":"click","x":100,"y":50},{"kind":"key","key":"ctrl+a"},
        {"kind":"type","text":"corrected"},
        {"kind":"wait","seconds":0.2}]},1920,1080)
    assert len(good["steps"]) == 4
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
    assert normalize_shortcut("CONTROL + A") == "ctrl+a"
    for shortcut in ("ctrl+s", "Escape", "ctrl+f", "ctrl+alt+delete"):
        with pytest.raises(ValueError, match="Unsupported"):
            normalize_shortcut(shortcut)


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
            key = "ctrl+shift+z" if len(self.calls) == 1 else "control + a"
            plan = {"summary": "Replace field", "steps": [
                {"kind": "click", "x": 10, "y": 10},
                {"kind": "key", "key": key},
                {"kind": "type", "text": "corrected"}]}
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(
                content=json.dumps(plan)))])
    client = FakeModel()
    result = request_plan(b"fake png", client, model="fake", issue="edit field",
                          context="mock", width=640, height=480)
    assert result["steps"] == [
        {"kind": "click", "x": 10, "y": 10},
        {"kind": "key", "key": "ctrl+a"},
        {"kind": "type", "text": "corrected"}]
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
    steps = [{"kind": "wait", "seconds": 0.1} for _ in range(30)]
    plan = validate_plan({"summary": "Move through document", "steps": steps}, 1600, 900)
    assert len(plan["steps"]) == 30
    with pytest.raises(ValueError, match="at most"):
        validate_plan({"steps": steps * 5}, 1600, 900)
    assert MAX_REVIEWED_STEPS >= 30


def test_execution_uses_target_backend_not_global_input(monkeypatch):
    import threading
    from contextlib import contextmanager
    from src import computer_use
    captured = []

    class Fake:
        def check_target(self):
            pass

        def click(self, x, y, *, stop, on_step):
            captured.append(("click", x, y))
            on_step((x // 2, y // 2))
            return True

        def key(self, key):
            captured.append(("key", key))

        def type(self, text):
            captured.append(("type", text))

    @contextmanager
    def backend(target, source_size, logical_size):
        assert target == {"hwnd": 42}
        assert source_size == (2000, 1000)
        assert logical_size == (1000, 500)
        yield Fake()

    monkeypatch.setattr(computer_use, "open_backend", backend)
    result = computer_use.execute([
        {"kind": "click", "x": 1000, "y": 500},
        {"kind": "key", "key": "ctrl+a"},
        {"kind": "type", "text": "corrected"},
    ], stop=threading.Event(), source_size=(2000, 1000),
        logical_size=(1000, 500), target={"hwnd": 42},
        on_step=lambda point: captured.append(("marker", point)))
    assert result == 3
    assert captured == [("click", 1000, 500), ("marker", (500, 250)),
                        ("key", "ctrl+a"), ("type", "corrected")]


def test_unsupported_action_rejected_before_backend_opens(monkeypatch):
    import threading
    from src import computer_use
    monkeypatch.setattr(computer_use, "open_backend",
                        lambda *args: pytest.fail("backend should not open"))
    for step in ({"kind": "key", "key": "ctrl+s"},
                 {"kind": "type", "text": "unbound"},
                 {"kind": "scroll", "amount": 1}):
        with pytest.raises(ValueError):
            computer_use.execute([{"kind": "click", "x": 10, "y": 10}, step]
                                 if step["kind"] != "type" else [step],
                                 stop=threading.Event(), source_size=(100, 100),
                                 logical_size=(100, 100), target={"hwnd": 42})


def test_stopped_plan_never_opens_backend(monkeypatch):
    import threading
    from src import computer_use
    monkeypatch.setattr(computer_use, "open_backend",
                        lambda *args: pytest.fail("backend should not open"))
    stop = threading.Event()
    stop.set()
    assert computer_use.execute([{"kind": "click", "x": 10, "y": 10}],
                                stop=stop, source_size=(100, 100),
                                logical_size=(100, 100), target={"hwnd": 42}) == 0


@pytest.mark.parametrize("steps", [
    [{"kind": "scroll", "amount": 1}],
    [{"kind": "key", "key": "ctrl+a"}],
    [{"kind": "click", "x": 1, "y": 1}, {"kind": "key", "key": "ctrl+a"}],
    [{"kind": "click", "x": 1, "y": 1}, {"kind": "type", "text": "x"}],
    [{"kind": "click", "x": 1, "y": 1}, {"kind": "key", "key": "ctrl+a"},
     {"kind": "wait", "seconds": 0.1}, {"kind": "type", "text": "x"}],
])
def test_incomplete_or_unsupported_plan_rejected_before_review(steps):
    with pytest.raises(ValueError):
        validate_plan({"steps": steps}, 100, 100)


def test_review_displays_complete_replacement():
    value = "x" * 100 + "END"
    assert "END" in describe_step({"kind": "type", "text": value})
