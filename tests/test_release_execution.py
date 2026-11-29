import json
import threading
from contextlib import contextmanager
from types import SimpleNamespace
import pytest
from src import execution_result as ex
from src.window_actions import require_same_control, UnsupportedControl
from src.api_recovery import classify_failure


def plan():
    return {"plan_id": "test", "original_request": "Correct test form",
            "expected_outcome": "Ready", "target": {"hwnd": 42},
            "capture_size": (100,100), "logical_size": (100,100),
            "steps": [{"kind":"click","x":1,"y":2},{"kind":"click","x":3,"y":4}],
            "bindings": {0:{"type":"Button","runtime_id":(1,)},1:{"type":"Button","runtime_id":(2,)}}}


def install_backend(monkeypatch, fail=None, stop=None):
    class Backend:
        calls = 0
        def check_target(self): pass
        def click(self, x, y, *, stop, on_step, expected):
            self.calls += 1
            if fail and self.calls == fail:
                raise UnsupportedControl("changed control")
            if stop_after and self.calls == 1:
                stop.set()
            return True
    stop_after = stop is not None
    @contextmanager
    def open_fake(*args):
        yield Backend()
    monkeypatch.setattr(ex, "open_backend", open_fake)


def test_execution_tracks_partial_failure(monkeypatch):
    install_backend(monkeypatch, fail=2)
    result = ex.execute_reviewed(plan(), stop=threading.Event())
    assert result["status"] == "partial_completion"
    assert result["completed_steps"] == 1
    assert [s["status"] for s in result["steps"]] == ["completed","failed"]
    assert result["ended_at"] >= result["started_at"]


def test_execution_stops_and_skips(monkeypatch):
    stop = threading.Event()
    install_backend(monkeypatch, stop=stop)
    result = ex.execute_reviewed(plan(), stop=stop)
    assert result["status"] == "interrupted"
    assert result["steps"][1]["status"] == "skipped"


def test_missing_binding_fails_before_open(monkeypatch):
    p = plan()
    p["bindings"] = {}
    monkeypatch.setattr(ex, "open_backend", lambda *a: pytest.fail("backend opened"))
    assert ex.execute_reviewed(p, stop=threading.Event())["status"] == "unsupported"


def test_unreviewed_and_cancelled_never_execute(monkeypatch):
    p = plan()
    stop = threading.Event()
    stop.set()
    monkeypatch.setattr(ex, "open_backend", lambda *a: pytest.fail("backend opened"))
    assert ex.execute_reviewed(p, stop=stop)["status"] == "cancelled_before_execution"
    assert ex.initial_result(p, approved=False)["approved_steps"] == 0


def test_changed_control_rejected():
    binding = {"runtime_id":(1,), "name":"Apply", "rectangle":(1,2,3,4)}
    require_same_control(binding, dict(binding))
    for changed in (dict(binding, runtime_id=(2,)), dict(binding, name="Other"),
                    dict(binding, rectangle=(2,2,3,4)), None):
        with pytest.raises(UnsupportedControl):
            require_same_control(binding, changed)


def test_verification_sees_intent_and_step_results(monkeypatch):
    install_backend(monkeypatch)
    result = ex.execute_reviewed(plan(), stop=threading.Event())
    assert result["status"] == "executed_unverified"
    def create(**kwargs):
        data = json.loads(kwargs["messages"][1]["content"][0]["text"])
        assert data["original_request"] == "Correct test form"
        assert data["expected_outcome"] == "Ready" and data["completed_steps"] == 2
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(
            content='{"verdict":"confirmed","evidence":"Ready is visible","explanation":"Observed"}'))])
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    assert ex.verify_execution(result, b"synthetic", client, model="fake")["status"] == "success"


def test_api_recovery_never_echoes_credentials():
    class Failure(Exception):
        status_code = 401
    auth = classify_failure(Failure("secret-token"))
    assert not auth.retry and "secret-token" not in auth.message
    class Rate(Exception):
        status_code = 429
        response = SimpleNamespace(headers={"retry-after":"12"})
    assert classify_failure(Rate(), 1).delay == 12
    assert not classify_failure(Rate(), 5).retry
    assert classify_failure(TimeoutError(), 2).delay == 4


def test_target_window_moved_fails_closed():
    from src.window_actions import WindowActions
    target = WindowActions.__new__(WindowActions)
    target.target = {"hwnd":42, "pid":5, "rect":(0,0,100,100), "title":"Example"}
    target.gui = SimpleNamespace(IsWindow=lambda h: True, IsWindowVisible=lambda h: True,
        IsIconic=lambda h: False, GetWindowRect=lambda h: (1,0,101,100),
        GetWindowText=lambda h: "Example")
    target.process = SimpleNamespace(GetWindowThreadProcessId=lambda h: (1,5))
    with pytest.raises(UnsupportedControl):
        target.check_target()


def test_verification_without_evidence_stays_unverified(monkeypatch):
    install_backend(monkeypatch)
    result = ex.execute_reviewed(plan(), stop=threading.Event())
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        create=lambda **kwargs: SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(
            content='{"verdict":"confirmed","evidence":"","explanation":"guess"}'))]))))
    verified = ex.verify_execution(result, b"synthetic", client, model="fake")
    assert verified["status"] == "executed_unverified" and verified["verification"] == "uncertain"
