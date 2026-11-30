"""Mocked watcher lifecycle checks, not physical screen capture."""
from threading import Event
from types import SimpleNamespace
import time

import desktop
from src.capture_permission import CapturePermission


def make_agent():
    agent = desktop.DesktopAgent.__new__(desktop.DesktopAgent)
    agent.closed = agent.busy = agent.prepare_after_speech = False
    agent.watch_requested = True
    agent.watch_stop = Event()
    agent.watch_generation = 0
    agent.watch_thread = SimpleNamespace(is_alive=lambda: False)
    agent.review_dialog = None
    agent.voice = None
    agent.speaker = SimpleNamespace(speaking=False)
    agent.pending_offer_at = 0.0
    agent.watch_button = SimpleNamespace(configure=lambda **kwargs: None)
    agent.status = SimpleNamespace(set=lambda text: None)
    agent.permission = CapturePermission()
    agent._settings = lambda: ("key", "model", agent.permission) if agent.permission.active else None
    return agent


def test_pause_preserves_watch_intent_and_resume_waits_for_worker():
    agent = make_agent()
    agent.watch_thread = SimpleNamespace(is_alive=lambda: True)
    agent._pause_watching()
    assert agent.watch_requested and agent.watch_stop.is_set()
    starts = []
    agent._start_watching = starts.append
    agent._maybe_resume_watch()
    assert not starts
    agent.watch_thread = SimpleNamespace(is_alive=lambda: False)
    agent._maybe_resume_watch()
    assert len(starts) == 1


def test_resume_waits_for_conversation_and_review():
    agent = make_agent()
    starts = []
    agent._start_watching = starts.append
    agent.busy = True
    agent._maybe_resume_watch()
    agent.busy = False
    agent.review_dialog = object()
    agent._maybe_resume_watch()
    agent.review_dialog = None
    agent.speaker.speaking = True
    agent._maybe_resume_watch()
    agent.speaker.speaking = False
    agent.voice = SimpleNamespace(running=True, detector=SimpleNamespace(until=time.monotonic()+35))
    agent._maybe_resume_watch()
    assert not starts
    agent.voice.detector.until = 0
    agent._maybe_resume_watch()
    assert len(starts) == 1


def test_no_auto_resume_after_manual_stop_or_revocation():
    agent = make_agent()
    starts = []
    agent._start_watching = starts.append
    agent.stop_watching()
    agent._maybe_resume_watch()
    assert not starts
    agent.watch_requested = True
    agent.permission.revoke()
    agent._maybe_resume_watch()
    assert not starts and not agent.watch_requested


def test_non_windows_planning_fails_before_capture(monkeypatch):
    agent = make_agent()
    monkeypatch.setattr(desktop.sys, "platform", "darwin")
    messages = []
    agent.status = SimpleNamespace(set=messages.append)
    agent.propose_plan()
    assert "Windows UI Automation" in messages[0]
