from src.voice import WakePhrase, SpeechOutput
import threading
import sys
import types


def test_iris_and_followups_are_separate_turns():
    detector = WakePhrase()
    assert detector.feed("iris can you turn addition into multiplication", now=10) == (
        "can you turn addition into multiplication")
    assert detector.feed("and rename the function", now=15) == "and rename the function"
    assert detector.feed("unrelated background speech", now=60) is None


def test_iris_wake_by_itself_then_question():
    detector = WakePhrase()
    assert detector.feed("hey iris", now=10) is None
    assert detector.feed("what went wrong", now=13) == "what went wrong"
    detector.reset()
    assert detector.feed("what went wrong", now=14) is None


def test_no_substring_wake_false_positive():
    detector = WakePhrase()
    assert detector.feed("irises are flowers", now=10) is None
    assert detector.feed("irish music", now=12) is None


def test_pause_resume_state_without_opening_microphone():
    from src.voice import VoiceListener
    listener = VoiceListener(lambda x: None, lambda x: None, model_dir="somewhere")
    listener.suspend()
    assert listener.paused.is_set()
    listener.resume(follow_up=True)
    assert not listener.paused.is_set()
    assert listener.detector.until > 0
    listener.stop()


def test_speech_worker_reports_done(monkeypatch):
    completed = threading.Event()
    class FakeEngine:
        def __init__(self):
            self.iterations = 0
        def setProperty(self, name, value): pass
        def say(self, text): self.text = text
        def startLoop(self, value): pass
        def isBusy(self): return self.iterations < 2
        def iterate(self): self.iterations += 1
        def endLoop(self): pass
        def stop(self): pass
    monkeypatch.setitem(sys.modules, "pyttsx3", types.SimpleNamespace(init=FakeEngine))
    speech = SpeechOutput()
    speech.speak("Hello, I am Iris.", completed.set)
    assert completed.wait(3)
    speech._thread.join(timeout=1)
    assert not speech.speaking
