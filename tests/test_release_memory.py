from src.context_memory import SessionMemory
from src.capture_permission import CapturePermission


def observe(memory, app, task, evidence="", status="issue", question=""):
    memory.record({"application":app, "task":task, "evidence":evidence,
                   "status":status, "user_question":question})


def test_task_switch_does_not_inherit_goal_or_conversation():
    memory = SessionMemory()
    memory.note_user_goal("I want to correct my budget")
    observe(memory, "Spreadsheet", "Budget totals", "Broken formula", question="Correct my budget")
    memory.record_exchange("Why?", "The formula omits a row.")
    assert "omits a row" in memory.context("Why?")
    observe(memory, "Browser", "Read recipes", status="no_issue")
    assert "correct my budget" not in memory.context("What now?")
    assert "omits a row" not in memory.context("What now?")
    assert "Broken formula" not in memory.context("What now?")
    assert any(e.evidence == "Broken formula" for e in memory.recall("previous budget formula"))
    observe(memory, "Spreadsheet.exe", "Budget totals", "New totals")
    assert "correct my budget" in memory.context()
    assert "omits a row" in memory.context()
    memory.clear()
    assert memory.graph()["contexts"] == {}
    assert memory.graph()["exchanges"] == []


def test_distinct_error_classes_not_same_problem():
    memory = SessionMemory()
    memory.record({"application":"Editor", "task":"Edit script", "status":"issue",
                   "evidence":"SyntaxError line invalid expression missing value"}, now=100)
    memory.record({"application":"Editor", "task":"Edit script", "status":"no_issue"}, now=110)
    memory.record({"application":"Editor.exe", "task":"Edit script", "status":"issue",
                   "evidence":"NameError line invalid expression missing value"}, now=120)
    assert memory.recurrence(now=120) is None


def test_recurrence_normalizes_app_and_clear():
    memory = SessionMemory()
    for app,status,t in [("Editor","issue",100),("Editor.exe","no_issue",120),("EDITOR","issue",140)]:
        memory.record({"application":app,"task":"Edit script","status":status,
                       "evidence":"Missing required field" if status=="issue" else ""}, now=t)
    assert memory.recurrence(now=140)["count"] == 2
    memory.clear()
    assert memory.recurrence(now=140) is None


def test_revoked_generation_cannot_be_reactivated():
    old = CapturePermission()
    old.revoke()
    new = CapturePermission()
    assert new.active and not old.active


def test_workspace_filters_old_goal_before_new_model_response():
    memory = SessionMemory()
    memory.note_user_goal("I want to fix the budget")
    memory.record({"application":"Editor","task":"Budget totals","workspace":"10:1",
                   "status":"issue","evidence":"Broken formula","user_question":"fix budget"})
    memory.record_exchange("Why?", "Old budget answer")
    assert "Old budget answer" not in memory.context("What is this?", workspace="10:2")
    assert "fix the budget" not in memory.context("What is this?", workspace="10:2")
    assert "Old budget answer" in memory.context("Why?", workspace="10:1")


def test_signoff_excludes_previous_conversation_by_default():
    memory = SessionMemory()
    observe(memory, "Editor", "Script", "Old error")
    memory.record_exchange("Explain", "Previous answer")
    memory.end_conversation()
    assert "Previous answer" not in memory.context("What now?")
    assert "Previous answer" in memory.context("What did you say earlier?")


def test_clear_invalidates_desktop_state_and_queued_result():
    import desktop
    from types import SimpleNamespace
    from queue import Queue
    from threading import Event
    agent = desktop.DesktopAgent.__new__(desktop.DesktopAgent)
    agent.memory = SessionMemory()
    observe(agent.memory, "Editor", "Script", "Old issue")
    old = CapturePermission()
    agent.permission = old
    agent.consent = SimpleNamespace(get=lambda: True)
    agent.stop_watching = lambda: None
    agent._invalidate_speech = lambda: None
    agent.voice_generation = 0
    agent.voice = None
    agent.review_dialog = None
    agent.execution_active = True
    agent.action_stop = Event()
    agent.last_execution = {"old": True}
    agent.last_result = {"old": True}
    agent.pending_plan = {"old": True}
    agent.plan_settings = ("key", "model", old)
    agent.pending_offer_at = 1
    var = SimpleNamespace(set=lambda value: None)
    agent.status = agent.issue_status = agent.query_text = var
    agent.screen_text = agent.findings = object()
    agent._set_text = lambda *a: None
    agent.overlay = SimpleNamespace(dismiss=lambda: None, hide_cursor=lambda: None)
    agent.clear_session()
    assert not old.active and agent.permission.active and agent.permission is not old
    assert agent.last_result is None and agent.pending_plan is None and agent.last_execution is None
    assert agent.memory.graph()["events"] == [] and agent.action_stop.is_set()
    agent.closed = False
    agent.busy = True
    agent.events = Queue()
    agent.current_operation = 7
    agent.events.put(("guarded_result", (old, 7, {"evidence":"stale"})))
    agent.root = SimpleNamespace(state=lambda: "normal", after=lambda *args: None)
    agent._refresh_capture_mask = lambda: None
    agent._hide_action_stop = lambda: None
    agent._enable_buttons = lambda *args: None
    agent._show_result = lambda *args: (_ for _ in ()).throw(AssertionError("stale result delivered"))
    agent._poll()
    assert agent.current_operation is None
    assert agent.last_result is None and agent.memory.graph()["events"] == []
    assert not agent.busy


def test_stale_speech_completion_cannot_offer_actions():
    import desktop
    from queue import Queue
    from types import SimpleNamespace
    agent = desktop.DesktopAgent.__new__(desktop.DesktopAgent)
    agent.closed = False
    agent.permission = CapturePermission()
    agent.speech_generation = 2
    agent.events = Queue()
    agent.events.put(("speech_done", (agent.permission, 1)))
    agent._refresh_capture_mask = lambda: None
    agent.root = SimpleNamespace(after=lambda *args: None)
    agent.propose_plan = lambda: (_ for _ in ()).throw(AssertionError("stale proposal"))
    agent._poll()


def test_old_operation_error_does_not_reset_new_operation():
    import desktop
    from queue import Queue
    from types import SimpleNamespace
    agent = desktop.DesktopAgent.__new__(desktop.DesktopAgent)
    agent.closed = False
    agent.permission = CapturePermission()
    agent.current_operation = 10
    agent.busy = True
    agent.events = Queue()
    agent.events.put(("guarded_error", (agent.permission, 9, "stale error")))
    agent._refresh_capture_mask = lambda: None
    agent.root = SimpleNamespace(after=lambda *args: None)
    agent._poll()
    assert agent.busy and agent.current_operation == 10


def test_generic_task_verbs_do_not_merge_unrelated_same_app_tasks():
    memory = SessionMemory()
    memory.note_user_goal("I want to edit the budget")
    observe(memory, "Editor", "Edit budget", "Budget issue", question="edit budget")
    memory.record_exchange("Why?", "Budget answer")
    observe(memory, "Editor", "Edit photos", "Photo issue")
    assert "Budget answer" not in memory.context("What now?")
    assert "edit the budget" not in memory.context("What now?")
