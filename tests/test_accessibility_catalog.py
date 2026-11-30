import threading
from contextlib import contextmanager
from types import SimpleNamespace

import pytest
from src import computer_use as cu, execution_result as ex
from src.window_actions import WindowActions, UnsupportedControl


def binding(name="Output directory", runtime=(1,)):
    return {"type":"Edit", "name":name, "runtime_id":runtime,
            "handle":0, "rectangle":(10, 20, 90, 40)}


def test_catalog_plan_resolves_exact_control_not_model_pixels():
    b = binding()
    catalog = [{"id":"c1","x":50,"y":30,"binding":b}]
    plan = cu.resolve_catalog_plan({"steps":[{"kind":"click","control_id":"c1","x":999,"y":999},
        {"kind":"key","key":"ctrl+a"},{"kind":"type","text":"demo:/output"}]}, catalog, 100, 100)
    assert plan["steps"][0] == {"kind":"click","x":50,"y":30}
    assert plan["catalog_bindings"] == {0:b}


@pytest.mark.parametrize("click", [{"kind":"click","x":50,"y":30}, {"kind":"click","control_id":"c99"}])
def test_catalog_rejects_unlisted_targets(click):
    with pytest.raises(ValueError):
        cu.resolve_catalog_plan({"steps":[click]}, [{"id":"c1","x":50,"y":30,"binding":binding()}], 100,100)


def test_preflight_uses_exact_catalog_identity(monkeypatch):
    b = binding()
    plan = {"target":{"hwnd":42},"capture_size":(100,100),"logical_size":(100,100),
            "steps":[{"kind":"click","x":50,"y":30},{"kind":"key","key":"ctrl+a"},
                     {"kind":"type","text":"demo:/output"}], "catalog_bindings":{0:b}}
    class Backend:
        def bind(self,x,y,expected=None):
            assert expected == b
            return expected
    @contextmanager
    def backend(*args):
        yield Backend()
    monkeypatch.setattr(ex,"open_backend",backend)
    assert ex.prepare_review(plan)["bindings"] == {0:b}


def test_preflight_failure_explains_safe_local_reason(monkeypatch):
    @contextmanager
    def backend(*args):
        raise UnsupportedControl("Reviewed control changed.")
        yield
    monkeypatch.setattr(ex,"open_backend",backend)
    result = ex.prepare_review({"target":{},"capture_size":(100,100),"logical_size":(100,100),
                                "steps":[{"kind":"click","x":1,"y":2}]})
    assert result["steps"] == []
    assert "Reviewed control changed" in result["uncertainty"]


def mock_window(infos):
    w = WindowActions.__new__(WindowActions)
    w.target = {"hwnd":42}
    w.check_target = lambda: None
    root = SimpleNamespace(descendants=lambda **kw:infos)
    def forbidden_global(*args):
        pytest.fail("global hit-test used instead of exact target identity")
    class Info:
        def __new__(cls, hwnd):
            assert hwnd == 42
            return root
        from_point = staticmethod(forbidden_global)
    w.info_class = Info
    w._eligible_wrapper = lambda info: info
    w.fingerprint = lambda control: control
    return w


def test_bound_control_ignores_iris_overlay_and_matches_exact_identity():
    b = binding()
    w = mock_window([binding(runtime=(2,)),b])
    assert w._control(50,30,b) == b


@pytest.mark.parametrize("infos,point", [([binding(runtime=(2,))],(50,30)),
                                          ([binding(),binding()],(50,30)),
                                          ([binding()],(5,5))])
def test_bound_control_rejects_changed_ambiguous_or_off_control(infos,point):
    w = mock_window(infos)
    with pytest.raises(UnsupportedControl):
        w._control(*point,binding())


def test_inventory_uses_only_registered_control_types_and_preserves_valid_fields():
    from src.window_actions import SUPPORTED_TYPES
    w = WindowActions.__new__(WindowActions)
    w.target = {"hwnd":42, "rect":(0,0,100,100)}
    w.source_size = (100,100)
    w.known_types = {"Button","Edit","CheckBox","DataItem","ListItem","RadioButton"}
    w.provider_errors = (KeyError, RuntimeError, AttributeError)
    w.check_target = lambda: None
    requested = []
    b = binding()
    def descendants(control_type):
        requested.append(control_type)
        if control_type == "Button":
            raise KeyError("provider lookup unavailable")
        if control_type == "Edit":
            return [b]
        return []
    w.info_class = lambda hwnd: SimpleNamespace(descendants=descendants)
    w._eligible_wrapper = lambda info: info
    w.fingerprint = lambda control: control
    rows = w.catalog()
    assert "ToggleButton" not in SUPPORTED_TYPES
    assert "ToggleButton" not in requested
    assert rows == [{"id":"c1","x":50,"y":30,"binding":b}]


def test_model_request_uses_inventory_and_resolves_native_edit():
    import json
    b = binding()
    def create(**kwargs):
        assert "control_id" in kwargs["messages"][0]["content"]
        assert "Output directory" in str(kwargs["messages"][1])
        response = {"summary":"Fix directory", "steps":[
            {"kind":"click","control_id":"c1"},{"kind":"key","key":"ctrl+a"},
            {"kind":"type","text":"demo:/output"}]}
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(response)))])
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    plan = cu.request_plan(b"mock", client, model="fake", issue="Fix directory", context="",
                           width=100,height=100,catalog=[{"id":"c1","x":50,"y":30,"binding":b}])
    assert plan["catalog_bindings"] == {0:b}
    assert plan["steps"][-1]["text"] == "demo:/output"


def test_replacements_expand_before_binding_and_reject_wrong_control():
    field = {"id": "c1", "x": 50, "y": 30, "binding": binding()}
    button = {"id": "c2", "x": 90, "y": 60, "binding": dict(binding(), type="Button")}
    raw = {"steps": [{"kind": "replace", "control_id": "c1", "text": "new name"},
                     {"kind": "click", "control_id": "c2"}]}
    plan = cu.resolve_catalog_plan(raw, [field, button], 100, 100)
    assert [step["kind"] for step in plan["steps"]] == ["click", "key", "type", "click"]
    assert plan["catalog_bindings"] == {0: field["binding"], 3: button["binding"]}
    raw["steps"][0]["control_id"] = "c2"
    with pytest.raises(ValueError, match="editable"):
        cu.resolve_catalog_plan(raw, [field, button], 100, 100)


def test_delayed_provider_readback_never_repeats_write(monkeypatch):
    class AsyncValue:
        def __init__(self):
            self.writes = []
            self.values = iter(["prior", "prior", "new"])

        def SetValue(self, text):
            self.writes.append(text)

        @property
        def CurrentValue(self):
            return next(self.values)

    backend = WindowActions.__new__(WindowActions)
    backend.selected = object()
    backend.selected_binding = {"pattern": "value"}
    backend.replace_all = True
    value = AsyncValue()
    backend._check_control = lambda control: None
    backend.fingerprint = lambda control: backend.selected_binding
    backend.edit_interface = lambda control, pattern: value
    monkeypatch.setattr("src.window_actions.time.sleep", lambda seconds: None)
    backend.type("new")
    assert value.writes == ["new"] and not backend.replace_all


def test_cold_web_window_waits_for_page_and_prioritizes_its_fields(monkeypatch):
    window = WindowActions.__new__(WindowActions)
    window.target = {"hwnd": 42}
    window.web_window = True
    window.check_target = lambda: None
    window.known_types = {"Edit", "Button"}
    window.provider_errors = (RuntimeError,)
    page = SimpleNamespace(visible=True, descendants=lambda control_type: [control_type])
    attempts = iter([[], [page]])

    def descendants(control_type):
        assert control_type == "Document", "Browser chrome must stay out of page proposals"
        return next(attempts)

    window.info_class = lambda hwnd: SimpleNamespace(descendants=descendants)
    monkeypatch.setattr("src.window_actions.time.sleep", lambda delay: None)
    assert list(window._target_elements()) == ["Edit", "Button"]


def test_shorthand_cannot_replace_nonempty_or_retarget_to_another_field():
    field = {"id": "c1", "x": 50, "y": 30, "binding": binding()}
    other = dict(field, id="c2", binding=binding(runtime=(2,)))
    click = {"kind": "click", "control_id": "c1"}
    for text in [{"kind": "type", "text": "answer"},
                 {"kind": "type", "control_id": "c2", "text": "answer"}]:
        with pytest.raises(ValueError):
            cu.resolve_catalog_plan({"steps": [click, text]}, [field, other], 100, 100)


def test_multiline_wrong_field_explains_how_to_expose_editor_controls():
    field = {"id": "c1", "x": 50, "y": 30, "binding": binding()}
    raw = {"steps": [{"kind": "replace", "control_id": "c1", "text": "line one\nline two"}]}
    with pytest.raises(ValueError, match="open Iris editor controls"):
        cu.resolve_catalog_plan(raw, [field], 100, 100)
