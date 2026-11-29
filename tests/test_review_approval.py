"""Approval-state tests without creating a Tk desktop or using the mouse."""
import time
from types import SimpleNamespace

import desktop


class DummyVar:
    def __init__(self):
        self.value = None

    def set(self, value):
        self.value = value


class DummyDialog:
    def __init__(self):
        self.destroyed = False

    def winfo_exists(self):
        return not self.destroyed

    def destroy(self):
        self.destroyed = True


class DummyVoice:
    running = True

    def __init__(self):
        self.state = ""

    def suspend(self):
        self.state = "suspended"

    def resume(self, *, follow_up=True):
        self.state = "followup" if follow_up else "wake"


def make_agent():
    agent = desktop.DesktopAgent.__new__(desktop.DesktopAgent)
    agent.review_dialog = DummyDialog()
    agent.pending_plan = {"summary": "Edit a demo", "steps": [
        {"kind": "click", "x": 12, "y": 10}]}
    agent.reviewed_plan_since = time.monotonic()
    agent.voice = DummyVoice()
    agent.voice_label = DummyVar()
    agent.status = DummyVar()
    agent.speaker = SimpleNamespace(stop=lambda: None, speaking=False)
    from src.capture_permission import CapturePermission
    agent.permission = CapturePermission()
    agent.speech_generation = 0
    agent.closed = False
    agent.busy = False
    return agent


def test_spoken_yes_approves_only_a_visible_reviewed_plan():
    agent = make_agent()
    executed = []
    agent.run_approved_plan = lambda plan: executed.append(plan)
    assert agent._handle_review_response("yes please") is True
    assert len(executed) == 1
    assert executed[0]["steps"] == [{"kind": "click", "x": 12, "y": 10}]
    assert agent.review_dialog is None
    assert agent.pending_plan is None
    assert agent.voice.state == "suspended"
    assert agent._handle_review_response("yes") is False
    assert len(executed) == 1


def test_no_or_ambiguous_response_cannot_execute():
    agent = make_agent()
    executed = []
    agent.run_approved_plan = lambda plan: executed.append(plan)
    assert agent._handle_review_response("yes but do not change anything")
    assert not executed
    assert agent.pending_plan is not None
    assert agent._handle_review_response("no thanks")
    assert not executed
    assert agent.review_dialog is None


def test_expired_review_cannot_execute():
    agent = make_agent()
    agent.reviewed_plan_since -= 130
    executed = []
    agent.run_approved_plan = lambda plan: executed.append(plan)
    assert agent._handle_review_response("yes")
    assert executed == []
    assert "expired" in agent.status.value.lower()


def test_no_executable_plan_cannot_be_approved():
    agent = make_agent()
    agent.pending_plan = None
    executed = []
    agent.run_approved_plan = lambda plan: executed.append(plan)
    assert agent._handle_review_response("yes")
    assert executed == []
    assert agent.review_dialog is None
