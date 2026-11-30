# -------------------------
# Last Edited by: Amelia on 11/30/2026
# Tests screen observation and recording analysis. The model is mocked for offline execution.
# -------------------------
import json
import sys
import types
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

from PIL import Image
import pytest

import desktop
from desktop import (analyze_video, ask_model, difference_score,
                     incorporate_syntax_check, parse_response, python_syntax_hint)

SAMPLE = 'def greet_user(name)\n    print("Hello, " + name)\n\ngreet_user("Alex")'


def sample_result(**overrides):
    data = {'status': 'issue', 'screen_text': SAMPLE, 'code': SAMPLE,
            'evidence': 'Line 1 has no colon', 'explanation': 'Likely SyntaxError',
            'fix': 'Add a colon', 'uncertainty': 'No code was executed',
            'observations': []}
    data.update(overrides)
    return data


class FakeClient:
    def __init__(self, result=None):
        self.calls = []
        self.result = result or sample_result()
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(
            content=json.dumps(self.result)))])


def image_bytes(color='white'):
    stream = BytesIO()
    Image.new('RGB', (140, 75), color).save(stream, format='PNG')
    return stream.getvalue()


def test_missing_colon_detected_without_running_user_code():
    hint = python_syntax_hint(SAMPLE)
    assert 'missing colon' in hint
    assert 'def greet_user(name):' in hint


def test_valid_code_no_syntax_hint():
    assert python_syntax_hint(SAMPLE.replace('def greet_user(name)\n', 'def greet_user(name):\n')) == ''
    assert python_syntax_hint('print("ok")') == ''
    assert python_syntax_hint('def [unclear]') == ''


def test_structure_and_uncertainty_parsing():
    report = parse_response(json.dumps(sample_result(observations=[{'time':'0:20','description':'Error dialog'}])))
    assert report['screen_text'] == SAMPLE
    assert report['observations'][0]['time'] == '0:20'
    assert report['status'] == 'issue'
    assert parse_response('{"status":"nonsense"}')['status'] == 'uncertain'
    with pytest.raises((ValueError, json.JSONDecodeError)):
        parse_response('[3,4]')


def test_syntax_overrides_no_issue_to_possible_not_confirmed():
    report = incorporate_syntax_check(parse_response(json.dumps(sample_result(status='no_issue'))))
    assert report['status'] == 'possible'
    assert 'Local check' in report['evidence']


def test_ai_does_not_require_a_question():
    client = FakeClient()
    result = ask_model([('now', image_bytes(), 'image/png')], client)
    assert result['status'] == 'issue'
    assert result['syntax_hint']
    kwargs = client.calls[0]
    assert kwargs['response_format'] == {'type': 'json_object'}
    messages = kwargs['messages']
    assert 'OBSERVE' in messages[0]['content']
    body = messages[1]['content']
    assert 'Independently inspect' in body[0]['text']
    assert body[2]['image_url']['url'].startswith('data:image/png;base64,')


def test_multiple_frames_include_timestamps():
    client = FakeClient(sample_result(status='no_issue', code='', screen_text='All good'))
    report = ask_model([('00:00', b'jpeg bytes', 'image/jpeg'),
                        ('00:07', b'jpeg bytes', 'image/jpeg')], client)
    assert report['status'] == 'no_issue'
    body = client.calls[0]['messages'][1]['content']
    assert [x['text'] for x in body if x['type']=='text'][1:] == [
        'Frame timestamp: 00:00', 'Frame timestamp: 00:07']


def test_current_screen_with_cursor_crop_still_gets_local_syntax_check():
    client = FakeClient(sample_result(status='no_issue'))
    report = ask_model([('current screen', image_bytes(), 'image/png'),
                        ('cursor-focused region', image_bytes(), 'image/png')], client,
                       question='What is wrong with this line?')
    assert report['status'] == 'possible'
    assert 'missing colon' in report['syntax_hint']


def test_recording_only_frames_do_not_trigger_live_syntax_check():
    report = ask_model([('00:10', b'image', 'image/jpeg')],
                       FakeClient(sample_result(status='no_issue')))
    assert report['status'] == 'no_issue'
    assert report['syntax_hint'] == ''


def test_reject_empty_frames_and_invalid_mime():
    with pytest.raises(ValueError):
        ask_model([], FakeClient())
    with pytest.raises(ValueError):
        ask_model([('now', b'bytes', 'application/x-bad')], FakeClient())


def test_screen_change_detected_and_static_screen_skipped():
    white, black = image_bytes('white'), image_bytes('black')
    assert difference_score(None, white) == 255.0
    assert difference_score(white, white) == 0.0
    assert difference_score(white, black) > 100


def prepare_fake_pipeline(monkeypatch, preprocess, duration=15.0):
    """Unit-test the adapter without needing FFmpeg or the complete repository."""
    src = types.ModuleType('src')
    src.__path__ = []
    agent = types.ModuleType('src.agent')
    agent.preprocess = preprocess
    agent.transcribe = lambda bundle, client: None
    pipeline = types.ModuleType('src.pipeline')
    pipeline.probe_duration = lambda path: duration
    monkeypatch.setitem(sys.modules, 'src', src)
    monkeypatch.setitem(sys.modules, 'src.agent', agent)
    monkeypatch.setitem(sys.modules, 'src.pipeline', pipeline)


def test_video_reuses_existing_pipeline_and_aligns_frames(tmp_path, monkeypatch):
    video = tmp_path / 'demo.mp4'
    video.write_bytes(b'fake video')
    image_file = tmp_path / 'frame.jpg'
    image_file.write_bytes(b'fake JPEG')
    called = {}

    def fake_preprocess(path, workdir, **options):
        called.update(options)
        return {'duration': 11.0, 'frames': [{'t': 1.0, 'path': str(image_file)}],
                'audio_present': False}

    prepare_fake_pipeline(monkeypatch, fake_preprocess, duration=11.0)
    client = FakeClient(sample_result(status='possible', code='',
                                      observations=[{'time':'00:01','description':'Form changed'}]))
    report = analyze_video(video, client)
    assert report['status'] == 'possible'
    assert report['sampled_frames'] == 1
    assert called['max_frames'] == desktop.MAX_VIDEO_FRAMES
    assert called['fps'] == desktop.DEFAULT_VIDEO_FPS
    assert client.calls[0]['messages'][1]['content'][1]['text'] == 'Frame timestamp: 00:01'


def test_recording_followups_can_retrieve_early_frames(tmp_path, monkeypatch):
    video = tmp_path / 'demo.mp4'
    video.touch()
    frame = tmp_path / 'frame.jpg'
    frame.write_bytes(b'fake JPEG')
    timestamps = [5, 15, 25, 35, 45, 55, 65, 75]
    prepare_fake_pipeline(monkeypatch, lambda *args, **kwargs: {
        'duration': 80, 'audio_present': False,
        'frames': [{'t': t, 'path': str(frame)} for t in timestamps],
    }, duration=80)
    result = analyze_video(video, FakeClient(), retain_frames=True)
    recording = result['recording_frames']
    assert [f['t'] for f in recording] == timestamps
    labels = [label for label, _, _ in desktop.recording_context(recording, 'What happened at 00:05?')]
    assert labels == ['historical recording at 00:05', 'historical recording at 00:15']
    overview = desktop.recording_context(recording, 'Summarize the recording')
    assert len(overview) == 6 and overview[0][0].endswith('00:05') and overview[-1][0].endswith('01:15')
    assert not desktop.recording_context(recording, 'What is this button?')
    assert not desktop.recording_context(recording, 'What happened at 04:00?')


def test_video_audio_failure_does_not_prevent_visual_analysis(tmp_path, monkeypatch):
    video = tmp_path / 'clip.mp4'
    video.touch()
    frame = tmp_path / 'image.jpg'
    frame.write_bytes(b'frames')
    prepare_fake_pipeline(monkeypatch, lambda *args, **kwargs: {
        'duration': 15.0, 'frames': [{'t': 0, 'path': str(frame)}], 'audio_present': True}, duration=15.0)
    def bad_transcribe(*args, **kwargs):
        raise RuntimeError('transcription unavailable')
    monkeypatch.setattr(sys.modules['src.agent'], 'transcribe', bad_transcribe)
    report = analyze_video(video, FakeClient(sample_result(code='')))
    assert 'Audio transcription unavailable' in report['audio_warning']
    assert report['status'] == 'issue'


def test_video_rejects_missing_file(tmp_path, monkeypatch):
    prepare_fake_pipeline(monkeypatch, lambda *args, **kwargs: None)
    with pytest.raises(FileNotFoundError):
        analyze_video(tmp_path / 'missing.mp4', FakeClient())



def test_video_rejects_long_recording_before_extraction(tmp_path, monkeypatch):
    video = tmp_path / 'too_long.mp4'
    video.write_bytes(b'fake')
    def must_not_extract(*args, **kwargs):
        pytest.fail('Long video should be rejected before extraction')
    prepare_fake_pipeline(monkeypatch, must_not_extract, duration=601.0)
    with pytest.raises(ValueError, match='under 10 minutes'):
        analyze_video(video, FakeClient())


def test_no_bug_is_not_misreported_by_ast():
    code = 'def greet_user(name):\n    print("Hello, " + name)\n\ngreet_user("Alex")'
    report = incorporate_syntax_check(parse_response(json.dumps(sample_result(
        status='no_issue', code=code, evidence='No visible error', fix=''))))
    assert report['status'] == 'no_issue'
    assert report['syntax_hint'] == ''


def test_no_microphone_or_ui_on_import():
    assert not hasattr(desktop.DesktopAgent, 'toggle_record')
    assert not hasattr(desktop, 'heard_wake_phrase')
    assert callable(desktop.main)


def test_video_fps_and_limit_are_forwarded(tmp_path, monkeypatch):
    video = tmp_path / 'demo.mp4'
    video.write_bytes(b'fake video')
    frame = tmp_path / 'frame.jpg'
    frame.write_bytes(b'fake JPEG')
    args = {}
    def fake_preprocess(path, workdir, **kwargs):
        args.update(kwargs)
        return {'duration': 2.0, 'frames': [{'t': 0.0, 'path': str(frame)}],
                'audio_present': False}
    prepare_fake_pipeline(monkeypatch, fake_preprocess, duration=2)
    report = analyze_video(video, FakeClient(sample_result(code='')), fps=1.5, max_frames=7)
    assert report['sampled_frames'] == 1
    assert args['fps'] == 1.5
    assert args['max_frames'] == 7


def test_invalid_video_sampling_limits_fail_before_extraction(tmp_path, monkeypatch):
    video = tmp_path / 'demo.mp4'
    video.touch()
    def fail_preprocess(*args, **kwargs):
        pytest.fail('Bad settings should be rejected before extraction')
    prepare_fake_pipeline(monkeypatch, fail_preprocess, duration=3)
    with pytest.raises(ValueError, match='Video sampling rate'):
        analyze_video(video, FakeClient(), fps=0)
    with pytest.raises(ValueError, match='Video sampling rate'):
        analyze_video(video, FakeClient(), fps=3)
    with pytest.raises(ValueError, match='Video frame count'):
        analyze_video(video, FakeClient(), max_frames=25)


def test_user_request_takes_priority_over_stale_errors():
    client = FakeClient(sample_result(reply="Change a + b to a * b.", task="Multiply inputs"))
    response = ask_model([('full screen', image_bytes(), 'image/png')], client,
                         question="Turn this program into multiplication",
                         context="An old syntax error was seen", pointer=(20, 30))
    assert response['reply'] == "Change a + b to a * b."
    user_prompt = client.calls[0]['messages'][1]['content'][0]['text']
    system_prompt = client.calls[0]['messages'][0]['content']
    assert "LATEST EXPLICIT REQUEST" in system_prompt
    assert "Turn this program into multiplication" in user_prompt
    assert "old terminal error" in system_prompt


def test_secondary_findings_require_evidence_and_impact():
    rows = [{"evidence": "Batch size is highlighted", "impact": "Validation will still fail"}]
    report = parse_response(json.dumps({"related_issues": [None, {}, *rows, *rows]}))
    assert report["related_issues"] == rows
    assert parse_response("{}")["related_issues"] == []


def test_hotkey_registration_uses_special_enter_key(monkeypatch):
    from threading import Event
    registered={}
    class Listener:
        def __init__(self, hotkeys):
            registered.update(hotkeys)
            self.alive=False
        def start(self):
            self.alive=True
        def is_alive(self):
            return self.alive
    monkeypatch.setitem(sys.modules,"pynput",SimpleNamespace(keyboard=SimpleNamespace(GlobalHotKeys=Listener)))
    agent=desktop.DesktopAgent.__new__(desktop.DesktopAgent)
    agent.listener=None
    agent.stop=Event()
    agent.approve=Event()
    agent.status=SimpleNamespace(set=lambda msg:pytest.fail(msg))
    assert agent.ensure_hotkeys()
    assert set(registered)=={"<ctrl>+<alt>+<shift>+s","<ctrl>+<alt>+<shift>+<enter>"}
    registered["<ctrl>+<alt>+<shift>+<enter>"]()
    assert agent.approve.is_set()
    registered["<ctrl>+<alt>+<shift>+s"]()
    assert agent.stop.is_set()
