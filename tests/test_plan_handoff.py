"""Plan-offer handoff tests: mocked desktop and speech, no live API."""
from types import SimpleNamespace
from queue import Queue
import desktop
from src.capture_permission import CapturePermission


def make_agent():
    agent = desktop.DesktopAgent.__new__(desktop.DesktopAgent)
    agent.closed = False
    agent.busy = False
    agent.review_dialog = None
    agent.prepare_after_speech = True
    agent.speech_start_pending = False
    agent.permission = CapturePermission()
    agent.speech_generation = 1
    agent.speaker = SimpleNamespace(speaking=False, stop=lambda: None)
    agent.events = Queue()
    agent.root = SimpleNamespace(after=lambda *a: None)
    agent._refresh_capture_mask = lambda: None
    agent._maybe_resume_watch = lambda: None
    agent.voice_label = agent.status = SimpleNamespace(set=lambda value: None)
    agent.calls = []
    agent.propose_plan = lambda: agent.calls.append("plan")
    return agent


def test_pending_plan_does_not_depend_on_speech_done_callback():
    agent = make_agent()
    agent._poll()
    agent._poll()
    assert agent.calls == ["plan"]


def test_completion_during_busy_turn_is_not_lost():
    agent = make_agent()
    agent.busy = True
    agent.events.put(("speech_done", (agent.permission, 1)))
    agent._poll()
    assert agent.prepare_after_speech and not agent.calls
    agent.busy = False
    agent._poll()
    assert agent.calls == ["plan"]


def test_handoff_waits_for_speech_start_and_finish():
    agent = make_agent()
    agent.speech_start_pending = True
    agent._maybe_prepare_plan()
    agent.speech_start_pending = False
    agent.speaker.speaking = True
    agent._maybe_prepare_plan()
    assert not agent.calls
    agent.speaker.speaking = False
    agent._maybe_prepare_plan()
    assert agent.calls == ["plan"]


def test_stop_speaking_preserves_pending_review():
    agent = make_agent()
    agent.stop_speaking()
    agent._poll()
    assert agent.calls == ["plan"]


def test_revocation_and_new_turn_cancel_pending_review():
    agent = make_agent()
    agent.permission.revoke()
    agent._poll()
    assert not agent.calls and not agent.prepare_after_speech
    agent.permission = CapturePermission()
    agent.prepare_after_speech = True
    agent._invalidate_speech()
    agent._poll()
    assert not agent.calls


def test_failed_plan_has_no_executable_steps():
    plan = desktop.DesktopAgent._blocked_plan("Target unavailable.")
    assert plan["steps"] == [] and "Target unavailable" in plan["uncertainty"]
