import json
import pytest
from src import mcp_server


def test_mcp_stages_actions_without_running(monkeypatch):
    def never_execute(*args, **kwargs):
        raise AssertionError("MCP must not execute while staging")
    monkeypatch.setattr(mcp_server,"execute",never_execute)
    staged = mcp_server.stage_plan(json.dumps({"summary":"navigate",
             "steps":[{"kind":"click","x":3,"y":4}]}),100,100)
    assert staged["approval_id"]
    denied = mcp_server.execute_staged_plan(staged["approval_id"],approver=lambda plan:False)
    assert denied["approved"] is False
    with pytest.raises(ValueError):
        mcp_server.execute_staged_plan(staged["approval_id"],approver=lambda plan:False)


def test_mcp_approved_batch_runs_only_given_steps(monkeypatch):
    actions=[]
    monkeypatch.setattr(mcp_server,"execute",lambda steps,stop: actions.extend(steps) or len(steps))
    staged = mcp_server.stage_plan('{"summary":"scroll","steps":[{"kind":"scroll","amount":2}]}',100,100)
    result = mcp_server.execute_staged_plan(staged["approval_id"],approver=lambda p:True)
    assert result["steps_executed"] == 1
    assert actions == [{"kind":"scroll","amount":2}]
