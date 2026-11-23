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
