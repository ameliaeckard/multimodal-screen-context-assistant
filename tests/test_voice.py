from src.voice import WakePhrase


def test_same_utterance_question():
    wake = WakePhrase()
    assert wake.feed("hey chat why is this broken",now=10) == "why is this broken"
    assert wake.feed("background conversation",now=11) is None


def test_followup_after_wake():
    wake = WakePhrase()
    assert wake.feed("hey chat",now=10) is None
    assert wake.feed("what happened",now=12) == "what happened"
    assert wake.feed("hey chat",now=20) is None
    assert wake.feed("too late",now=40) is None
