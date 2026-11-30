# -------------------------
# Last Edited by: Amelia on 11/30/2026
# Tests modality isolation and request caps. It uses synthetic recording evidence and mocked calls.
# -------------------------
import json
from types import SimpleNamespace

import pytest

from evaluation.recording_ablation import CappedClient, isolate, prediction
from src.agent import analyze


@pytest.mark.parametrize("condition,visual,audio", [
    ("video", True, False), ("audio", False, True),
    ("combined", True, True), ("single", True, False)])
def test_modalities_isolated_through_synthesis(tmp_path, condition, visual, audio):
    frame = tmp_path / "frame.jpg"
    frame.write_bytes(b"synthetic image")
    original = {"duration": 60, "segment_seconds": 30,
                "frames": [{"t": 0, "path": str(frame)}, {"t": 35, "path": str(frame)}],
                "transcript": [{"start": 0, "end": 4, "text": "speech sentinel"}],
                "untimed_transcript": "untimed sentinel",
                "report": {"answer": "prior leaked report"},
                "summaries": [{"summary": "prior leaked summary"}]}
    payloads = []

    def create(**kwargs):
        payloads.append(kwargs)
        # No model behavior is inferred from this mocked response.
        answer = json.dumps({"error_present": False, "error_category": "none"})
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=answer))])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    isolated = isolate(original, condition)
    analyze(isolated, client)
    payload = json.dumps(payloads)
    assert ("image_url" in payload) is visual
    assert ("speech sentinel" in payload) is audio
    assert ("untimed sentinel" in payload) is audio
    assert "prior leaked" not in payload
    assert len(isolated["frames"]) == (1 if condition == "single" else 2 if visual else 0)
    assert len(original["frames"]) == 2


def test_global_cap_counts_failed_calls():
    def fail(**kwargs):
        raise ValueError("mock failure")
    endpoint = SimpleNamespace(create=fail)
    raw = SimpleNamespace(chat=SimpleNamespace(completions=endpoint),
                          audio=SimpleNamespace(transcriptions=endpoint))
    client = CappedClient(raw, 1)
    with pytest.raises(ValueError):
        client.audio.transcriptions.create()
    with pytest.raises(RuntimeError):
        client.chat.completions.create()
    assert client.calls == 1


def test_unknown_and_malformed_predictions_unscored():
    assert prediction({"error_present": False, "error_category": "unknown"}) is None
    assert prediction({"error_present": "false"}) is None
    assert prediction({"error_present": True, "error_category": "ui"}) is True
