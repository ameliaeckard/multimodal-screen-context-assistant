from types import SimpleNamespace
import pytest
from src.capture_permission import CapturePermission


def test_revoked_permission_blocks_every_new_request_even_after_regrant():
    calls = []
    resource = SimpleNamespace(create=lambda **kw: calls.append(kw))
    client = SimpleNamespace(chat=SimpleNamespace(completions=resource),
                             audio=SimpleNamespace(transcriptions=resource))
    old = CapturePermission()
    guarded = old.wrap_client(client)
    guarded.chat.completions.create(model="fake")
    old.revoke()
    new = CapturePermission()
    for endpoint in (guarded.chat.completions, guarded.audio.transcriptions):
        with pytest.raises(PermissionError):
            endpoint.create(model="fake")
    new.wrap_client(client).audio.transcriptions.create(model="fake")
    assert len(calls) == 2
