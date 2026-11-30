# -------------------------
# Last Edited by: Amelia on 11/30/2026
# Tests session context and memory boundaries. It uses synthetic observations.
# -------------------------
from src.context_memory import SessionMemory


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


def test_generic_task_verbs_do_not_merge_unrelated_same_app_tasks():
    memory = SessionMemory()
    memory.note_user_goal("I want to edit the budget")
    observe(memory, "Editor", "Edit budget", "Budget issue", question="edit budget")
    memory.record_exchange("Why?", "Budget answer")
    observe(memory, "Editor", "Edit photos", "Photo issue")
    assert "Budget answer" not in memory.context("What now?")
    assert "edit the budget" not in memory.context("What now?")
