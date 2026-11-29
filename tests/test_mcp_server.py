import json
import pytest
from src import mcp_server


def test_mcp_preview_is_one_use_and_cannot_execute():
    staged = mcp_server.stage_plan(json.dumps({"summary": "navigate",
        "steps": [{"kind": "click", "x": 3, "y": 4}]}), 100, 100)
    assert staged["approval_id"]
    def no_dialog(plan):
        pytest.fail("Unsupported execution must not ask for approval")
    result = mcp_server.execute_staged_plan(staged["approval_id"], approver=no_dialog)
    assert result["status"] == "unsupported"
    assert result["steps_executed"] == 0
    assert not result["approved"]
    with pytest.raises(ValueError):
        mcp_server.execute_staged_plan(staged["approval_id"])


def test_mcp_rejects_unsupported_preview():
    with pytest.raises(ValueError):
        mcp_server.stage_plan('{"steps":[{"kind":"scroll","amount":2}]}', 100, 100)
