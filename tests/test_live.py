import io
from types import SimpleNamespace
import pytest
from PIL import Image, ImageDraw
from src.live import capture_primary, classify_visible_text, observe_model, screen_changed


def test_capture_requires_permission():
    with pytest.raises(PermissionError):
        capture_primary()


def test_model_requires_upload_permission():
    with pytest.raises(PermissionError):
        observe_model(b"img", None)


def test_visible_errors_do_not_invent_semantics():
    assert classify_visible_text("Clean Python editor") == []
    issues = classify_visible_text("Traceback: NameError: x is not defined")
    assert issues[0]["category"] == "runtime"
    assert issues[0]["status"] == "visible"
    assert classify_visible_text("This field is required")[0]["category"] == "ui"


def test_small_screen_state_change():
    def shot(text):
        im = Image.new("RGB", (640, 360), "white")
        ImageDraw.Draw(im).text((40, 60), text, fill="black")
        out = io.BytesIO(); im.save(out, "PNG"); return out.getvalue()
    draft, saved = shot("DRAFT"), shot("SAVED")
    assert screen_changed(None, draft)
    assert not screen_changed(draft, draft)
    assert screen_changed(draft, saved)


def test_model_contract():
    class Client:
        def __init__(self):
            self.calls=[]
            self.chat=SimpleNamespace(completions=self)
        def create(self, **kw):
            self.calls.append(kw)
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='{"summary":"VS Code is open","issues":[]}'))])
    client = Client()
    result = observe_model(b"fakejpeg", client, authorized_upload=True)
    assert result["summary"] == "VS Code is open"
    assert client.calls[0]["messages"][0]["content"][1]["type"] == "image_url"
