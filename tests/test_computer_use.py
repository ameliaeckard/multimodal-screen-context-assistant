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



def grounded_action(kind, **fields):
    return action(kind,target="Question title",expected="Visible intended change",**fields)


def test_grounded_actions_require_target_and_expected():
    with pytest.raises(ValueError,match="Missing fields"):
        parse_action(action("click",x=1,y=2),frame(),grounded=True)
    a=parse_action(grounded_action("replace_text",text="Age"),frame(),grounded=True)
    assert a["text"]=="Age"


def test_visual_review_refines_target_and_verifies_after_execution():
    order=[]
    replies=iter([grounded_action("click",x=100,y=100),grounded_action("done")])
    def choose(f,history,correction):
        order.append(("choose",history))
        return next(replies)
    def review(stage,a,before,after):
        order.append((stage,a["action"]))
        if stage=="ground":
            return {"status":"ready","risk":"normal","reason":"Visible title","x":105,"y":110}
        return {"status":"verified","reason":"Visible result"}
    def execute(a,f):
        order.append(("execute",a["x"],a["y"]))
    result=run_agent("edit",frame,choose,SimpleNamespace(execute=execute),lambda a:True,
                     threading.Event(),review=review)
    assert result=="Visible result"
    assert order[1:4]==[("ground","click"),("execute",105,110),("verify","click")]
    assert order[4][1][0]["outcome"]=="verified"
    assert order[-1]==("done","done")


def test_grounding_blocked_does_not_click_and_reports_reason():
    executed=[]
    notes=[]
    def choose(f,h,correction):
        notes.append(correction)
        return grounded_action("click",x=10,y=10)
    result=run_agent("edit",frame,choose,SimpleNamespace(execute=lambda *a:executed.append(a)),
        lambda a:True,threading.Event(),
        review=lambda *a:{"status":"blocked","reason":"Target not visible","risk":"normal"})
    assert not executed and "could not ground" in result
    assert "Target not visible" in notes[1]


def test_failed_action_feedback_drives_recovery_and_done_is_verified():
    notes=[]
    replies=iter([grounded_action("click",x=10,y=10),grounded_action("done")])
    def choose(f,h,correction):
        notes.append(correction)
        return next(replies)
    def review(stage,a,before,after):
        if stage=="ground":
            return {"status":"ready","risk":"normal","reason":"Visible","x":10,"y":10}
        return {"status":"failed","reason":"Wrong field opened"}
    result=run_agent("edit",frame,choose,SimpleNamespace(execute=lambda *a:None),lambda a:True,
                     threading.Event(),review=review)
    assert "Wrong field opened" in notes[1]
    assert "not visually verified" in result


@pytest.mark.parametrize("selected",[True,False])
def test_replacement_selects_first_and_never_pastes_when_selection_uncertain(selected):
    calls=[]
    replies=iter([grounded_action("replace_text",text="Age"),grounded_action("done")] if selected else [grounded_action("replace_text",text="Age")]*3)
    def review(stage,a,before,after):
        calls.append(stage)
        if stage in ("ground","selection"):
            return {"status":"ready" if stage=="ground" or selected else "blocked",
                    "risk":"normal","reason":"Visible selection" if selected else "Selection unclear"}
        return {"status":"verified","reason":"Age is visible"}
    backend=SimpleNamespace(select_all=lambda:calls.append("select_all"),
        execute=lambda a,f:calls.append(("paste",a["text"])))
    result=run_agent("Rename field",frame,lambda *args:next(replies),backend,lambda a:True,
                     threading.Event(),review=review)
    assert calls[:3]==["ground","select_all","selection"]
    if selected:
        assert calls[3:]==[("paste","Age"),"verify","done"]
    else:
        assert calls==["ground","select_all","selection"]*3 and "no replacement pasted" in result


def test_uncertain_text_result_never_repeats_paste():
    calls=[]
    def review(stage,a,before,after):
        return {"status":"ready","risk":"normal","reason":"Correct field focused"} if stage=="ground" else {"status":"uncertain","reason":"Text unreadable"}
    result=run_agent("insert",frame,lambda *args:grounded_action("type_text",text="Age"),
        SimpleNamespace(execute=lambda *args:calls.append("paste")),lambda a:True,
        threading.Event(),review=review)
    assert calls==["paste"] and "could not be visually verified" in result


def test_crop_grounding_translates_zoomed_coordinates():
    from src.computer_use import review_model
    answer={"status":"ready","risk":"normal","reason":"Visible target","x":360,"y":350}
    endpoint=SimpleNamespace(create=lambda **kwargs:SimpleNamespace(choices=[
        SimpleNamespace(message=SimpleNamespace(content=json.dumps(answer)))]))
    client=SimpleNamespace(chat=SimpleNamespace(completions=endpoint))
    a=parse_action(grounded_action("click",x=400,y=225),frame(),grounded=True)
    refined=review_model(client,"fake","edit","ground",a,frame())
    assert (refined["x"],refined["y"])==(410,230)



def test_selection_review_accepts_inherited_risk_and_retries_bad_json():
    from src.computer_use import review_model
    replies=iter([{"status":"verified","reason":"Selected"},
                  {"status":"ready","reason":"The intended title is highlighted"}])
    requests=[]
    def create(**kwargs):
        requests.append(kwargs)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(next(replies))))])
    client=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    a=parse_action(grounded_action("replace_text",text="Age"),frame(),grounded=True)
    result=review_model(client,"fake","rename","selection",a,frame(),frame())
    assert result["status"]=="ready" and result["risk"]=="normal"
    assert len(requests)==2
    assert "status must be ready or blocked" in str(requests[1])


def test_negative_selection_review_is_not_retried():
    from src.computer_use import review_model
    calls=[]
    def create(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(
            {"status":"blocked","reason":"Entire editor is selected"})))])
    client=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    a=parse_action(grounded_action("replace_line",old_text="def f()",text="def f():"),frame(),grounded=True)
    result=review_model(client,"fake","fix syntax","selection",a,frame(),frame())
    assert result["status"]=="blocked" and len(calls)==1


def test_replace_line_preserves_scope_and_verifies_before_paste():
    calls=[]
    a=grounded_action("replace_line",old_text="def sum(a, b)",text="def sum(a, b):")
    replies=iter([a,grounded_action("done")])
    def review(stage,action,before,after):
        calls.append(stage)
        return {"status":"ready" if stage in ("ground","selection") else "verified",
                "risk":"normal","reason":"Visible line"}
    backend=SimpleNamespace(select_line=lambda:calls.append("select_line"),
        select_all=lambda:pytest.fail("must not select whole document"),
        execute=lambda a,f:calls.append(("paste",a["text"])))
    result=run_agent("fix syntax",frame,lambda *args:next(replies),backend,lambda a:True,
                     threading.Event(),review=review)
    assert calls==["ground","select_line","selection",("paste","def sum(a, b):"),"verify","done"]
    assert result=="Visible line"
    with pytest.raises(ValueError,match="Line replacement"):
        parse_action(grounded_action("replace_line",old_text="a\nb",text="c"),frame(),grounded=True)


def test_line_selection_uses_home_shift_end_not_select_all():
    calls=[]
    gui=SimpleNamespace(press=lambda *a,**kw:calls.append((a,kw)),
        hotkey=lambda *a:calls.append(a))
    backend=InputBackend(threading.Event(),gui=gui,clipboard=SimpleNamespace())
    backend.select_line()
    assert calls==[(("home",),{"presses":2,"interval":.05}),("shift","end")]


def test_selection_failure_can_replan_to_local_edit():
    calls=[]
    notes=[]
    replies=iter([grounded_action("replace_text",text="Age"),
                  grounded_action("replace_line",old_text="def f()",text="def f():"),
                  grounded_action("done")])
    def choose(f,h,correction):
        notes.append(correction)
        return next(replies)
    def review(stage,a,before,after):
        if stage=="selection" and a["action"]=="replace_text":
            return {"status":"blocked","reason":"Wrong selection","risk":"normal"}
        return {"status":"ready" if stage in ("ground","selection") else "verified",
                "risk":"normal","reason":"Visible result"}
    backend=SimpleNamespace(select_all=lambda:calls.append("select_all"),
        select_line=lambda:calls.append("select_line"),execute=lambda a,f:calls.append(a["text"]))
    result=run_agent("fix",frame,choose,backend,lambda a:True,threading.Event(),review=review)
    assert calls==["select_all","select_line","def f():"]
    assert "Wrong selection" in notes[1] and result=="Visible result"


def test_step_field_and_replace_line_click_point_are_validated():
    a=parse_action(grounded_action("click",x=10,y=10,step=2),frame(),grounded=True)
    assert a["step"]==2
    with pytest.raises(ValueError):
        parse_action(grounded_action("click",x=10,y=10,step=0),frame(),grounded=True)
    a=parse_action(grounded_action("replace_line",old_text="def f()",text="def f():",x=30,y=40),frame(),grounded=True)
    assert (a["x"],a["y"])==(30,40)
    with pytest.raises(ValueError):
        parse_action(grounded_action("replace_line",old_text="def f()",text="def f():",x=30),frame(),grounded=True)


def verified_review(stage,a,before,after):
    if stage=="ground":
        out={"status":"ready","risk":"normal","reason":"Visible"}
        if "x" in a:
            out.update(x=a["x"],y=a["y"])
        return out
    return {"status":"verified","reason":"Question added"}


def test_same_area_after_verified_click_is_blocked_and_next_step_runs():
    executed,notes=[],[]
    replies=iter([grounded_action("click",x=100,y=100,step=1),
                  grounded_action("click",x=110,y=95,step=1),
                  grounded_action("click",x=300,y=200,step=2),
                  grounded_action("done")])
    def choose(f,h,correction):
        notes.append(correction)
        return next(replies)
    result=run_agent("create question",frame,choose,
        SimpleNamespace(execute=lambda a,f:executed.append((a["x"],a["y"]))),
        lambda a:True,threading.Event(),review=verified_review)
    assert executed==[(100,100),(300,200)]
    assert "already used this exact area" in notes[2] and "NEXT plan step" in notes[2]
    assert result=="Question added"


def test_same_area_with_new_step_is_allowed_and_repeated_blocks_stop():
    executed=[]
    replies=iter([grounded_action("click",x=100,y=100,step=1),grounded_action("click",x=100,y=100,step=3),
                  grounded_action("done")])
    run_agent("t",frame,lambda *a:next(replies),SimpleNamespace(execute=lambda a,f:executed.append(a["step"])),
              lambda a:True,threading.Event(),review=verified_review)
    assert executed==[1,3]
    executed.clear()
    result=run_agent("t",frame,lambda *a:grounded_action("click",x=100,y=100),
        SimpleNamespace(execute=lambda a,f:executed.append(1)),lambda a:True,threading.Event(),review=verified_review)
    assert executed==[1] and "already handled" in result


def test_failed_spot_is_not_clicked_a_third_time():
    executed,notes=[],[]
    def review(stage,a,before,after):
        if stage=="ground":
            return {"status":"ready","risk":"normal","reason":"Visible","x":a["x"],"y":a["y"]}
        return {"status":"failed" if a["action"]=="click" else "verified","reason":"Nothing opened"}
    replies=iter([grounded_action("click",x=50,y=50),grounded_action("click",x=52,y=48),
                  grounded_action("click",x=50,y=50),grounded_action("done")])
    def choose(f,h,c):
        notes.append(c)
        return next(replies)
    run_agent("t",frame,choose,SimpleNamespace(execute=lambda a,f:executed.append(a["x"])),
              lambda a:True,threading.Event(),review=review)
    assert executed==[50,52]
    assert "tried twice" in notes[3]


def test_replace_line_with_point_clicks_line_before_selecting():
    calls=[]
    a=grounded_action("replace_line",old_text="return (a + b)",text="    return (a + b)",x=40,y=60)
    replies=iter([a,grounded_action("done")])
    def review(stage,action,before,after):
        calls.append(stage)
        out={"status":"ready" if stage in ("ground","selection") else "verified","risk":"normal","reason":"Line fixed"}
        if stage=="ground":
            out.update(x=42,y=61)
        return out
    backend=SimpleNamespace(click_at=lambda act,f:calls.append(("click",act["x"],act["y"])),
        select_line=lambda:calls.append("select_line"),
        execute=lambda act,f:calls.append(("paste",act["text"],"x" in act)))
    result=run_agent("fix",frame,lambda *args:next(replies),backend,lambda a:True,threading.Event(),review=review)
    assert calls==["ground",("click",42,61),"select_line","selection",("paste","    return (a + b)",False),"verify","done"]
    assert result=="Line fixed"


def test_settle_waits_for_animation_to_finish():
    from src.computer_use import settle
    frames=iter([frame("white"),frame("black"),frame("gray"),frame("gray")])
    stop=threading.Event()
    shot=settle(lambda:next(frames),stop,first=0,interval=0)
    assert shot.png==frame("gray").png
