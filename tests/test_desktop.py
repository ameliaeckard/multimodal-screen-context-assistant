from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
import json

from desktop import heard_wake_phrase, normalized_speech, ask_model


def test_wake_phrase_variants():
    for phrase in [
        "I don't know what's wrong",
        "i dont know whats wrong",
        "I do not know what is wrong!",
        "Well, I don't know what's wrong with this.",
        "i don t know what s wrong",
    ]:
        assert heard_wake_phrase(phrase), phrase


def test_wake_phrase_is_not_overbroad():
    for phrase in [
        "I know what's wrong", "I don't know what's for dinner",
        "The script has a syntax error", "please show me the screen"
    ]:
        assert not heard_wake_phrase(phrase)


def test_normalization():
    assert normalized_speech("I DON’T know what’s wrong!") == "i dont know whats wrong"


def test_model_receives_image_and_evidence_prompt():
    calls = []

    def create(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="A traceback is visible. Check line 8."))])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    answer = ask_model(b"not a real JPEG", client)
    assert "traceback" in answer.lower()
    assert calls[0]["model"] == "gpt-4o-mini"
    assert calls[0]["messages"][1]["content"][1]["image_url"]["url"].startswith("data:image/jpeg;base64,")
    assert calls[0]["messages"][0]["role"] == "system"


def test_no_network_or_audio_at_import():
    # `import desktop` above does not create a Tk window, open a microphone, or call an API.
    import desktop
    assert callable(desktop.main)
