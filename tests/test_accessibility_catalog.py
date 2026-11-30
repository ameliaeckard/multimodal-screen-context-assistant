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
