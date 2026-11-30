# -------------------------
# Last Edited by: Amelia on 11/30/2026
# Tests bounded session memory and recurrence. The observations are synthetic.
# -------------------------
from src.context_memory import SessionMemory


def test_memory_selects_relevant_issue_and_deduplicates():
    memory = SessionMemory()
    memory.record({"task": "Edit budget", "application": "Spreadsheet", "status": "issue", "evidence": "Broken formula"}, now=100)
    memory.record({"task": "Edit budget", "application": "Spreadsheet", "status": "issue", "evidence": "Broken formula"}, now=101)
    memory.record({"task": "Browse recipes", "application": "Browser", "status": "no_issue"}, now=102)
    assert len(memory.graph()["events"]) == 2
    assert memory.recall("budget formula", now=102)[0].evidence == "Broken formula"
    memory.clear()
    assert memory.recall(now=102) == []
    assert memory.graph()["task"] == ""


def test_context_does_not_retain_raw_screen_text():
    memory = SessionMemory(max_events=2)
    memory.record({"status": "issue", "task": "Edit form", "screen_text": "private full screen transcript",
                   "evidence": "Failed validation"})
    assert "private full screen transcript" not in str(memory.graph())
    assert "Failed validation" in memory.context()


def test_memory_rejects_stale_events():
    memory = SessionMemory()
    memory.record({"status": "issue", "evidence": "error"}, now=100)
    assert memory.recall(now=100 + 13 * 3600) == []


def test_parse_general_context_fields():
    from desktop import parse_response
    report = parse_response('{"status":"issue","application":"Spreadsheet","task":"Edit budget","region":[100,200,500,700]}')
    assert report["region"] == [100, 200, 500, 700]
    assert report["task"] == "Edit budget"
    assert parse_response('{"region":[0,0,9999,100]}')["region"] is None


def test_explicit_goal_prioritized_and_cleared():
    memory = SessionMemory()
    memory.record({"status": "issue", "task": "Debug syntax", "evidence": "Old syntax error"})
    memory.note_user_goal("I want to change this to multiplication rather than addition")
    context = memory.context("What should we change?")
    assert context.splitlines()[0].startswith("Explicit user goal")
    assert "multiplication" in memory.graph()["explicit_goal"]
    memory.clear()
    assert memory.graph()["explicit_goal"] == ""


def test_question_does_not_replace_user_goal():
    memory = SessionMemory()
    memory.note_user_goal("Help me change the chart")
    memory.note_user_goal("What is this?")
    assert memory.graph()["explicit_goal"] == "Help me change the chart"


def _issue(memory, evidence, now, app="Editor", status="issue"):
    memory.record({"task": "Fix script", "application": app, "status": status,
                   "evidence": evidence}, now=now)


def test_recurrence_reports_a_problem_that_comes_back():
    memory = SessionMemory()
    _issue(memory, "SyntaxError missing colon on line 3", 100)
    assert memory.recurrence(now=100) is None
    _issue(memory, "", 160, status="no_issue")
    _issue(memory, "Traceback shows SyntaxError: missing colon, line 3", 400)
    repeat = memory.recurrence(now=400)
    assert repeat["count"] == 2 and repeat["application"] == "Editor"
    assert repeat["minutes"] == 5


def test_recurrence_ignores_a_problem_that_just_stays_visible():
    memory = SessionMemory()
    _issue(memory, "SyntaxError missing colon on line 3", 100)
    _issue(memory, "SyntaxError: missing colon at line 3 again", 130)
    assert memory.recurrence(now=130) is None


def test_recurrence_ignores_other_apps_and_different_problems():
    memory = SessionMemory()
    _issue(memory, "SyntaxError missing colon on line 3", 100)
    _issue(memory, "Page failed to load", 130, app="Browser")
    _issue(memory, "SyntaxError missing colon on line 3 still", 160)
    assert memory.recurrence(now=160) is None  # never went away in the editor
    _issue(memory, "", 200, status="no_issue")
    _issue(memory, "NameError total is not defined", 260)
    assert memory.recurrence(now=260) is None  # a different problem


def test_recurrence_forgets_old_episodes():
    memory = SessionMemory()
    _issue(memory, "SyntaxError missing colon on line 3", 100)
    _issue(memory, "", 160, status="no_issue")
    _issue(memory, "SyntaxError missing colon on line 3", 100 + 25 * 60)
    assert memory.recurrence(now=100 + 25 * 60) is None


def test_uncertain_and_different_issue_do_not_prove_resolution():
    memory = SessionMemory()
    _issue(memory, "SyntaxError missing colon", 100)
    _issue(memory, "Unclear screen", 120, status="uncertain")
    _issue(memory, "NameError undefined variable", 130)
    _issue(memory, "SyntaxError missing colon", 140)
    assert memory.recurrence(now=140) is None


def test_repeat_notification_is_consumed_once():
    memory = SessionMemory()
    _issue(memory, "SyntaxError missing colon", 100)
    _issue(memory, "", 120, status="no_issue")
    _issue(memory, "SyntaxError missing colon", 140)
    assert memory.recurrence(now=140)["count"] == 2
    assert memory.recurrence(now=141) is None
    _issue(memory, "SyntaxError missing colon", 142)
    assert memory.recurrence(now=142) is None


def test_unknown_application_never_claims_recurrence():
    memory = SessionMemory()
    _issue(memory, "SyntaxError missing colon", 100, app="")
    _issue(memory, "", 120, app="", status="no_issue")
    _issue(memory, "SyntaxError missing colon", 140, app="")
    assert memory.recurrence(now=140) is None


def test_redacts_unlabelled_key_and_numeric_identifier():
    memory = SessionMemory()
    _issue(memory, "sk-example1234567890 identifier 123456789", 100)
    assert "sk-example1234567890" not in str(memory.graph())
    assert "123456789" not in str(memory.graph())
