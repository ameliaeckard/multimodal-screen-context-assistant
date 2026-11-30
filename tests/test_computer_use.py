# -------------------------
# Last Edited by: Amelia on 11/30/2026
# Tests the new visual action loop, coordinate scaling, and cancellation. The model and input backend are mocked without using network or physical hardware.
# -------------------------
import json
import threading
from io import BytesIO
from types import SimpleNamespace
import pytest
from PIL import Image, ImageDraw
from src.computer_use import ScreenFrame, capture_screen, parse_action, run_agent, InputBackend, same_screen, gridded_png


def action(kind, **fields):
    return json.dumps({"action":kind,"reason":"test action","risk":"normal", **fields})


def frame(color="white"):
    buf = BytesIO()
    Image.new("RGB", (800, 450), color).save(buf, format="PNG")
    return ScreenFrame(buf.getvalue(), 800, 450, 1600, 900)


@pytest.mark.parametrize("physical,logical,max_width,expected", [
    ((1920,1080),(1920,1080),960,(960,540)),
    ((2880,1800),(1440,900),1440,(720,450)),
    ((2880,1800),(1440,900),2880,(720,450)),
    ((2000,1250),(1600,1000),1600,(800,500)),
])
def test_scale_downsample_and_retina(physical,logical,max_width,expected):
    gui = SimpleNamespace(screenshot=lambda: Image.new("RGB", physical), size=lambda: logical)
    f = capture_screen(gui, max_width=max_width)
    assert f.point(f.width//2, f.height//2) == expected
    assert f.point(0,0) == (0,0)
    assert f.point(f.width-1,f.height-1)[0] < logical[0]


@pytest.mark.parametrize("raw", [
    "not JSON", "[]", '{"action":"click","action":"done"}',
    action("click", x=-1,y=5), action("click",x=800,y=0),
    action("click",x=True,y=5), action("drag",x=5,y=5,to_x=800,to_y=1),
    action("hotkey", keys=[]), action("wait",seconds=6),
    action("wait",seconds=float("nan")), action("unknown"),
    action("click",x=5,y=5,extra=1),
])
def test_strict_action_validation(raw):
    with pytest.raises((ValueError, TypeError)):
        parse_action(raw, frame())


def test_unrestricted_normal_shortcuts_and_multiline_text():
    for keys in (["ctrl","a"],["ctrl","s"],["ctrl","v"],["tab"],["enter"],["command","c"]):
        assert parse_action(action("hotkey",keys=keys),frame())["keys"] == keys
    assert parse_action(action("type_text",text="def f():\n    return 2"),frame())["text"].endswith("2")


def harness(responses, *, cap=40, confirm=lambda a: True, stop=None, after=None, frames=None):
    stop = stop or threading.Event()
    responses = iter(responses)
    frames = iter(frames) if frames is not None else None
    calls, executed = [], []
    def capture():
        calls.append("capture")
        return next(frames) if frames is not None else frame()
    def choose(f, history, correction):
        calls.append(("choose",bool(correction),len(history)))
        return next(responses)
    def execute(a,f):
        executed.append(a["action"])
        if after:
            after(stop)
    result=run_agent("edit",capture,choose,SimpleNamespace(execute=execute),confirm,stop,max_steps=cap)
    return result,calls,executed


def test_reobserve_after_each_action_and_done():
    result,calls,executed=harness([action("click",x=20,y=30),action("type_text",text="hello"),action("done")])
    assert result == "test action"
    assert executed == ["click","type_text"]
    assert calls == ["capture",("choose",False,0),"capture",("choose",False,1),"capture",("choose",False,2)]


def test_invalid_json_retry_once_and_then_stop():
    result,calls,executed=harness(["bad","bad"])
    assert "invalid action JSON twice" in result
    assert calls == ["capture",("choose",False,0),("choose",True,0)]
    assert not executed
    result,_,executed=harness(["bad",action("click",x=1,y=2),action("done")])
    assert executed == ["click"]


def test_cap_and_cancellation():
    result,_,executed=harness([action("click",x=1,y=2)]*2,cap=2)
    assert "2-step limit" in result and len(executed)==2
    result,_,executed=harness([action("click",x=1,y=2)],after=lambda stop:stop.set())
    assert result=="Stopped." and executed==["click"]
    stop=threading.Event()
    stop.set()
    assert harness([],stop=stop)[2]==[]


def test_confirmation_denied_and_approved():
    risky=action("click",x=1,y=2,risk="irreversible")
    prompts=[]
    def reject(a):
        prompts.append(a)
        return False
    result,_,executed=harness([risky],confirm=reject)
    assert "not approved" in result and len(prompts)==1 and not executed
    result,_,executed=harness([risky,action("done")])
    assert executed==["click"]
    result,_,executed=harness([risky],frames=[frame(),frame("black")])
    assert "screen changed" in result and not executed


def test_backend_uses_scaled_coordinates_and_normal_hotkeys():
    calls=[]
    position=[(100,100)]
    def move(*p, **kwargs):
        position[0]=p
        calls.append(("move",p))
    gui=SimpleNamespace(position=lambda:position[0],moveTo=move,
        click=lambda:calls.append(("click",)),hotkey=lambda *k:calls.append(("hotkey",k)),
        KEYBOARD_KEYS=["ctrl","s"])
    clipboard=SimpleNamespace(paste=lambda:"old",copy=lambda value:None)
    backend=InputBackend(threading.Event(),gui=gui,clipboard=clipboard)
    backend.execute(parse_action(action("click",x=400,y=225),frame()),frame())
    backend.execute(parse_action(action("hotkey",keys=["ctrl","s"]),frame()),frame())
    assert calls[calls.index(("click",))-1] == ("move",(800,450))
    assert position[0] == (100,100)
    assert calls[-1] == ("hotkey",("ctrl","s"))


def test_whole_number_floats_and_detailed_validation():
    a=parse_action(action("click",x=40.0,y=50.0),frame())
    assert type(a["x"]) is int and a["y"] == 50
    with pytest.raises(ValueError,match="whole pixel"):
        parse_action(action("click",x=40.5,y=50),frame())
    with pytest.raises(ValueError,match="unexpected fields"):
        parse_action(action("click",x=40,y=50,extra=1),frame())


def test_retry_feedback_contains_actual_reason_and_preview():
    corrections=[]
    replies=iter([action("click",x=900,y=30),action("click",x=2,y=3,extra=1)])
    def choose(f, history, correction):
        corrections.append(correction)
        return next(replies)
    result=run_agent("test",frame,choose,SimpleNamespace(execute=lambda *a:pytest.fail("unexpected action")),
        lambda a:True,threading.Event())
    assert "whole pixel" in corrections[1]
    assert "unexpected fields" in result and '"extra": 1' in result


def test_repeated_actions_stop_before_fourth_execution():
    repeated=action("click",x=2,y=3)
    result,_,executed=harness([repeated]*4)
    assert "three times" in result and len(executed)==3
    result,_,executed=harness([repeated]*3+[action("done")])
    assert result=="test action" and len(executed)==3


def modified_frame(rect):
    base=frame()
    image=Image.open(BytesIO(base.png)).convert("RGB")
    ImageDraw.Draw(image).rectangle(rect,fill="black")
    buffer=BytesIO()
    image.save(buffer,format="PNG")
    return ScreenFrame(buffer.getvalue(),base.width,base.height,base.logical_width,base.logical_height)


def test_confirmation_ignores_small_distant_change_but_not_target_change():
    a=parse_action(action("click",x=400,y=225,risk="irreversible"),frame())
    assert same_screen(frame(),modified_frame((5,5,45,20)),a)
    assert not same_screen(frame(),modified_frame((390,215,410,235)),a)
    assert not same_screen(frame(),frame("black"),a)


def test_grid_keeps_coordinate_space():
    f=frame()
    with Image.open(BytesIO(gridded_png(f))) as im:
        assert im.size==(f.width,f.height)
    assert f.point(400,225)==(800,450)


def test_user_pointer_takeover_does_not_click_or_restore():
    position=[(100,100)]
    calls=[]
    def move(*p, **kwargs):
        position[0]=p
        calls.append(p)
    gui=SimpleNamespace(position=lambda:position[0],moveTo=move,click=lambda:pytest.fail("unexpected click"))
    stop=threading.Event()
    backend=InputBackend(stop,gui=gui,clipboard=SimpleNamespace())
    backend.arm_pointer()
    position[0]=(170,170)
    result=run_agent("test",frame,lambda *args:action("click",x=1,y=2),backend,lambda a:True,stop)
    assert "you moved the mouse" in result and not calls and position[0]==(170,170)
