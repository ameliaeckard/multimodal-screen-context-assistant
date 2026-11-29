"""Revocable per-operation consent for image and audio API requests."""
from threading import Event
from types import SimpleNamespace


class CapturePermission:
    def __init__(self):
        self._revoked = Event()

    @property
    def active(self):
        return not self._revoked.is_set()

    def revoke(self):
        self._revoked.set()

    def check(self):
        if not self.active:
            raise PermissionError("Capture permission withdrawn; no new request allowed.")

    def wrap_client(self, client):
        # Check before each SDK call, including each video transcription segment.
        # An already-started request cannot be recalled.
        def guard(resource):
            def create(*args, **kwargs):
                self.check()
                return resource.create(*args, **kwargs)
            return SimpleNamespace(create=create)
        return SimpleNamespace(
            chat=SimpleNamespace(completions=guard(client.chat.completions)),
            audio=SimpleNamespace(transcriptions=guard(client.audio.transcriptions)),
        )
