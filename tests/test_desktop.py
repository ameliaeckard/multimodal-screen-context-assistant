import json
from types import SimpleNamespace
from desktop import parse_response, python_syntax_hint, ask_model

SAMPLE = 'def greet_user(name)\n    print("Hello, " + name)\n\ngreet_user("Alex")'


def test_missing_colon_is_identified():
    hint = python_syntax_hint(SAMPLE)
    assert 'colon' in hint.lower()
    assert 'def greet_user(name):' in hint


def test_valid_code_has_no_syntax_warning():
    assert python_syntax_hint(SAMPLE.replace('def greet_user(name)\n', 'def greet_user(name):\n')) == ''


def test_response_parsing_preserves_transcription():
    raw = json.dumps({'screen_text': SAMPLE, 'code': SAMPLE, 'evidence': 'No colon visible',
                      'explanation': 'Possible syntax error', 'fix': 'Add colon', 'uncertainty': ''})
    assert parse_response(raw)['screen_text'] == SAMPLE


def test_model_gets_image_question_and_explicit_json_mode():
    calls = []
    def create(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps({
            'screen_text': SAMPLE, 'code': SAMPLE, 'evidence': 'Missing colon',
            'explanation': 'Syntax error', 'fix': 'Add :', 'uncertainty': ''})))])
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    result = ask_model(b'fake PNG', client, question='Why does this fail?')
    assert 'colon' in result['syntax_hint'].lower()
    assert 'Why does this fail?' in calls[0]['messages'][1]['content'][0]['text']
    assert calls[0]['response_format'] == {'type': 'json_object'}
    assert calls[0]['messages'][1]['content'][1]['image_url']['url'].startswith('data:image/png;base64,')


def test_no_hotword_or_background_mic():
    import desktop
    assert not hasattr(desktop, 'heard_wake_phrase')
    assert callable(desktop.main)
