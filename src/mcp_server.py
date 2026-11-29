"""Optional local MCP stdio server with GUI approval for every action batch.

No application integrations. There are no unguarded click/type MCP tools. The
server cannot access the main desktop window's private session memory.
"""
from __future__ import annotations

import json
import secrets
import threading
import time

from src.computer_use import validate_plan, describe_step

_PLANS = {}
_LOCK = threading.RLock()
_EXPIRY_SECONDS = 180


def stage_plan(plan_json: str, width: int, height: int) -> dict:
    """Validate once and issue a short-lived, one-use approval reference."""
    plan = validate_plan(json.loads(plan_json), width, height)
    if not plan["steps"]:
        return {"summary":plan["summary"],"steps":[],"approval_id":None}
    token = secrets.token_urlsafe(20)
    with _LOCK:
        now = time.monotonic()
        for expired in [key for key, entry in _PLANS.items() if entry[1] < now]:
            _PLANS.pop(expired, None)
        if len(_PLANS) >= 64:
            raise ValueError('Too many staged plans; wait for expiration.')
        _PLANS[token] = (plan, now + _EXPIRY_SECONDS)
    return {"approval_id":token,"summary":plan["summary"],
            "steps":[describe_step(step) for step in plan["steps"]],
            "note":"Preview only. Standalone execution is unavailable until target binding is implemented."}


def _take_plan(token: str) -> dict:
    with _LOCK:
        entry = _PLANS.pop(token,None)
    if not entry or entry[1] < time.monotonic():
        raise ValueError("Approval reference missing, already used, or expired.")
    return entry[0]


def local_approval(plan: dict) -> bool:
    """Modal decision on the physical desktop, not controlled by the MCP client."""
    import tkinter as tk
    from tkinter import messagebox
    root = tk.Tk()
    root.withdraw()
    try:
        description = plan["summary"] + "\n\n" + "\n".join(
            f"{i}. {describe_step(s)}" for i,s in enumerate(plan["steps"],1))
        description += "\n\nApprove this entire batch of targeted accessibility actions?"
        return bool(messagebox.askyesno("Local MCP action approval",description,parent=root))
    finally:
        root.destroy()


def execute_staged_plan(token: str, *, approver=local_approval) -> dict:
    """The reference cannot be replayed, and a human approves every batch."""
    plan = _take_plan(token)
    # Coordinates alone do not establish the reviewed target. Fail closed.
    return {"approved": False, "steps_executed": 0, "expected_steps": len(plan["steps"]),
            "status": "unsupported", "note": "No reviewed target binding. Use the native desktop review."}


def main() -> None:
    from mcp.server.fastmcp import FastMCP
    mcp = FastMCP("Screen Context Desktop Actions")

    @mcp.tool()
    def capabilities() -> str:
        """Return the supported app-agnostic, approval-gated desktop actions."""
        return "Stage a bounded plan of accessible-control clicks, waits, or complete field replacements (click, ctrl+a, type). Standalone MCP execution is currently unavailable pending reviewed target binding."

    @mcp.tool()
    def propose_actions(plan_json: str, width: int, height: int) -> dict:
        """Stage a proposed GUI action batch. This does not execute any input."""
        return stage_plan(plan_json, width, height)

    @mcp.tool()
    def execute_after_local_approval(approval_id: str) -> dict:
        """Consume the preview reference and report unsupported execution."""
        return execute_staged_plan(approval_id)

    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
