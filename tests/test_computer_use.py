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
