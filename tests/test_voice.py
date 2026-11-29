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

def test_signoff_closes_followups_until_wake_word():
    from src.voice import END_CONVERSATION
    listener = WakePhrase()
    assert listener.feed("iris what is happening here", now=10) == "what is happening here"
    assert listener.feed("thank you that's all", now=12) is END_CONVERSATION
    assert listener.until == 0
    assert listener.feed("and change it", now=13) is None
    assert listener.feed("iris what else", now=14) == "what else"


def test_similar_signoffs_and_idle_mic():
    from src.voice import END_CONVERSATION
    for phrase in ("thanks", "that's it", "goodbye", "nothing else",
                   "thank you that is all", "end conversation", "stop listening"):
        listener = WakePhrase()
        assert listener.feed(phrase, now=10) is None  # not a wake command
        listener.feed("iris can you explain", now=11)
        assert listener.feed(phrase, now=12) is END_CONVERSATION
        assert listener.feed("unrelated chatter", now=13) is None


def test_embedded_thanks_does_not_end_conversation():
    from src.voice import END_CONVERSATION
    listener = WakePhrase()
    listener.feed("iris explain this", now=10)
    answer = listener.feed("thanks can you also fix the other one", now=12)
    assert answer != END_CONVERSATION
    assert "other one" in answer


def test_wake_prefixed_signoff():
    from src.voice import END_CONVERSATION
    listener = WakePhrase()
    assert listener.feed("iris thanks that's all", now=10) is END_CONVERSATION
    assert listener.feed("what now", now=11) is None


def test_ambiguous_acknowledgements_are_not_action_approval():
    from src.interaction_flow import is_explicit_approval
    for phrase in ("okay", "sounds good", "sure", "yeah", "yes but wait",
                   "do not apply", "no", "maybe", "yes and change it"):
        assert not is_explicit_approval(phrase)
    assert is_explicit_approval("Yes, please.")
    assert is_explicit_approval("I approve.")
